import logging
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from core.hybrid import HybridResult
from services import rag_service


class RagServiceTests(unittest.TestCase):
    def test_empty_llm_content_uses_safe_fallback_and_logs_finish_reason(self):
        document = SimpleNamespace(
            metadata={"source": "handbook.pdf"},
            page_content="Verified context",
        )
        response = SimpleNamespace(
            content="",
            response_metadata={"finish_reason": "length"},
        )
        settings = SimpleNamespace(retrieval_mode="dense", retrieval_k=4, academic_term_note="")

        with (
            patch.object(rag_service, "retrieve_documents", return_value=[document]),
            patch.object(rag_service, "build_llm") as build_llm,
            self.assertLogs(rag_service.logger, level=logging.WARNING) as logs,
        ):
            build_llm.return_value.invoke.return_value = response
            result = rag_service.answer_question(settings, "What is this?")

        self.assertEqual(result["answer"], rag_service.NO_VERIFIED_INFO_EN)
        self.assertEqual(result["sources"], [{"source": "handbook.pdf"}])
        self.assertIn("finish_reason=length", "\n".join(logs.output))

    def test_system_prompt_contains_today_and_term_note(self):
        document = SimpleNamespace(metadata={"source": "handbook.pdf"}, page_content="Verified context")
        settings = SimpleNamespace(retrieval_mode="dense", retrieval_k=4, academic_term_note="Current term: 1/2569.")

        with (
            patch.object(rag_service, "retrieve_documents", return_value=[document]),
            patch.object(rag_service, "build_llm") as build_llm,
        ):
            build_llm.return_value.invoke.return_value = SimpleNamespace(content="ok")
            rag_service.answer_question(settings, "What is this?")

        system_message = build_llm.return_value.invoke.call_args.args[0][0]
        self.assertRegex(system_message.content, r"Today's date is \d{4}-\d{2}-\d{2} \(Buddhist Era year \d{4}\)\.")
        self.assertIn("Current term: 1/2569.", system_message.content)
        self.assertIn("Verified context", system_message.content)


class RetrieveDocumentsTests(unittest.TestCase):
    @staticmethod
    def _store(*cosines):
        docs = [SimpleNamespace(metadata={"source": f"doc{i}"}, page_content=f"text{i}") for i in range(len(cosines))]
        store = SimpleNamespace()
        store.similarity_search_with_score = lambda question, k: [
            (doc, 2 - 2 * cosine) for doc, cosine in zip(docs, cosines)  # squared l2 of unit vectors
        ]
        return store, docs

    def test_cosine_from_l2_distance(self):
        self.assertAlmostEqual(rag_service.cosine_from_l2_distance(0.0), 1.0)
        self.assertAlmostEqual(rag_service.cosine_from_l2_distance(0.6), 0.7)
        self.assertAlmostEqual(rag_service.cosine_from_l2_distance(2.0), 0.0)

    def test_returns_all_chunks_when_best_one_is_relevant(self):
        store, docs = self._store(0.70, 0.45, 0.30)
        settings = SimpleNamespace(retrieval_mode="dense", retrieval_k=3, retrieval_min_relevance=0.50)
        with patch.object(rag_service, "get_vector_store", return_value=store):
            self.assertEqual(rag_service.retrieve_documents(settings, "q"), docs)

    def test_returns_nothing_when_best_chunk_is_below_threshold(self):
        store, _ = self._store(0.49, 0.40)
        settings = SimpleNamespace(retrieval_mode="dense", retrieval_k=2, retrieval_min_relevance=0.50)
        with patch.object(rag_service, "get_vector_store", return_value=store):
            self.assertEqual(rag_service.retrieve_documents(settings, "q"), [])

    def test_zero_threshold_disables_gating(self):
        store, docs = self._store(0.10)
        settings = SimpleNamespace(retrieval_mode="dense", retrieval_k=1, retrieval_min_relevance=0.0)
        with patch.object(rag_service, "get_vector_store", return_value=store):
            self.assertEqual(rag_service.retrieve_documents(settings, "q"), docs)

    def test_empty_store_returns_nothing(self):
        settings = SimpleNamespace(retrieval_mode="dense", retrieval_k=4, retrieval_min_relevance=0.50)
        with patch.object(rag_service, "get_vector_store", return_value=self._store()[0]):
            self.assertEqual(rag_service.retrieve_documents(settings, "q"), [])

    def test_irrelevant_question_skips_llm_and_returns_no_sources(self):
        store, _ = self._store(0.40)
        settings = SimpleNamespace(retrieval_mode="dense", retrieval_k=1, retrieval_min_relevance=0.50, academic_term_note="")
        with (
            patch.object(rag_service, "get_vector_store", return_value=store),
            patch.object(rag_service, "build_llm") as build_llm,
        ):
            result = rag_service.answer_question(settings, "วันนี้อากาศเป็นยังไง")
        build_llm.assert_not_called()
        self.assertEqual(result, {"answer": rag_service.NO_VERIFIED_INFO_TH, "sources": [], "doc_ids": []})


