import logging
from datetime import datetime, timedelta, timezone

from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)

logger = logging.getLogger(__name__)

from core.llm import build_llm
from core.vectorstore import get_vector_store

from prompts.rag_prompt import SYSTEM_PROMPT, escape_retrieved_context



NO_VERIFIED_INFO_TH = (
    "ขออภัยครับ/ค่ะ ตอนนี้ผมยังไม่พบข้อมูลยืนยันจากฐานความรู้ที่เกี่ยวข้องกับคำถามนี้ "
    "แนะนำให้ตรวจสอบกับหน่วยงานของ KMUTT ที่เกี่ยวข้องโดยตรง"
)


NO_VERIFIED_INFO_EN = (
    "Sorry, I do not have enough verified information in the knowledge base to answer this confidently. "
    "Please confirm with the relevant KMUTT office."
)



def is_thai_text(text: str):

    return any(
        "\u0E00" <= char <= "\u0E7F"
        for char in text
    )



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



def retrieve_documents(settings, question):
    """Top-k chunks, or [] when even the best one is not relevant enough.

    Gating is on the best chunk's cosine similarity only; the other chunks
    are kept as they were so answers that need several documents still work.
    """

    vector_store = get_vector_store(settings)

    scored = vector_store.similarity_search_with_score(
        question,
        k=settings.retrieval_k,
    )

    if not scored:
        return []

    best = cosine_from_l2_distance(scored[0][1])
    relevant = best >= settings.retrieval_min_relevance

    logger.info(
        "retrieval best_cosine=%.3f min_relevance=%.2f relevant=%s",
        best,
        settings.retrieval_min_relevance,
        relevant,
    )

    if not relevant:
        return []

    return [doc for doc, _ in scored]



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



def answer_question(settings, question):


    docs = retrieve_documents(
        settings,
        question
    )


    if not docs:

        return {
            "answer": no_verified_info_response(question),
            "sources": []
        }



    context = escape_retrieved_context(format_context(docs))


    prompt = SYSTEM_PROMPT.format(
        context=context,
        date_context=build_date_context(settings),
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

    answer = response.content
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
