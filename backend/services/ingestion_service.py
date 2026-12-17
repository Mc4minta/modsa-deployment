from __future__ import annotations

import logging

import chromadb
from chromadb.errors import NotFoundError

from config import Settings
from core.hybrid import warm_hybrid_index
from core.vectorstore import get_vector_store, reset_derived_caches, reset_vector_store_cache
from pipeline.chunking import split_documents
from pipeline.loaders import discover_source_files, load_documents
from pipeline.manifest import build_manifest, load_manifest, save_manifest


logger = logging.getLogger(__name__)


def collection_document_count(settings: Settings) -> int:
    vector_store = get_vector_store(settings)
    collection = getattr(vector_store, "_collection", None)
    if collection is None:
        return 0
    return int(collection.count())


def reset_collection(settings: Settings) -> None:
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    try:
        client.delete_collection(settings.chroma_collection)
    except (ValueError, NotFoundError):
        pass
    # The cached Chroma wrapper (core.vectorstore) holds a reference to the
    # now-deleted collection — drop it so the next get_vector_store() call
    # reconnects to the freshly (re)created collection.
    reset_vector_store_cache()


def ingest_sources(settings: Settings, force: bool = False) -> dict[str, object]:
    files = discover_source_files(settings.source_paths)
    current_manifest = build_manifest(files)
    previous_manifest = load_manifest(settings)

    if not force and previous_manifest == current_manifest:
        indexed_documents = collection_document_count(settings)
        if files and indexed_documents == 0:
            logger.warning(
                "Source manifest matches but the Chroma collection is empty; "
                "rebuilding index.",
            )
        else:
            return {
                "status": "skipped",
                "reason": "source files unchanged",
                "files": len(files),
            }

    reset_collection(settings)

    try:
        result = _rebuild_index(settings, files, current_manifest)
    finally:
        # Also on failure: a request during ingestion may have cached an index
        # built from a half-written collection.
        reset_derived_caches()

    # Only after success: warming after a failure would cache the partial collection.
    _warm_hybrid_index(settings)
    return result


def _warm_hybrid_index(settings: Settings) -> None:
    try:
        warm_hybrid_index(settings)
    except Exception:
        logger.exception("Hybrid index warm-up failed")


def _rebuild_index(settings: Settings, files, current_manifest) -> dict[str, object]:
    if not files:
        save_manifest(settings, current_manifest)
        return {
            "status": "empty",
            "reason": "no supported source files found",
            "files": 0,
            "chunks": 0,
        }

    documents, skipped = load_documents(files)
    if not documents:
        save_manifest(settings, current_manifest)
        return {
            "status": "empty",
            "reason": "no documents could be loaded",
            "files": len(files),
            "chunks": 0,
            "skipped": skipped,
        }

    chunks = split_documents(settings, documents)
    vector_store = get_vector_store(settings)
    # Batch embeds — large single calls can trip local Ollama.
    batch_size = 32
    for start in range(0, len(chunks), batch_size):
        vector_store.add_documents(chunks[start : start + batch_size])
        logger.info(
            "Indexed chunks %s-%s / %s",
            start + 1,
            min(start + batch_size, len(chunks)),
            len(chunks),
        )
    save_manifest(settings, current_manifest)

    return {
        "status": "indexed",
        "files": len(files),
        "documents": len(documents),
        "chunks": len(chunks),
        "skipped": skipped,
    }
