"""Hybrid retrieval: dense (bge-m3 vectors already in Chroma) + BM25 over Thai tokens.

Based on hybrid_retriever.py from the retrieval lab. In that lab (85 answerable
questions) it raised Recall@4 from 0.679 to 0.746 and cross-document Recall@4
from 0.29 to 0.50 with no extra LLM call. On the 100-row conversation sheet the
gain was smaller (first turn 36/42 -> 37/42, follow-ups 17/31 -> 19/31 at k=4).

    score(chunk) = a * z(cosine(q, chunk)) + (1 - a) * z(BM25(q, chunk))

z standardises over the whole corpus, so the fused score is only good for
ranking. It cannot say "nothing relevant": z-scores always put the best chunk
several deviations above the mean. That is why search() also returns the best
raw cosine among the chunks it returns, which services.rag_service gates on
(RETRIEVAL_MIN_RELEVANCE).

The index is built from the Chroma collection itself (stored vectors, texts and
metadata), so it always matches what ingestion wrote. About 1,200 chunks x 1,024
floats is ~5 MB and an exact search takes milliseconds. It is built once, at
startup (warm_hybrid_index), and dropped by reset_derived_caches() after ingestion.
If it cannot be built, get_hybrid_index() returns None and callers use dense search.
"""
from __future__ import annotations

import logging
import math
import re
import threading
import time
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
from langchain_core.documents import Document

from config import Settings
from core.vectorstore import get_vector_store

logger = logging.getLogger(__name__)

_TH_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
# Function words with no retrieval signal (kept small on purpose).
_STOPWORDS = frozenset(
    "ที่ และ ของ ใน การ ได้ ให้ มี เป็น ว่า จะ หรือ ไม่ กับ จาก โดย นี้ ซึ่ง อะไร อย่างไร ไหม บ้าง "
    "เท่าไร เท่าใด คือ ต้อง หาก ถ้า นักศึกษา".split()
)


def tokenize(text: str) -> list[str]:
    from pythainlp.tokenize import word_tokenize

    text = text.translate(_TH_DIGITS).lower()
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)  # 56,000 -> 56000
    return [
        token
        for token in word_tokenize(text, engine="newmm", keep_whitespace=False)
        if re.search(r"\w", token) and token not in _STOPWORDS
    ]


class _BM25:
    """Okapi BM25 over an inverted index (k1=1.2, b=0.75)."""

    def __init__(self, docs: list[list[str]], k1: float = 1.2, b: float = 0.75):
        self.n = len(docs)
        lengths = np.array([len(d) for d in docs], dtype=np.float32)
        self.norm = k1 * (1 - b + b * lengths / max(float(lengths.mean()), 1e-9))
        self.k1 = k1
        postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for i, doc in enumerate(docs):
            for term, tf in Counter(doc).items():
                postings[term].append((i, tf))
        self.postings = {
            term: (
                np.array([i for i, _ in plist]),
                np.array([tf for _, tf in plist], dtype=np.float32),
            )
            for term, plist in postings.items()
        }
        self.idf = {
            term: math.log(1 + (self.n - len(p[0]) + 0.5) / (len(p[0]) + 0.5))
            for term, p in self.postings.items()
        }

    def scores(self, query: list[str]) -> np.ndarray:
        scores = np.zeros(self.n, dtype=np.float32)
        for term in set(query):
            posting = self.postings.get(term)
            if posting is None:
                continue
            idx, tf = posting
            scores[idx] += self.idf[term] * tf * (self.k1 + 1) / (tf + self.norm[idx])
        return scores


def _z(x: np.ndarray) -> np.ndarray:
    sd = float(x.std())
    return (x - float(x.mean())) / sd if sd > 1e-9 else np.zeros_like(x)


@dataclass(frozen=True)
class HybridResult:
    docs: list[Document]
    best_cosine: float  # best raw cosine among docs (the chunks the LLM will see)


class CollectionEmpty(RuntimeError):
    """The Chroma collection has no chunks (yet)."""


class HybridIndex:
    def __init__(self, embeddings, texts, metas, embedder, alpha: float):
        emb = np.asarray(embeddings, dtype=np.float32)
        self.emb = emb / (np.linalg.norm(emb, axis=1, keepdims=True) + 1e-9)
        self.texts: list[str] = list(texts)
        self.metas: list[dict] = [m or {} for m in metas]
        self.doc_ids = np.array([m.get("doc_id", "") for m in self.metas])
        self.bm25 = _BM25([tokenize(t) for t in self.texts])
        self.embedder = embedder
        self.alpha = alpha

    @classmethod
    def from_store(cls, settings: Settings) -> "HybridIndex":
        store = get_vector_store(settings)
        data = store.get(include=["embeddings", "documents", "metadatas"])
        if data["embeddings"] is None or len(data["ids"]) == 0:
            raise CollectionEmpty("Chroma collection is empty; cannot build the hybrid index")
        return cls(
            data["embeddings"],
            data["documents"],
            data["metadatas"],
            store.embeddings,
            float(settings.hybrid_alpha),
        )

    def search(self, query: str, k: int, pinned_doc_ids=()) -> HybridResult:
        """Top-k chunks by fused score.

        With pinned_doc_ids, k // 2 slots go to the best chunks inside those
        documents and the rest to the best chunks outside them (same split as the
        dense path in services.rag_service.retrieve_documents).
        """

        qv = np.asarray(self.embedder.embed_query(query), dtype=np.float32)
        qv /= np.linalg.norm(qv) + 1e-9
        cosine = self.emb @ qv
        fused = self.alpha * _z(cosine) + (1 - self.alpha) * _z(self.bm25.scores(tokenize(query)))
        order = np.argsort(-fused)

        if pinned_doc_ids and k >= 2:
            pinned = np.isin(self.doc_ids, list(pinned_doc_ids))
            chosen = [int(i) for i in order if pinned[i]][: k // 2]
            chosen += [int(i) for i in order if not pinned[i]][: k - len(chosen)]
            chosen.sort(key=lambda i: -fused[i])
        else:
            chosen = [int(i) for i in order[:k]]

        docs = [
            Document(page_content=self.texts[i], metadata=dict(self.metas[i]))
            for i in chosen
        ]
        return HybridResult(docs=docs, best_cosine=float(cosine[chosen].max()))


_index: HybridIndex | None = None
_unavailable = False
_lock = threading.Lock()


def get_hybrid_index(settings: Settings) -> HybridIndex | None:
    """The shared index, or None for dense search (RETRIEVAL_MODE=dense, an empty
    collection, or a build failure, which is logged once and remembered until
    the next reset so every request does not retry it)."""

    global _index, _unavailable

    if settings.retrieval_mode != "hybrid":
        return None

    if _index is None and not _unavailable:
        with _lock:
            if _index is None and not _unavailable:
                try:
                    started = time.perf_counter()
                    _index = HybridIndex.from_store(settings)
                    logger.info(
                        "Hybrid index built: %d chunks, alpha=%.2f, %.1fs",
                        len(_index.texts),
                        _index.alpha,
                        time.perf_counter() - started,
                    )
                except CollectionEmpty:
                    return None  # not cached: ingestion may still be running
                except Exception:
                    logger.exception("Hybrid index unavailable; using dense search")
                    _unavailable = True

    return _index


def warm_hybrid_index(settings: Settings) -> None:
    """Build the index at startup so the first question does not pay for it."""

    get_hybrid_index(settings)


def reset_hybrid_index() -> None:
    """Drop the index; the next get_hybrid_index() rebuilds it from Chroma."""

    global _index, _unavailable

    with _lock:
        _index = None
        _unavailable = False
