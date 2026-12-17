export const MAX_QUESTION_LENGTH = 1500;

const SECRET_PATTERNS = [
  /\b(?:password|passwd|pwd)\s*[:=]\s*\S+/iu,
  /\b(?:api[ _-]?key|access[ _-]?token|client[ _-]?secret|secret|token)\s*[:=]\s*\S+/iu,
  /\b(?:sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})\b/u,
  /\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/u,
  /-----BEGIN [A-Z ]+ PRIVATE KEY-----/u,
  /\bprivate[ _-]?key\s*[:=]\s*\S+/iu,
];

// Block actual values, not topics: "ลืมรหัสผ่านทำยังไง" is a normal question,
// "รหัสผ่านคือ abc123" is not. Keep in sync with backend/schemas/chat.py.
const THAI_SECRET_PATTERNS = [
  /คีย์\s*API/iu,
  /รหัสผ่าน(?:\s*ของ(?:ฉัน|ผม|หนู|เรา))?\s*(?:คือ|[:=])\s*[!-~]+/iu,
  // 13-digit national ID anywhere in the text, with optional spaces or dashes between digits
  /(?<!\d)\d(?:[\s-]?\d){12}(?!\d)/u,
];

export type QuestionErrorCode = "empty" | "too_long" | "sensitive";

export type ValidateQuestionResult =
  | { valid: true; value: string }
  | { valid: false; errorCode: QuestionErrorCode; maxLength?: number };

export interface ValidateQuestionOptions {
  maxLength?: number;
}

export function normalizeQuestion(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

export function containsSensitiveInput(value: unknown): boolean {
  const question = normalizeQuestion(value);
  return [...SECRET_PATTERNS, ...THAI_SECRET_PATTERNS].some((pattern) => pattern.test(question));
}

export function validateQuestion(
  value: unknown,
  options: ValidateQuestionOptions = {}
): ValidateQuestionResult {
  const maxLength = options.maxLength ?? MAX_QUESTION_LENGTH;
  const question = normalizeQuestion(value);

  if (!question) return { valid: false, errorCode: "empty" };

  if (Array.from(question).length > maxLength) {
    return { valid: false, errorCode: "too_long", maxLength };
  }

  if (containsSensitiveInput(question)) {
    return { valid: false, errorCode: "sensitive" };
  }

  return { valid: true, value: question };
}
