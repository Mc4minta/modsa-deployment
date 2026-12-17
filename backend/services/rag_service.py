import logging
import re
from itertools import zip_longest

from langchain_core.documents import Document

from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)

logger = logging.getLogger(__name__)

from core.llm import build_jev, build_llm
from core.vectorstore import get_vector_store

from prompts.rag_prompt import SYSTEM_PROMPT, clean_answer_preamble, escape_retrieved_context
from services.question_jev import (
    classify,
    confirm_off_topic,
    evidence_query,
    may_have_multiple_requests,
    query_key,
)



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



def retrieve_documents(settings, question):

    vector_store = get_vector_store(settings)

    if hasattr(vector_store, "similarity_search"):
        return vector_store.similarity_search(
            question,
            k=settings.retrieval_k,
        )

    retriever = vector_store.as_retriever(
        search_kwargs={"k": settings.retrieval_k},
    )
    return retriever.invoke(question)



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


def retrieve_with_jev(settings, question: str) -> list[Document] | None:
    """Return None for confirmed off-topic. Fall back to the original top-k on errors."""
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
            docs = merge_documents(*(retrieve_documents(settings, query) for query in searches))
        else:
            original_docs = retrieve_documents(settings, question)
            docs = original_docs
            if decision is None:
                return docs

        stage = "evidence_review"
        evidence = format_context(docs)[:24_000]
        follow_up = evidence_query(jev, question, searches, evidence)
        if follow_up and query_key(follow_up) not in {query_key(q) for q in [question, *searches]}:
            stage = "follow_up"
            docs = merge_documents(docs, retrieve_documents(settings, follow_up))
            logger.info("JEV route=%s follow_up=true", decision.route)
        else:
            logger.info("JEV route=%s follow_up=false", decision.route)
        return docs
    except Exception as exc:
        # Validation and gateway errors can contain user/passage text. Log only class and stage.
        logger.info("JEV fallback stage=%s exception=%s", stage, type(exc).__name__)
    if original_docs is not None:
        return original_docs
    return retrieve_documents(settings, question)


def answer_question(settings, question):
    greeting = question.casefold().strip(" !?.…")
    if greeting in {"hello", "hi", "hey", "สวัสดี", "สวัสดีครับ", "สวัสดีค่ะ", "สวัสดีคะ"}:
        answer = (
            "สวัสดีครับ มีเรื่องงานกิจการนักศึกษาของ มจธ. ที่อยากสอบถามไหมครับ"
            if is_thai_text(question)
            else "Hello! What would you like to know about student affairs at KMUTT?"
        )
        return {"answer": answer, "sources": []}


    docs = (
        retrieve_with_jev(settings, question)
        if getattr(settings, "jev_enabled", False)
        else retrieve_documents(settings, question)
    )
    if docs is None:
        answer = (
            "ผมช่วยตอบเรื่องกิจการนักศึกษาและบริการของ มจธ. ได้ครับ"
            if is_thai_text(question)
            else "I can help with KMUTT student affairs and university services."
        )
        return {"answer": answer, "sources": []}


    if not docs:

        return {
            "answer": no_verified_info_response(question),
            "sources": []
        }



    context = escape_retrieved_context(format_context(docs))


    prompt = SYSTEM_PROMPT.format(
        context=context
    )


    llm = build_llm(settings)



    response = llm.invoke(
        [
            SystemMessage(
                content=prompt
            ),
            HumanMessage(
                content=question
            )
        ]
    )

    answer = clean_answer_preamble(response.content) if isinstance(response.content, str) else ""
    if not answer:
        response_metadata = getattr(response, "response_metadata", {})
        finish_reason = response_metadata.get("finish_reason")
        logger.warning(
            "LLM returned empty content; finish_reason=%s",
            finish_reason,
        )
        answer = no_verified_info_response(question)

    return {
        "answer": answer,
        "sources": source_summary(docs)
    }
