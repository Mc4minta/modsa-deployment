/**
 * API client for the backend chat contract.
 *
 * The caller owns request identity and cancellation. This module deliberately
 * does not keep a module-global AbortController, so one request cannot clear
 * or abort another request by accident.
 */
import type { AskQuestionResponse, HistoryTurn, Source } from "../types";

const configuredApiUrl = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");
const API_URL = configuredApiUrl || "/api";
const DEFAULT_TIMEOUT_MS = 45_000;
const MAX_ANSWER_LENGTH = 100_000;
export const MAX_DOC_IDS = 10; // keep in sync with MAX_PINNED_DOC_IDS in backend/schemas/chat.py
const MAX_DOC_ID_LENGTH = 200;
// Keep in sync with MAX_HISTORY_* in backend/schemas/chat.py.
export const MAX_HISTORY_TURNS = 3;
const MAX_HISTORY_QUESTION_LENGTH = 500;
const MAX_HISTORY_ANSWER_LENGTH = 600;

export type ApiErrorCode =
  | "UNKNOWN"
  | "VALIDATION"
  | "AUTH"
  | "RATE_LIMIT"
  | "HTTP"
  | "SERVER"
  | "TIMEOUT"
  | "ABORT"
  | "NETWORK"
  | "MALFORMED";

export interface ApiErrorOptions {
  code?: ApiErrorCode;
  status?: number | null;
  details?: unknown;
  cause?: unknown;
}

export class ApiError extends Error {
  code: ApiErrorCode;
  status: number | null;
  details: unknown;

