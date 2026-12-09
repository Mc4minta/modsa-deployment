import logging
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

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
        settings = SimpleNamespace(retrieval_k=4, academic_term_note="")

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
        settings = SimpleNamespace(retrieval_k=4, academic_term_note="Current term: 1/2569.")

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
        settings = SimpleNamespace(retrieval_k=3, retrieval_min_relevance=0.50)
        with patch.object(rag_service, "get_vector_store", return_value=store):
            self.assertEqual(rag_service.retrieve_documents(settings, "q"), docs)

    def test_returns_nothing_when_best_chunk_is_below_threshold(self):
        store, _ = self._store(0.49, 0.40)
        settings = SimpleNamespace(retrieval_k=2, retrieval_min_relevance=0.50)
        with patch.object(rag_service, "get_vector_store", return_value=store):
            self.assertEqual(rag_service.retrieve_documents(settings, "q"), [])

    def test_zero_threshold_disables_gating(self):
        store, docs = self._store(0.10)
        settings = SimpleNamespace(retrieval_k=1, retrieval_min_relevance=0.0)
        with patch.object(rag_service, "get_vector_store", return_value=store):
            self.assertEqual(rag_service.retrieve_documents(settings, "q"), docs)

    def test_empty_store_returns_nothing(self):
        settings = SimpleNamespace(retrieval_k=4, retrieval_min_relevance=0.50)
        with patch.object(rag_service, "get_vector_store", return_value=self._store()[0]):
            self.assertEqual(rag_service.retrieve_documents(settings, "q"), [])

    def test_irrelevant_question_skips_llm_and_returns_no_sources(self):
        store, _ = self._store(0.40)
        settings = SimpleNamespace(retrieval_k=1, retrieval_min_relevance=0.50, academic_term_note="")
        with (
            patch.object(rag_service, "get_vector_store", return_value=store),
            patch.object(rag_service, "build_llm") as build_llm,
        ):
            result = rag_service.answer_question(settings, "วันนี้อากาศเป็นยังไง")
        build_llm.assert_not_called()
        self.assertEqual(result, {"answer": rag_service.NO_VERIFIED_INFO_TH, "sources": []})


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
