import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from services import ingestion_service


def settings():
    return SimpleNamespace(source_paths=[Path("src")], retrieval_mode="hybrid")


class IngestCacheResetTests(unittest.TestCase):
    def _run(self, rebuild=None, force=True):
        with (
            patch.object(ingestion_service, "discover_source_files", return_value=[Path("a.json")]),
            patch.object(ingestion_service, "build_manifest", return_value={"files": [1]}),
            patch.object(ingestion_service, "load_manifest", return_value=None),
            patch.object(ingestion_service, "reset_collection"),
            patch.object(ingestion_service, "_rebuild_index", **(rebuild or {"return_value": {"status": "indexed"}})),
            patch.object(ingestion_service, "reset_derived_caches") as reset,
            patch.object(ingestion_service, "warm_hybrid_index") as warm,
        ):
            try:
                result = ingestion_service.ingest_sources(settings(), force=force)
            except RuntimeError:
                result = None
            return result, reset, warm

    def test_success_resets_caches_then_warms_the_index(self):
        result, reset, warm = self._run()
        self.assertEqual(result, {"status": "indexed"})
        reset.assert_called_once()
        warm.assert_called_once()

    def test_failure_still_resets_caches_so_a_partial_index_is_not_kept(self):
        result, reset, warm = self._run({"side_effect": RuntimeError("embedding backend down")})
        self.assertIsNone(result)
        reset.assert_called_once()
        warm.assert_not_called()  # would cache the half-written collection

    def test_warm_up_failure_does_not_break_ingestion(self):
        with (
            patch.object(ingestion_service, "discover_source_files", return_value=[Path("a.json")]),
            patch.object(ingestion_service, "build_manifest", return_value={}),
            patch.object(ingestion_service, "load_manifest", return_value=None),
            patch.object(ingestion_service, "reset_collection"),
            patch.object(ingestion_service, "_rebuild_index", return_value={"status": "indexed"}),
            patch.object(ingestion_service, "reset_derived_caches"),
            patch.object(ingestion_service, "warm_hybrid_index", side_effect=RuntimeError("boom")),
            self.assertLogs(ingestion_service.logger, level="ERROR"),
        ):
            self.assertEqual(ingestion_service.ingest_sources(settings(), force=True), {"status": "indexed"})

    def test_unchanged_sources_skip_without_touching_caches(self):
        with (
            patch.object(ingestion_service, "discover_source_files", return_value=[Path("a.json")]),
            patch.object(ingestion_service, "build_manifest", return_value={"m": 1}),
            patch.object(ingestion_service, "load_manifest", return_value={"m": 1}),
            patch.object(ingestion_service, "collection_document_count", return_value=5),
            patch.object(ingestion_service, "reset_derived_caches") as reset,
        ):
            self.assertEqual(ingestion_service.ingest_sources(settings())["status"], "skipped")
        reset.assert_not_called()


if __name__ == "__main__":
    unittest.main()
