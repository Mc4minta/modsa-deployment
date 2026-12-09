import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core import vectorstore


class KnownDocIdsTests(unittest.TestCase):
    def setUp(self):
        vectorstore.reset_vector_store_cache()
        self.addCleanup(vectorstore.reset_vector_store_cache)

    @staticmethod
    def _store(metadatas):
        calls = []

        def get(include):
            calls.append(include)
            return {"metadatas": metadatas}

        return SimpleNamespace(get=get, calls=calls)

    def test_collects_unique_doc_ids_and_caches_them(self):
        store = self._store([{"doc_id": "a"}, {"doc_id": "a"}, {"doc_id": "b"}, {}, None, {"title": "x"}])
        with patch.object(vectorstore, "get_vector_store", return_value=store):
            self.assertEqual(vectorstore.get_known_doc_ids(SimpleNamespace()), frozenset({"a", "b"}))
            vectorstore.get_known_doc_ids(SimpleNamespace())
        self.assertEqual(store.calls, [["metadatas"]])

    def test_reset_clears_the_cache(self):
        store = self._store([{"doc_id": "a"}])
        with patch.object(vectorstore, "get_vector_store", return_value=store):
            vectorstore.get_known_doc_ids(SimpleNamespace())
            vectorstore.reset_vector_store_cache()
            vectorstore.get_known_doc_ids(SimpleNamespace())
        self.assertEqual(len(store.calls), 2)

    def test_empty_collection_is_not_cached(self):
        empty, filled = self._store([]), self._store([{"doc_id": "a"}])
        with patch.object(vectorstore, "get_vector_store", side_effect=[empty, filled]):
            self.assertEqual(vectorstore.get_known_doc_ids(SimpleNamespace()), frozenset())
            self.assertEqual(vectorstore.get_known_doc_ids(SimpleNamespace()), frozenset({"a"}))


if __name__ == "__main__":
    unittest.main()


class ResetDerivedCachesTests(unittest.TestCase):
    def test_reset_vector_store_cache_also_drops_the_hybrid_index_and_doc_ids(self):
        from unittest.mock import patch

        from core import vectorstore

        vectorstore._known_doc_ids = frozenset({"d1"})
        with patch("core.hybrid.reset_hybrid_index") as reset_index:
            vectorstore.reset_vector_store_cache()
        reset_index.assert_called_once()
        self.assertIsNone(vectorstore._known_doc_ids)
        self.assertIsNone(vectorstore._vector_store)
