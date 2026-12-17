import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LanguageProvider } from "../i18n/LanguageContext";
import MessageBubble from "./MessageBubble";
import type { Source } from "../types";

function renderAssistant(content: string, sources: Source[] = []) {
  return render(
    <LanguageProvider>
      <MessageBubble
        message={{
          id: "render-test",
          role: "assistant",
          content,
          sources,
          status: "success",
          timestamp: Date.now(),
        }}
      />
    </LanguageProvider>
  );
}

describe("MessageBubble Markdown rendering", () => {
  it("renders GFM tables as semantic tables", () => {
    const { container } = renderAssistant(
      "| Topic | Answer |\n| --- | --- |\n| Registration | Open |"
    );

    expect(container.querySelector("table")).not.toBeNull();
    expect(container.querySelector(".md-table-wrapper")).not.toBeNull();
    expect(container.querySelectorAll("th")).toHaveLength(2);
  });

  it("does not create clickable unsafe protocol links", () => {
    const { container } = renderAssistant(
      "[unsafe](javascript:alert(1)) [safe](https://example.com)"
    );

    expect(container.querySelector('a[href^="javascript:"]')).toBeNull();
    expect(container.querySelector('a[href="https://example.com/"]')).not.toBeNull();
  });

  it("does not inject raw HTML or event handlers", () => {
    const { container } = renderAssistant('<img src=x onerror="alert(1)" />');
    const markdown = container.querySelector(".message-markdown");

    expect(markdown?.querySelector("img")).toBeNull();
    expect(container.querySelector("[onerror]")).toBeNull();
  });
});

describe("MessageBubble actions", () => {
  it("shows a retry button on an error message and calls it with the original question", () => {
    const onRetry = vi.fn();
    render(
      <LanguageProvider>
        <MessageBubble
          message={{
            id: "e1",
            role: "assistant",
            content: "Sorry, something failed.",
            status: "error",
            originalQuestion: "What is the deadline?",
            timestamp: Date.now(),
          }}
          onRetry={onRetry}
        />
      </LanguageProvider>
    );
    expect(screen.getByRole("alert").textContent).toContain("Sorry");
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledWith("What is the deadline?");
  });

  it("opens the sources directly from a visible button with the count", () => {
    const onViewSources = vi.fn();
    render(
      <LanguageProvider>
        <MessageBubble
          message={{
            id: "s1",
            role: "assistant",
            content: "Answer",
            sources: [{ title: "Handbook", source: "handbook.pdf", department: "", page: "", url: "", id: "h1" }],
            status: "success",
            timestamp: Date.now(),
          }}
          onViewSources={onViewSources}
        />
      </LanguageProvider>
    );
    fireEvent.click(screen.getByRole("button", { name: "View sources (1)" }));
    expect(onViewSources).toHaveBeenCalledTimes(1);
  });

  it("renders the user message without an assistant avatar or markdown", () => {
    const { container } = render(
      <LanguageProvider>
        <MessageBubble message={{ id: "u1", role: "user", content: "Hello", status: "success", timestamp: Date.now() }} />
      </LanguageProvider>
    );
    expect(container.querySelector(".bubble-user")?.textContent).toBe("Hello");
    expect(container.querySelector(".avatar")).toBeNull();
  });
});
