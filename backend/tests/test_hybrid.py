import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from core import hybrid


def fake_tokenize(text):
    return text.lower().split()


class FakeEmbedder:
    def __init__(self, vector):
        self.vector = vector

    def embed_query(self, query):
        return list(self.vector)


# four chunks in 2-D: "a" is closest to the query vector, "c" holds the rare query word
VECTORS = [[1.0, 0.0], [0.8, 0.6], [0.0, 1.0], [-1.0, 0.0]]
TEXTS = ["alpha beta", "beta gamma", "zebra gamma", "delta delta"]
METAS = [{"doc_id": "d1"}, {"doc_id": "d1"}, {"doc_id": "d2"}, {"doc_id": "d3"}]


def build(alpha, vectors=VECTORS, texts=TEXTS, metas=METAS):
    with patch.object(hybrid, "tokenize", fake_tokenize):
        return hybrid.HybridIndex(vectors, texts, metas, FakeEmbedder([1.0, 0.0]), alpha)


def search(index, query, k, pinned=()):
    with patch.object(hybrid, "tokenize", fake_tokenize):
        return index.search(query, k, pinned)


def texts_of(result):
    return [doc.page_content for doc in result.docs]


class HybridSearchTests(unittest.TestCase):
    def test_alpha_one_is_dense_order_and_alpha_zero_is_bm25_order(self):
        self.assertEqual(texts_of(search(build(1.0), "zebra", 2)), ["alpha beta", "beta gamma"])
        self.assertEqual(texts_of(search(build(0.0), "zebra", 1)), ["zebra gamma"])

    def test_fusion_lets_an_exact_word_lift_a_weaker_vector_match(self):
        dense = texts_of(search(build(1.0), "zebra", 3))
        mixed = texts_of(search(build(0.5), "zebra", 3))
        self.assertLess(mixed.index("zebra gamma"), dense.index("zebra gamma"))

    def test_best_cosine_is_over_the_returned_chunks_only(self):
        result = search(build(0.0), "zebra", 1)  # BM25 returns "zebra gamma", cosine 0 to the query
        self.assertEqual(texts_of(result), ["zebra gamma"])
        self.assertAlmostEqual(result.best_cosine, 0.0, places=5)  # not 1.0 from "alpha beta"
        self.assertAlmostEqual(search(build(1.0), "zebra", 2).best_cosine, 1.0, places=5)

    def test_returned_docs_keep_text_and_metadata_and_do_not_alias_the_index(self):
        doc = search(build(1.0), "alpha", 1).docs[0]
        self.assertEqual((doc.page_content, doc.metadata), ("alpha beta", {"doc_id": "d1"}))
        doc.metadata["doc_id"] = "changed"
        self.assertEqual(search(build(1.0), "alpha", 1).docs[0].metadata["doc_id"], "d1")

    def test_k_larger_than_the_collection(self):
        self.assertEqual(len(search(build(0.7), "alpha", 10).docs), 4)

    def test_query_without_any_known_word_falls_back_to_dense_order(self):
        self.assertEqual(texts_of(search(build(0.7), "unknownword", 2)), ["alpha beta", "beta gamma"])


class PinnedSearchTests(unittest.TestCase):
    # two chunks of doc "p" are far from the query, everything else is closer
    VECS = [[1.0, 0.0], [0.9, 0.436], [0.6, 0.8], [0.0, 1.0], [-0.6, 0.8], [-1.0, 0.0]]
    TXT = ["t0", "t1", "t2", "t3", "t4", "t5"]
    META = [{"doc_id": x} for x in ("o1", "o2", "p", "p", "o3", "o4")]

    def test_half_of_the_slots_come_from_pinned_documents(self):
        index = build(1.0, self.VECS, self.TXT, self.META)
        result = search(index, "q", 4, ["p"])
        self.assertEqual(texts_of(result), ["t0", "t1", "t2", "t3"])  # 2 others + both p chunks
        self.assertEqual(sorted(d.metadata["doc_id"] for d in result.docs), ["o1", "o2", "p", "p"])

    def test_without_pins_it_is_the_plain_top_k(self):
        index = build(1.0, self.VECS, self.TXT, self.META)
        self.assertEqual(texts_of(search(index, "q", 4)), ["t0", "t1", "t2", "t3"])

    def test_odd_k_gives_the_smaller_half_to_the_pin(self):
        index = build(1.0, self.VECS, self.TXT, self.META)
        # k=3: 1 slot for the pinned document (t2), 2 for the others (t0, t1)
        self.assertEqual(texts_of(search(index, "q", 3, ["p"])), ["t0", "t1", "t2"])

    def test_unknown_pin_gives_all_slots_to_other_documents(self):
        index = build(1.0, self.VECS, self.TXT, self.META)
        self.assertEqual(texts_of(search(index, "q", 4, ["nope"])), ["t0", "t1", "t2", "t3"])

    def test_pinned_slots_that_cannot_be_filled_go_to_other_documents(self):
        index = build(1.0, self.VECS, self.TXT, self.META)
        result = search(index, "q", 4, ["o3"])  # one chunk only
        self.assertEqual(sorted(d.metadata["doc_id"] for d in result.docs), ["o1", "o2", "o3", "p"])

    def test_k_of_one_ignores_pins(self):
        index = build(1.0, self.VECS, self.TXT, self.META)
        self.assertEqual(texts_of(search(index, "q", 1, ["p"])), ["t0"])


