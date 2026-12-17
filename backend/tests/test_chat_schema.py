import unittest

from pydantic import ValidationError

from schemas.chat import AskRequest


class AskRequestTests(unittest.TestCase):
    def test_trims_question(self):
        self.assertEqual(AskRequest(question="  hello  ").question, "hello")

    def test_rejects_blank_question(self):
        with self.assertRaises(ValidationError):
            AskRequest(question=" \t\n ")

    def test_rejects_question_over_limit(self):
        with self.assertRaises(ValidationError):
            AskRequest(question="a" * 1501)

    def test_rejects_sensitive_values(self):
        for question in (
            "api_key=sk-test-value-that-is-long-enough",
            "เลขบัตรประชาชน 1101700203456",
            "1101700203456",
            "บัตรประชาชนผมคือ 1-1017-00203-45-6",
            "ของฉัน1101700203456ครับ",
            "รหัสผ่านคือ Abc12345",
            "รหัสผ่านของผมคือ qwerty",
            "รหัสผ่าน: hunter2",
            "คีย์ API ของฉัน",
        ):
            with self.subTest(question=question):
                with self.assertRaises(ValidationError):
                    AskRequest(question=question)

    def test_allows_normal_questions_that_mention_sensitive_topics(self):
        for question in (
            "ลืมรหัสผ่าน WiFi ทำยังไง",
            "เปลี่ยนรหัสผ่านได้ที่ไหน",
            "รหัสผ่านคืออะไร",
            "ต้องใช้สำเนาบัตรประชาชนไหม",
            "บัตรประชาชนหายสมัครทุนได้ไหม",
            "รหัสนักศึกษา 65070501234 ลงทะเบียนไม่ได้",
            "โทร 02-470-8000",
            "ค่าเทอม 25000 บาท ปี 2569",
        ):
            with self.subTest(question=question):
                self.assertEqual(AskRequest(question=question).question, question)

    def test_pinned_doc_ids_default_to_empty(self):
        self.assertEqual(AskRequest(question="hello").pinned_doc_ids, [])

    def test_accepts_pinned_doc_ids(self):
        request = AskRequest(question="hello", pinned_doc_ids=["a", "b"])
        self.assertEqual(request.pinned_doc_ids, ["a", "b"])

    def test_rejects_too_many_or_too_long_pinned_doc_ids(self):
        for ids in (["x"] * 11, ["x" * 201], [1], "abc"):
            with self.subTest(ids=ids):
                with self.assertRaises(ValidationError):
                    AskRequest(question="hello", pinned_doc_ids=ids)

    def test_rejects_attachment_fields(self):
        with self.assertRaises(ValidationError):
            AskRequest(question="hello", attachments=[])


if __name__ == "__main__":
    unittest.main()
