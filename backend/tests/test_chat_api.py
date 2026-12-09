import logging
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class ChatApiTests(unittest.TestCase):
    def test_unexpected_error_is_sanitized_and_logged(self):
        client = TestClient(app)

        with (
            patch(
                "api.chat.answer_question",
                side_effect=RuntimeError("gateway secret details"),
            ),
            self.assertLogs("api.chat", level=logging.INFO) as logs,
        ):
            response = client.post(
                "/chat/ask",
                json={"question": "test question"},
            )

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Internal server error"})
        self.assertNotIn("gateway secret details", response.text)
        self.assertTrue(
            any(
                "outcome=error" in message
                and "exception=RuntimeError" in message
                for message in logs.output
            )
        )

    def test_pinned_doc_ids_go_to_the_service_and_doc_ids_come_back(self):
        client = TestClient(app)
        result = {"answer": "a", "sources": [], "doc_ids": ["d1"]}

        with patch("api.chat.answer_question", return_value=result) as answer_question:
            response = client.post(
                "/chat/ask",
                json={"question": "แล้วสมัครยังไง", "pinned_doc_ids": ["d1", "d2"]},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["doc_ids"], ["d1"])
        self.assertEqual(answer_question.call_args.args[1:], ("แล้วสมัครยังไง", ["d1", "d2"]))

    def test_request_without_pins_still_works(self):
        client = TestClient(app)

        with patch("api.chat.answer_question", return_value={"answer": "a", "sources": []}) as answer_question:
            response = client.post("/chat/ask", json={"question": "hello"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["doc_ids"], [])
        self.assertEqual(answer_question.call_args.args[2], [])


if __name__ == "__main__":
    unittest.main()