  constructor(message: string, { code = "UNKNOWN", status = null, details = null, cause }: ApiErrorOptions = {}) {
    super(message, cause !== undefined ? { cause } : undefined);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

function getErrorDetail(body: unknown): string {
  if (!body) return "";
  if (typeof body === "string") return body.slice(0, 500);
  if (isPlainObject(body)) {
    if (typeof body.detail === "string") return body.detail.slice(0, 500);
    if (Array.isArray(body.detail)) return "Validation failed";
    if (typeof body.message === "string") return body.message.slice(0, 500);
  }
  return "";
}

function errorForStatus(status: number, body: unknown): ApiError {
  const detail = getErrorDetail(body);
  if (status === 400 || status === 422) {
    return new ApiError(detail || "The request was not valid.", {
      code: "VALIDATION",
      status,
      details: body,
    });
  }
  if (status === 401 || status === 403) {
    return new ApiError(detail || "The request is not authorized.", {
      code: "AUTH",
      status,
      details: body,
    });
  }
  if (status === 429) {
    return new ApiError(detail || "Too many requests. Please try again later.", {
      code: "RATE_LIMIT",
      status,
      details: body,
    });
  }
  return new ApiError(detail || `The server returned ${status}.`, {
    code: status >= 500 ? "SERVER" : "HTTP",
    status,
    details: body,
  });
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export function isSafeUrl(value: unknown): boolean {
  if (typeof value !== "string" || !value.trim()) return false;
  try {
    const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost";
    const url = new URL(value, origin);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

export function normalizeSource(source: unknown, index: number = 0): Source | null {
  if (!isPlainObject(source)) return null;

  const normalized: Source = {
    title: typeof source.title === "string" ? source.title.slice(0, 300) : "",
    source: typeof source.source === "string" ? source.source.slice(0, 500) : "",
    department:
      typeof source.department === "string" ? source.department.slice(0, 200) : "",
    page: typeof source.page === "number" || typeof source.page === "string" ? source.page : "",
    url: isSafeUrl(source.url) ? (source.url as string) : "",
    id: typeof source.id === "string" ? source.id.slice(0, 160) : `source-${index + 1}`,
  };

  return normalized.title || normalized.source || normalized.url || normalized.department
    ? normalized
    : null;
}

export function normalizeDocIds(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  const ids = value.filter(
    (id): id is string => typeof id === "string" && id.length > 0 && id.length <= MAX_DOC_ID_LENGTH
  );
  return [...new Set(ids)].slice(0, MAX_DOC_IDS);
}

/** Cut by code points, so an emoji is never split in half. */
function clip(text: string, length: number): string {
  return Array.from(text).slice(0, length).join("");
}

function historyPayload(history: HistoryTurn[]) {
  return history.slice(-MAX_HISTORY_TURNS).map((turn) => ({
    question: clip(turn.question, MAX_HISTORY_QUESTION_LENGTH),
    answer: clip(turn.answer, MAX_HISTORY_ANSWER_LENGTH),
    doc_ids: normalizeDocIds(turn.docIds),
  }));
}

export function normalizeChatResponse(data: unknown): AskQuestionResponse {
  if (!isPlainObject(data) || typeof data.answer !== "string") {
    throw new ApiError("The server returned an invalid answer.", {
      code: "MALFORMED",
      details: data,
    });
  }

  if (data.answer.length > MAX_ANSWER_LENGTH) {
    throw new ApiError("The server returned an oversized answer.", {
      code: "MALFORMED",
      details: { length: data.answer.length },
    });
  }

  if (data.sources !== undefined && !Array.isArray(data.sources)) {
    throw new ApiError("The server returned invalid source data.", {
      code: "MALFORMED",
      details: data,
    });
  }

  return {
    answer: data.answer,
    sources: ((data.sources as unknown[]) || [])
      .slice(0, 100)
      .map((source, index) => normalizeSource(source, index))
      .filter((source): source is Source => source !== null),
    docIds: normalizeDocIds(data.doc_ids),
  };
}

interface ComposedSignal {
  signal: AbortSignal;
  wasTimedOut: () => boolean;
  cleanup: () => void;
}

function composeAbortSignal(signal: AbortSignal | undefined, timeoutMs: number): ComposedSignal {
  const controller = new AbortController();
  let timedOut = false;
  let timeoutId: ReturnType<typeof setTimeout> | null = null;

  const abortFromCaller = () => controller.abort(signal?.reason);
  if (signal) {
    if (signal.aborted) abortFromCaller();
    else signal.addEventListener("abort", abortFromCaller, { once: true });
  }

  if (timeoutMs > 0) {
    timeoutId = setTimeout(() => {
      timedOut = true;
      controller.abort("timeout");
    }, timeoutMs);
  }

  return {
    signal: controller.signal,
    wasTimedOut: () => timedOut,
    cleanup: () => {
      if (timeoutId) clearTimeout(timeoutId);
      signal?.removeEventListener("abort", abortFromCaller);
    },
  };
}

export interface AskQuestionOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
  /** doc_ids the previous answer used, so a vague follow-up is searched in the same documents. */
  pinnedDocIds?: string[];
  /** Earlier turns of this chat, oldest first. */
  history?: HistoryTurn[];
}

export async function askQuestion(
  question: string,
  { signal, timeoutMs = DEFAULT_TIMEOUT_MS, pinnedDocIds = [], history = [] }: AskQuestionOptions = {}
): Promise<AskQuestionResponse> {
  if (typeof question !== "string" || !question.trim()) {
    throw new ApiError("Question cannot be empty.", { code: "VALIDATION", status: 422 });
  }

  const composed = composeAbortSignal(signal, timeoutMs);
  try {
    let response: Response;
    try {
      response = await fetch(`${API_URL}/chat/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: question.trim(),
          // Only sent when there is something to pin, so the request is unchanged otherwise.
          ...(pinnedDocIds.length > 0 ? { pinned_doc_ids: normalizeDocIds(pinnedDocIds) } : {}),
          ...(history.length > 0 ? { history: historyPayload(history) } : {}),
        }),
        signal: composed.signal,
      });
    } catch (error) {
      if (composed.wasTimedOut()) {
        throw new ApiError("The request timed out.", { code: "TIMEOUT", cause: error });
      }
      if (composed.signal.aborted) {
        throw new ApiError("The request was cancelled.", { code: "ABORT", cause: error });
      }
      throw new ApiError("Unable to reach the server.", { code: "NETWORK", cause: error });
    }

    if (response.status === 401) window.dispatchEvent(new Event("modsa:unauthorized"));
    let body: unknown = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        body = await response.json();
      } catch (error) {
        if (!response.ok) body = null;
        else {
          throw new ApiError("The server returned invalid JSON.", {
            code: "MALFORMED",
            status: response.status,
            cause: error,
          });
        }
      }
    } else {
      const text = await response.text();
      body = text ? { detail: text } : null;
    }

    if (!response.ok) throw errorForStatus(response.status, body);
    return normalizeChatResponse(body);
  } finally {
    composed.cleanup();
  }
}

/** Backward-compatible no-op. Cancellation is now owned by the chat hook. */
export function cancelRequest(): boolean {
  return false;
}

export async function checkHealth({ signal, timeoutMs = 10_000 }: AskQuestionOptions = {}): Promise<boolean> {
  const composed = composeAbortSignal(signal, timeoutMs);
  try {
    const response = await fetch(`${API_URL}/health`, { signal: composed.signal });
    return response.ok;
  } catch {
    return false;
  } finally {
    composed.cleanup();
  }
}

export { API_URL, DEFAULT_TIMEOUT_MS };
