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