class SplitSourcesLineTests(unittest.TestCase):
    def test_removes_line_and_returns_numbers(self):
        self.assertEqual(
            rag_service.split_sources_line("คำตอบ\n\nSOURCES: 1,3", 4),
            ("คำตอบ", [1, 3]),
        )

    def test_accepts_formatting_around_the_line(self):
        for line in ("**SOURCES: 2**", "`SOURCES: [2]`", "sources : 2 ,"):
            with self.subTest(line=line):
                self.assertEqual(rag_service.split_sources_line(f"ok\n{line}", 4), ("ok", [2]))

    def test_none_means_no_passage_was_used(self):
        self.assertEqual(rag_service.split_sources_line("ไม่พบข้อมูล\nSOURCES: none", 4), ("ไม่พบข้อมูล", []))

    def test_missing_or_unusable_line_returns_none(self):
        for answer in ("no line here", "ok\nSOURCES: 9", "ok\nSOURCES: 0"):
            with self.subTest(answer=answer):
                self.assertIsNone(rag_service.split_sources_line(answer, 4)[1])

    def test_ignores_out_of_range_and_duplicates(self):
        self.assertEqual(rag_service.split_sources_line("ok\nSOURCES: 2, 2, 9, 1", 4)[1], [2, 1])

    def test_only_a_line_by_itself_is_removed(self):
        text = "Use the SOURCES: 1 form.\nSOURCES: 2"
        self.assertEqual(rag_service.split_sources_line(text, 4), ("Use the SOURCES: 1 form.", [2]))


class AnswerQuestionCitationTests(unittest.TestCase):
    @staticmethod
    def _docs():
        return [
            SimpleNamespace(metadata={"source": f"s{i}.md", "doc_id": f"d{i}"}, page_content=f"text{i}")
            for i in (1, 2, 3)
        ]

    def _answer(self, llm_text, pinned=()):
        settings = SimpleNamespace(retrieval_mode="dense", retrieval_k=3, academic_term_note="")
        with (
            patch.object(rag_service, "retrieve_documents", return_value=self._docs()) as retrieve,
            patch.object(rag_service, "known_pinned_doc_ids", side_effect=lambda s, ids: list(ids)),
            patch.object(rag_service, "build_llm") as build_llm,
        ):
            build_llm.return_value.invoke.return_value = SimpleNamespace(content=llm_text)
            return rag_service.answer_question(settings, "q", pinned), retrieve

    def test_sources_and_doc_ids_are_only_the_cited_passages(self):
        result, _ = self._answer("answer\nSOURCES: 1,3")
        self.assertEqual(result["answer"], "answer")
        self.assertEqual([s["source"] for s in result["sources"]], ["s1.md", "s3.md"])
        self.assertEqual(result["doc_ids"], ["d1", "d3"])

    def test_missing_line_keeps_all_sources_and_pins_nothing(self):
        result, _ = self._answer("answer without the line")
        self.assertEqual(len(result["sources"]), 3)
        self.assertEqual(result["doc_ids"], [])

    def test_none_returns_no_sources(self):
        result, _ = self._answer("ไม่พบข้อมูล\nSOURCES: none")
        self.assertEqual((result["sources"], result["doc_ids"]), ([], []))

    def test_pinned_ids_are_passed_to_retrieval(self):
        _, retrieve = self._answer("a\nSOURCES: 1", pinned=["d2"])
        self.assertEqual(retrieve.call_args.args[2], ["d2"])


