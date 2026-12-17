import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  askQuestion,
  normalizeChatResponse,
  normalizeDocIds,
  normalizeSource,
} from "../services/api";

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

let fetchMock: ReturnType<typeof vi.fn>;

describe("chat API contract", () => {
  beforeEach(() => {
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it("normalizes answers and removes unsafe or empty sources", () => {
    const result = normalizeChatResponse({
      answer: "Grounded answer",
      sources: [
        { title: "Handbook", url: "https://example.com/handbook" },
        { title: "Unsafe", url: "javascript:alert(1)" },
        null,
        {},
      ],
    });

    expect(result).toEqual({
      answer: "Grounded answer",
      sources: [
        {
          title: "Handbook",
          source: "",
          department: "",
          page: "",
          url: "https://example.com/handbook",
          id: "source-1",
        },
        {
          title: "Unsafe",
          source: "",
          department: "",
          page: "",
          url: "",
          id: "source-2",
        },
      ],
      docIds: [],
    });
    expect(normalizeSource({ title: "", source: "" })).toBeNull();
  });

  it("rejects malformed successful responses", () => {
    expect(() => normalizeChatResponse({ sources: [] })).toThrowError(ApiError);
    expect(() => normalizeChatResponse({ answer: "ok", sources: {} })).toThrowError(
      expect.objectContaining({ code: "MALFORMED" })
    );
  });

  it.each([
    [422, "VALIDATION"],
    [429, "RATE_LIMIT"],
    [500, "SERVER"],
  ])("maps HTTP %s to a typed error", async (status: number, code: string) => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: `error-${status}` }, status));

    await expect(askQuestion("question")).rejects.toMatchObject({ code, status });
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/chat/ask"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ question: "question" }),
      })
    );
  });

  it("keeps only valid, unique doc_ids and at most 10", () => {
    expect(normalizeDocIds(undefined)).toEqual([]);
    expect(normalizeDocIds("abc")).toEqual([]);
    expect(normalizeDocIds(["a", "a", "", 3, null, "x".repeat(201), "b"])).toEqual(["a", "b"]);
    expect(normalizeDocIds(Array.from({ length: 15 }, (_, i) => `d${i}`))).toHaveLength(10);
    expect(normalizeChatResponse({ answer: "ok", sources: [], doc_ids: ["d1"] }).docIds).toEqual(["d1"]);
  });

  it("sends pinned_doc_ids only when there are some", async () => {
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse({ answer: "ok", sources: [] })));

    await askQuestion("แล้วสมัครยังไง", { pinnedDocIds: ["d1", "d2"] });
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      question: "แล้วสมัครยังไง",
      pinned_doc_ids: ["d1", "d2"],
    });

    await askQuestion("hello", { pinnedDocIds: [] });
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ question: "hello" });
  });

  it("sends at most three clipped history turns, and none for a first question", async () => {
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse({ answer: "ok", sources: [] })));
    const turn = (n: number) => ({ question: `q${n}`, answer: "😀".repeat(700), docIds: [`d${n}`] });

    await askQuestion("แล้วสมัครยังไง", { history: [turn(1), turn(2), turn(3), turn(4)] });
    const { history } = JSON.parse(fetchMock.mock.calls[0][1].body);
    expect(history.map((item: { question: string }) => item.question)).toEqual(["q2", "q3", "q4"]);
    expect(history[0]).toEqual({ question: "q2", answer: "😀".repeat(600), doc_ids: ["d2"] });

    await askQuestion("hello", { history: [] });
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ question: "hello" });
  });

  it("maps caller cancellation to ABORT and timeout to TIMEOUT", async () => {
    fetchMock.mockImplementation((_: RequestInfo | URL, options: RequestInit & { signal: AbortSignal }) => new Promise((resolve, reject) => {
      options.signal.addEventListener("abort", () => {
        reject(Object.assign(new Error("aborted"), { name: "AbortError" }));
      });
      void resolve;
    }));

    const caller = new AbortController();
    const cancelled = askQuestion("cancel me", { signal: caller.signal, timeoutMs: 100 });
    caller.abort();
    await expect(cancelled).rejects.toMatchObject({ code: "ABORT" });

    vi.useFakeTimers();
    const timedOut = expect(
      askQuestion("time out", { timeoutMs: 5 })
    ).rejects.toMatchObject({ code: "TIMEOUT" });
    await vi.advanceTimersByTimeAsync(6);
    await timedOut;
  });
});
