from langchain_chroma import Chroma

from config import Settings
from core.embeddings import build_embeddings


_vector_store: Chroma | None = None
_known_doc_ids: frozenset[str] | None = None


def get_vector_store(settings: Settings) -> Chroma:
    """Process-wide singleton — avoids rebuilding the Chroma + embeddings
    HTTP client on every request (costly once embeddings go over the
    network, e.g. Hugging Face Inference API)."""

    global _vector_store

    if _vector_store is None:
        _vector_store = Chroma(
            collection_name=settings.chroma_collection,
            persist_directory=str(settings.chroma_dir),
            embedding_function=build_embeddings(settings),
        )

    return _vector_store


def get_known_doc_ids(settings: Settings) -> frozenset[str]:
    """Every doc_id in the collection, loaded once. Used to ignore doc_ids a
    client sends back that do not exist (see AskRequest.pinned_doc_ids)."""

    global _known_doc_ids

    if _known_doc_ids is None:
        metadatas = get_vector_store(settings).get(include=["metadatas"])["metadatas"]
        doc_ids = frozenset(
            meta["doc_id"] for meta in metadatas if meta and meta.get("doc_id")
        )
        if not doc_ids:
            return doc_ids  # empty collection: do not cache, ingest may still be running
        _known_doc_ids = doc_ids

    return _known_doc_ids


def reset_derived_caches() -> None:
    """Drop caches built from the collection's contents (known doc_ids, hybrid
    index). Call after ingestion finishes and whenever the collection is replaced,
    so nothing keeps serving a half-written or deleted collection."""

    global _known_doc_ids
    _known_doc_ids = None

    # Imported here: core.hybrid imports this module.
    from core.hybrid import reset_hybrid_index

    reset_hybrid_index()


def reset_vector_store_cache() -> None:
    """Drop the cached Chroma instance. Must be called after the
    underlying collection is deleted/recreated out-of-band (see
    services.ingestion_service.reset_collection), otherwise the cached
    client keeps pointing at a collection that no longer exists."""

    global _vector_store
    _vector_store = None
    reset_derived_caches()