import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LanguageProvider } from "../i18n/LanguageContext";
import InputArea from "./InputArea";

function setup() {
  const onSend = vi.fn();
  render(
    <LanguageProvider>
      <InputArea onSend={onSend} isLoading={false} onStop={() => {}} sessionId="s1" />
    </LanguageProvider>
  );
  const box = screen.getByRole("textbox") as HTMLTextAreaElement;
  return { onSend, box };
}

describe("InputArea composer", () => {
  it("does not send while a Thai IME composition is active", () => {
    const { onSend, box } = setup();
    fireEvent.change(box, { target: { value: "ทุนการศึกษา" } });
    fireEvent.keyDown(box, { key: "Enter", keyCode: 229 });
    expect(onSend).not.toHaveBeenCalled();
  });

  it("warns at 90% of the limit and states when the limit is reached", () => {
    const { box } = setup();
    fireEvent.change(box, { target: { value: "ก".repeat(1350) } });
    expect(screen.getByText("1350/1500").className).toContain("warning");
    fireEvent.change(box, { target: { value: "ก".repeat(1500) } });
    expect(screen.getByText("1500/1500").className).toContain("limit");
    expect(screen.getByText("Character limit reached. Please shorten your question.")).not.toBeNull();
  });

  it("sends on Enter", () => {
    const { onSend, box } = setup();
    fireEvent.change(box, { target: { value: "When is registration?" } });
    fireEvent.keyDown(box, { key: "Enter" });
    expect(onSend).toHaveBeenCalledWith("When is registration?");
  });

  it("keeps Shift+Enter for a new line", () => {
    const { onSend, box } = setup();
    fireEvent.change(box, { target: { value: "line one" } });
    fireEvent.keyDown(box, { key: "Enter", shiftKey: true });
    expect(onSend).not.toHaveBeenCalled();
  });

  it("shows the keyboard hint and a character counter once typing starts", () => {
    const { box } = setup();
    expect(screen.getByText("Enter to send, Shift+Enter for a new line")).not.toBeNull();
    fireEvent.change(box, { target: { value: "abc" } });
    expect(screen.getByText("3/1500")).not.toBeNull();
  });

  it("shows a plain-language validation error", () => {
    const { box } = setup();
    fireEvent.change(box, { target: { value: "   " } });
    fireEvent.keyDown(box, { key: "Enter" });
    expect(screen.getByRole("alert").textContent).toBe("Enter a question before sending.");
  });
});