class FakeStore:
    def __init__(self, data):
        self.data, self.calls, self.embeddings = data, [], FakeEmbedder([1.0, 0.0])

    def get(self, include):
        self.calls.append(include)
        return self.data


def settings(mode="hybrid"):
    return SimpleNamespace(retrieval_mode=mode, hybrid_alpha=0.7)


FULL = {"ids": ["1", "2"], "embeddings": [[1.0, 0.0], [0.0, 1.0]], "documents": ["a b", "c d"], "metadatas": [{"doc_id": "x"}, None]}


class GetHybridIndexTests(unittest.TestCase):
    def setUp(self):
        hybrid.reset_hybrid_index()
        self.addCleanup(hybrid.reset_hybrid_index)
        patcher = patch.object(hybrid, "tokenize", fake_tokenize)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_dense_mode_never_touches_the_store(self):
        with patch.object(hybrid, "get_vector_store") as get_store:
            self.assertIsNone(hybrid.get_hybrid_index(settings("dense")))
        get_store.assert_not_called()

    def test_builds_from_the_store_once(self):
        store = FakeStore(FULL)
        with patch.object(hybrid, "get_vector_store", return_value=store):
            first = hybrid.get_hybrid_index(settings())
            self.assertIs(hybrid.get_hybrid_index(settings()), first)
        self.assertEqual(store.calls, [["embeddings", "documents", "metadatas"]])
        self.assertEqual((len(first.texts), first.alpha, first.metas[1]), (2, 0.7, {}))

    def test_empty_collection_returns_none_and_is_retried(self):
        empty = FakeStore({"ids": [], "embeddings": None, "documents": [], "metadatas": []})
        with patch.object(hybrid, "get_vector_store", side_effect=[empty, FakeStore(FULL)]):
            self.assertIsNone(hybrid.get_hybrid_index(settings()))
            self.assertIsNotNone(hybrid.get_hybrid_index(settings()))

    def test_build_failure_returns_none_and_is_not_retried_until_reset(self):
        with patch.object(hybrid, "get_vector_store", side_effect=RuntimeError("boom")) as get_store:
            with self.assertLogs(hybrid.logger, level="ERROR"):
                self.assertIsNone(hybrid.get_hybrid_index(settings()))
            self.assertIsNone(hybrid.get_hybrid_index(settings()))
            self.assertEqual(get_store.call_count, 1)
        hybrid.reset_hybrid_index()
        with patch.object(hybrid, "get_vector_store", return_value=FakeStore(FULL)):
            self.assertIsNotNone(hybrid.get_hybrid_index(settings()))

    def test_reset_forces_a_rebuild(self):
        store = FakeStore(FULL)
        with patch.object(hybrid, "get_vector_store", return_value=store):
            first = hybrid.get_hybrid_index(settings())
            hybrid.reset_hybrid_index()
            self.assertIsNot(hybrid.get_hybrid_index(settings()), first)
        self.assertEqual(len(store.calls), 2)


class BM25Tests(unittest.TestCase):
    def test_rarer_and_more_frequent_terms_score_higher(self):
        bm25 = hybrid._BM25([["a", "b"], ["b", "c"], ["c", "c", "d"], ["e"]])
        scores = bm25.scores(["c"])
        self.assertGreater(scores[2], scores[1])   # more occurrences of c
        self.assertEqual(scores[0], 0)
        self.assertGreater(bm25.scores(["d"])[2], bm25.scores(["c"])[2])  # d is rarer than c
        self.assertEqual(float(bm25.scores(["missing"]).sum()), 0.0)

    def test_z_of_a_constant_vector_is_zero(self):
        np.testing.assert_array_equal(hybrid._z(np.ones(3, dtype=np.float32)), np.zeros(3))


try:
    import pythainlp  # noqa: F401
except ImportError:  # the real tokenizer is only exercised where the dependency is installed
    pythainlp = None


@unittest.skipIf(pythainlp is None, "pythainlp not installed")
class TokenizeTests(unittest.TestCase):
    def test_thai_digits_thousand_commas_and_stopwords(self):
        tokens = hybrid.tokenize("ทุนการศึกษา ๕๖,๐๐๐ บาท ที่ ได้")
        self.assertIn("56000", tokens)
        self.assertNotIn("ที่", tokens)
        self.assertNotIn("ได้", tokens)

    def test_lowercases_and_drops_punctuation(self):
        self.assertEqual(hybrid.tokenize("GPAX, (3.00)")[0], "gpax")
        self.assertNotIn(",", hybrid.tokenize("GPAX, (3.00)"))


if __name__ == "__main__":
    unittest.main()


class ConfigTests(unittest.TestCase):
    def test_retrieval_mode_and_alpha_validation(self):
        from pydantic import ValidationError

        from config import Settings

        self.assertEqual(Settings(_env_file=None).retrieval_mode, "hybrid")
        self.assertEqual(Settings(_env_file=None, RETRIEVAL_MODE="dense").retrieval_mode, "dense")
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, RETRIEVAL_MODE="sparse")
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, HYBRID_ALPHA=1.5)
