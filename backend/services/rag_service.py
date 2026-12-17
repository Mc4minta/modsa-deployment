import logging
import re
from datetime import datetime, timedelta, timezone
from itertools import zip_longest

from langchain_core.documents import Document
from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)

logger = logging.getLogger(__name__)

from core.llm import build_jev, build_llm
from core.hybrid import get_hybrid_index
from core.vectorstore import get_known_doc_ids, get_vector_store

from prompts.rag_prompt import SYSTEM_PROMPT, clean_answer_preamble, escape_retrieved_context
from services.question_jev import (
    classify,
    confirm_off_topic,
    evidence_query,
    may_have_multiple_requests,
    query_key,
)

from services.query_rewrite import rewrite_question



NO_VERIFIED_INFO_TH = (
    "ตอนนี้ยังยืนยันคำตอบไม่ได้ กรุณาตรวจสอบกับหน่วยงานของ KMUTT ที่เกี่ยวข้องโดยตรง"
)


NO_VERIFIED_INFO_EN = (
    "I can’t confirm the answer. "
    "Please confirm with the relevant KMUTT office."
)



def is_thai_text(text: str):
    unquoted = re.sub(r'"[^"]*"|“[^”]*”', "", text)
    return bool(re.search(r"[ก-ฮ]", unquoted.strip() or text))



def no_verified_info_response(question):

    if is_thai_text(question):
        return NO_VERIFIED_INFO_TH

    return NO_VERIFIED_INFO_EN



def cosine_from_l2_distance(distance):
    """Cosine similarity from the distance Chroma returns.

    The collection uses Chroma's default l2 space, which returns the squared
    distance. For unit-length embeddings (bge-m3 via Ollama and the CPE
    gateway both are) squared l2 = 2 - 2 * cosine.
    """

    return 1 - distance / 2



def dense_search(settings, question, pinned_doc_ids):
    """(chunks, best cosine) from Chroma's similarity search; ([], None) if empty.

    With pinned_doc_ids half of the slots are searched only inside those
    documents ($in) and the rest outside them ($nin).
    """

    vector_store = get_vector_store(settings)
    k = settings.retrieval_k

    if pinned_doc_ids and k >= 2:
        pinned = list(pinned_doc_ids)
        scored = vector_store.similarity_search_with_score(
            question,
            k=k // 2,
            filter={"doc_id": {"$in": pinned}},
        )
        scored += vector_store.similarity_search_with_score(
            question,
            k=k - len(scored),
            filter={"doc_id": {"$nin": pinned}},
        )
        scored.sort(key=lambda item: item[1])
    else:
        scored = vector_store.similarity_search_with_score(question, k=k)

    if not scored:
        return [], None

    return [doc for doc, _ in scored], cosine_from_l2_distance(scored[0][1])



def retrieve_documents(settings, question, pinned_doc_ids=()):
    """Top-k chunks, or [] when even the best one is not relevant enough.

    Hybrid search (dense + BM25, core/hybrid.py) when it is available, else
    Chroma's dense search. With pinned_doc_ids (the documents the previous
    answer used) half of the slots stay inside those documents, so a vague
    follow-up stays on topic while a change of subject can still find its own.

    Gating is on the best chunk's raw cosine similarity only; the other chunks
    are kept so answers that need several documents still work.
    """

    index = get_hybrid_index(settings)

    if index is not None:
        result = index.search(question, settings.retrieval_k, pinned_doc_ids)
        docs, best, mode = result.docs, result.best_cosine, "hybrid"
    else:
        docs, best = dense_search(settings, question, pinned_doc_ids)
        mode = "dense"

    if not docs:
        return []

    relevant = best >= settings.retrieval_min_relevance

    logger.info(
        "retrieval mode=%s best_cosine=%.3f min_relevance=%.2f relevant=%s",
        mode,
        best,
        settings.retrieval_min_relevance,
        relevant,
    )

    if not relevant:
        return []

    return docs



def format_context(docs):

    parts = []

    for index, doc in enumerate(docs, start=1):

        meta = doc.metadata

        label = (
            meta.get("title")
            or meta.get("source", "unknown source")
        )

        page = meta.get("page")

        if page is not None:
            label = (
                f"{label}, page {int(page)+1}"
            )


        parts.append(
            f"[{index}] {label}\n{doc.page_content}"
        )


    return "\n\n".join(parts)