class PinnedRetrievalTests(unittest.TestCase):
    class Store:
        """Fake Chroma: every doc has a distance, filters are honoured."""

        def __init__(self, distances):
            self.distances = distances  # {doc_id: distance}
            self.calls = []

        def similarity_search_with_score(self, question, k, filter=None):
            self.calls.append((k, filter))
            allowed = set(self.distances)
            if filter and "$in" in filter["doc_id"]:
                allowed &= set(filter["doc_id"]["$in"])
            if filter and "$nin" in filter["doc_id"]:
                allowed -= set(filter["doc_id"]["$nin"])
            rows = sorted((d, doc_id) for doc_id, d in self.distances.items() if doc_id in allowed)[:k]
            return [(SimpleNamespace(metadata={"doc_id": doc_id}, page_content=doc_id), d) for d, doc_id in rows]

    def _retrieve(self, store, pinned, k=4, min_relevance=0.0):
        settings = SimpleNamespace(retrieval_mode="dense", retrieval_k=k, retrieval_min_relevance=min_relevance)
        with patch.object(rag_service, "get_vector_store", return_value=store):
            return [doc.metadata["doc_id"] for doc in rag_service.retrieve_documents(settings, "q", pinned)]

    def test_half_the_slots_come_from_pinned_documents(self):
        store = self.Store({"a": 0.5, "b": 0.6, "c": 0.7, "p1": 1.2, "p2": 1.3, "p3": 1.4})
        result = self._retrieve(store, ["p1", "p2", "p3"])
        self.assertEqual(sorted(result), ["a", "b", "p1", "p2"])
        self.assertEqual(store.calls[0], (2, {"doc_id": {"$in": ["p1", "p2", "p3"]}}))
        self.assertEqual(store.calls[1], (2, {"doc_id": {"$nin": ["p1", "p2", "p3"]}}))

    def test_results_are_ordered_by_distance(self):
        store = self.Store({"a": 0.5, "b": 0.6, "p1": 0.4, "p2": 1.3})
        self.assertEqual(self._retrieve(store, ["p1", "p2"]), ["p1", "a", "b", "p2"])

    def test_unused_pinned_slots_go_to_other_documents(self):
        store = self.Store({"a": 0.5, "b": 0.6, "c": 0.7, "d": 0.8, "p1": 0.9})
        result = self._retrieve(store, ["p1"])
        self.assertEqual(sorted(result), ["a", "b", "c", "p1"])
        self.assertEqual(store.calls[1][0], 3)

    def test_without_pins_one_unfiltered_search(self):
        store = self.Store({"a": 0.5, "b": 0.6})
        self.assertEqual(self._retrieve(store, []), ["a", "b"])
        self.assertEqual(store.calls, [(4, None)])

    def test_relevance_gate_uses_the_best_chunk_across_both_searches(self):
        store = self.Store({"a": 1.4, "p1": 1.2})  # cosines 0.30 and 0.40
        self.assertEqual(self._retrieve(store, ["p1"], min_relevance=0.5), [])
        store = self.Store({"a": 1.4, "p1": 0.8})  # best cosine 0.60
        self.assertEqual(sorted(self._retrieve(store, ["p1"], min_relevance=0.5)), ["a", "p1"])

    def test_known_pinned_doc_ids_drops_unknown_and_duplicates(self):
        settings = SimpleNamespace()
        with patch.object(rag_service, "get_known_doc_ids", return_value=frozenset({"d1", "d2"})):
            self.assertEqual(rag_service.known_pinned_doc_ids(settings, ["d2", "evil", "d2", "d1"]), ["d2", "d1"])
        with patch.object(rag_service, "get_known_doc_ids") as known:
            self.assertEqual(rag_service.known_pinned_doc_ids(settings, []), [])
            known.assert_not_called()


class HybridRetrievalTests(unittest.TestCase):
    settings = SimpleNamespace(retrieval_mode="hybrid", retrieval_k=4, retrieval_min_relevance=0.50)
    docs = [SimpleNamespace(metadata={"doc_id": "d1"}, page_content="t1")]

    @staticmethod
    def _index(best_cosine, docs):
        index = SimpleNamespace(calls=[])

        def search(question, k, pinned):
            index.calls.append((question, k, list(pinned)))
            return HybridResult(docs=docs, best_cosine=best_cosine)

        index.search = search
        return index

    def test_uses_the_hybrid_index_with_k_and_pins(self):
        index = self._index(0.70, self.docs)
        with (
            patch.object(rag_service, "get_hybrid_index", return_value=index),
            patch.object(rag_service, "get_vector_store") as dense,
        ):
            self.assertEqual(rag_service.retrieve_documents(self.settings, "q", ["d9"]), self.docs)
        self.assertEqual(index.calls, [("q", 4, ["d9"])])
        dense.assert_not_called()

    def test_gate_uses_the_raw_cosine(self):
        with patch.object(rag_service, "get_hybrid_index", return_value=self._index(0.49, self.docs)):
            self.assertEqual(rag_service.retrieve_documents(self.settings, "q"), [])

    def test_falls_back_to_dense_search_when_there_is_no_index(self):
        store = SimpleNamespace(similarity_search_with_score=lambda question, k: [(self.docs[0], 0.6)])  # cosine 0.7
        with (
            patch.object(rag_service, "get_hybrid_index", return_value=None),
            patch.object(rag_service, "get_vector_store", return_value=store),
        ):
            self.assertEqual(rag_service.retrieve_documents(self.settings, "q"), self.docs)


class BuildDateContextTests(unittest.TestCase):
    NOW = datetime(2026, 12, 10, 23, 30, tzinfo=timezone.utc)  # already 11 Dec in Bangkok

    def test_uses_buddhist_year_and_thailand_date(self):
        settings = SimpleNamespace(academic_term_note="")
        self.assertEqual(
            rag_service.build_date_context(settings, now=self.NOW.astimezone(rag_service.THAILAND_TZ)),
            "Today's date is 2026-12-11 (Buddhist Era year 2569).",
        )

    def test_appends_term_note_only_when_set(self):
        now = self.NOW.astimezone(rag_service.THAILAND_TZ)
        with_note = rag_service.build_date_context(SimpleNamespace(academic_term_note="  Current term: 1/2569.  "), now=now)
        self.assertEqual(with_note.splitlines()[1], "Current term: 1/2569.")
        self.assertEqual(len(rag_service.build_date_context(SimpleNamespace(academic_term_note="   "), now=now).splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
