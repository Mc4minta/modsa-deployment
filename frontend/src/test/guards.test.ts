import { describe, expect, it } from "vitest";
import { MAX_QUESTION_LENGTH, validateQuestion } from "../utils/guards";

describe("question guardrails", () => {
  it("trims valid input and rejects empty input", () => {
    expect(validateQuestion("  What is the process?  ")).toMatchObject({
      valid: true,
      value: "What is the process?",
    });
    expect(validateQuestion(" \n\t ")).toMatchObject({ valid: false, errorCode: "empty" });
  });

  it("enforces the Unicode-aware character limit", () => {
    const tooLong = "ก".repeat(MAX_QUESTION_LENGTH + 1);
    expect(validateQuestion(tooLong)).toMatchObject({
      valid: false,
      errorCode: "too_long",
      maxLength: MAX_QUESTION_LENGTH,
    });
  });

  it.each([
    "password: hunter2",
    "api_key=sk-abcdefghijklmnopqrstuvwxyz",
    "1234567890123",
    "เลขบัตรประชาชน 1234567890123",
    "บัตรประชาชนผมคือ 1-1017-00203-45-6",
    "ของฉัน1101700203456ครับ",
    "รหัสผ่านคือ Abc12345",
    "รหัสผ่านของผมคือ qwerty",
    "รหัสผ่าน: hunter2",
    "คีย์ API ของฉัน",
  ])("rejects sensitive input: %s", (value) => {
    expect(validateQuestion(value)).toMatchObject({ valid: false, errorCode: "sensitive" });
  });

  it.each([
    "ลืมรหัสผ่าน WiFi ทำยังไง",
    "เปลี่ยนรหัสผ่านได้ที่ไหน",
    "รหัสผ่านคืออะไร",
    "ต้องใช้สำเนาบัตรประชาชนไหม",
    "บัตรประชาชนหายสมัครทุนได้ไหม",
    "รหัสนักศึกษา 65070501234 ลงทะเบียนไม่ได้",
    "โทร 02-470-8000",
    "ค่าเทอม 25000 บาท ปี 2569",
  ])("allows normal questions that mention sensitive topics: %s", (value) => {
    expect(validateQuestion(value)).toMatchObject({ valid: true, value });
  });
});