def source_summary(docs):

    seen = set()
    sources = []


    for doc in docs:

        meta = doc.metadata

        source = meta.get(
            "source",
            "unknown"
        )

        page = meta.get("page")

        key = (
            source,
            page
        )


        if key in seen:
            continue


        seen.add(key)


        item = {
            "source": source
        }


        if meta.get("title"):
            item["title"] = meta["title"]


        if meta.get("department"):
            item["department"] = meta["department"]


        if meta.get("source_url"):
            item["url"] = meta["source_url"]


        if page is not None:
            item["page"] = int(page)+1


        sources.append(item)


    return sources



def merge_documents(*groups: list[Document]) -> list[Document]:
    """Interleave search results so neither subquestion crowds out the other."""
    seen = set()
    merged = []
    for row in zip_longest(*groups):
        for doc in row:
            if doc is None:
                continue
            key = (doc.metadata.get("source"), doc.metadata.get("page"), doc.page_content)
            if key not in seen:
                seen.add(key)
                merged.append(doc)
    return merged


def retrieve_with_jev(settings, question: str, pinned_doc_ids=()) -> list[Document] | None:
    """Return None for confirmed off-topic. Fall back to the original top-k on errors.

    `question` is the search query (already rewritten for a follow-up, if any);
    `pinned_doc_ids` is threaded through every sub-search so JEV's split and
    follow-up searches stay subject to the same pin-based filtering as a plain
    retrieval.
    """
    original_docs = None
    stage = "route"
    try:
        jev = build_jev(settings)
        decision = classify(jev, question)
        if decision.route == "out":
            stage = "confirm_scope"
            if not may_have_multiple_requests(question) and confirm_off_topic(jev, question):
                logger.info("JEV route=out")
                return None
            logger.info("JEV scope rejection not confirmed; using original search")
            decision = None

        stage = "initial_retrieval"
        searches = decision.queries if decision and decision.route == "split" else [question]
        if len(searches) == 2:
            docs = merge_documents(
                *(retrieve_documents(settings, query, pinned_doc_ids) for query in searches)
            )
        else:
            original_docs = retrieve_documents(settings, question, pinned_doc_ids)
            docs = original_docs
            if decision is None:
                return docs

        stage = "evidence_review"
        evidence = format_context(docs)[:24_000]
        follow_up = evidence_query(jev, question, searches, evidence)
        if follow_up and query_key(follow_up) not in {query_key(q) for q in [question, *searches]}:
            stage = "follow_up"
            docs = merge_documents(docs, retrieve_documents(settings, follow_up, pinned_doc_ids))
            logger.info("JEV route=%s follow_up=true", decision.route)
        else:
            logger.info("JEV route=%s follow_up=false", decision.route)
        return docs
    except Exception as exc:
        # Validation and gateway errors can contain user/passage text. Log only class and stage.
        logger.info("JEV fallback stage=%s exception=%s", stage, type(exc).__name__)
    if original_docs is not None:
        return original_docs
    return retrieve_documents(settings, question, pinned_doc_ids)


_SOURCES_LINE = re.compile(
    r"^\W*SOURCES\s*:\s*(none|[\[\]\d\s,]+?)\W*$",
    flags=re.IGNORECASE | re.MULTILINE,
)


def split_sources_line(answer, passage_count):
    """Remove the model's "SOURCES: 1,3" line from the answer.

    Returns (answer, cited) where cited is the 1-based passage numbers the
    model says it used, [] for "SOURCES: none", or None when the line is
    missing or unusable (then callers keep today's behaviour).
    """

    matches = list(_SOURCES_LINE.finditer(answer))

    if not matches:
        return answer.strip(), None

    clean = _SOURCES_LINE.sub("", answer).strip()
    value = matches[-1].group(1).strip().lower()

    if value == "none":
        return clean, []

    cited = [
        number
        for number in dict.fromkeys(int(n) for n in re.findall(r"\d+", value))
        if 1 <= number <= passage_count
    ]

    return clean, cited or None



def known_pinned_doc_ids(settings, pinned_doc_ids):
    """Keep only doc_ids that exist in the collection (drops forged values)."""

    if not pinned_doc_ids:
        return []

    known = get_known_doc_ids(settings)

    return [doc_id for doc_id in dict.fromkeys(pinned_doc_ids) if doc_id in known]



THAILAND_TZ = timezone(timedelta(hours=7))  # no daylight saving


def build_date_context(settings, now=None):
    """Today's date (CE and Buddhist Era) plus the optional configured term note."""

    today = (now or datetime.now(THAILAND_TZ)).date()

    lines = [
        f"Today's date is {today.isoformat()} "
        f"(Buddhist Era year {today.year + 543})."
    ]

    term_note = settings.academic_term_note.strip()

    if term_note:
        lines.append(term_note)

    return "\n".join(lines)



def plan_retrieval(settings, question, pinned_doc_ids, history):
    """(search query, doc_ids to pin).

    With history the question is rewritten to stand alone, and the pins come from
    the turn it continues (none for a new topic). Without history, or when the
    rewrite fails, the question and the client's pins are used unchanged.
    """

    if not history:
        return question, pinned_doc_ids

    rewrite = rewrite_question(settings, question, history)

    if rewrite is None:
        return question, pinned_doc_ids

    pins = history[rewrite.turn - 1].doc_ids if rewrite.turn else []

    # A rewrite that fills in a missing subject is longer than the question. One
    # that is not only reworded it, and the model sometimes misspells names doing
    # that, so keep what the user typed.
    query = rewrite.query if len(rewrite.query) > len(question) else question

    return query, pins



def answer_question(settings, question, pinned_doc_ids=(), history=()):

    greeting = question.casefold().strip(" !?.…")
    if greeting in {"hello", "hi", "hey", "สวัสดี", "สวัสดีครับ", "สวัสดีค่ะ", "สวัสดีคะ"}:
        answer = (
            "สวัสดีครับ มีเรื่องงานกิจการนักศึกษาของ มจธ. ที่อยากสอบถามไหมครับ"
            if is_thai_text(question)
            else "Hello! What would you like to know about student affairs at KMUTT?"
        )
        return {"answer": answer, "sources": [], "doc_ids": []}

    if history and not settings.chat_history_enabled:
        history = ()

    search_query, pinned_doc_ids = plan_retrieval(settings, question, pinned_doc_ids, history)
    known_pins = known_pinned_doc_ids(settings, pinned_doc_ids)

    docs = (
        retrieve_with_jev(settings, search_query, known_pins)
        if getattr(settings, "jev_enabled", False)
        else retrieve_documents(settings, search_query, known_pins)
    )

    if docs is None:
        answer = (
            "ผมช่วยตอบเรื่องกิจการนักศึกษาและบริการของ มจธ. ได้ครับ"
            if is_thai_text(question)
            else "I can help with KMUTT student affairs and university services."
        )
        return {"answer": answer, "sources": [], "doc_ids": []}


    if not docs:

        return {
            "answer": no_verified_info_response(question),
            "sources": [],
            "doc_ids": [],
        }



    context = escape_retrieved_context(format_context(docs))


    prompt = SYSTEM_PROMPT.format(
        context=context,
        date_context=build_date_context(settings),
    )


    # The answer model never sees the earlier turns: with them it quoted figures
    # from old answers and talked about the conversation. The rewritten question
    # carries the missing subject instead.
    user_message = question

    if search_query != question:
        user_message = f"{question}\n\nThe same question written out in full: {search_query}"


    llm = build_llm(settings)



    response = llm.invoke(
        [
            SystemMessage(
                content=prompt
            ),
            HumanMessage(
                content=user_message
            )
        ]
    )

    raw_answer = clean_answer_preamble(response.content) if isinstance(response.content, str) else ""
    answer, cited = split_sources_line(raw_answer, len(docs))
    if not answer:
        response_metadata = getattr(response, "response_metadata", {})
        finish_reason = response_metadata.get("finish_reason")
        logger.warning(
            "LLM returned empty content; finish_reason=%s",
            finish_reason,
        )
        answer = no_verified_info_response(question)

    if cited is None:
        # The model did not say which passages it used: show every retrieved
        # source as before, and pin nothing for the next turn.
        used_docs, doc_ids = docs, []
    else:
        used_docs = [docs[number - 1] for number in cited]
        doc_ids = list(dict.fromkeys(
            doc.metadata["doc_id"] for doc in used_docs if doc.metadata.get("doc_id")
        ))

    logger.info(
        "answer cited=%s used_docs=%d pinned_in=%d",
        "missing" if cited is None else cited,
        len(used_docs),
        len(pinned_doc_ids),
    )

    return {
        "answer": answer,
        "sources": source_summary(used_docs),
        "doc_ids": doc_ids,
    }
