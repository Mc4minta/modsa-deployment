import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LanguageProvider } from "../i18n/LanguageContext";
import LanguageSwitcher from "./LanguageSwitcher";

describe("LanguageSwitcher", () => {
  it("shows TH before EN and persists the choice", () => {
    render(
      <LanguageProvider>
        <LanguageSwitcher />
      </LanguageProvider>
    );
    const labels = screen.getAllByRole("button").map((button) => button.textContent);
    expect(labels).toEqual(["TH", "EN"]);
    fireEvent.click(screen.getByRole("button", { name: "Switch to Thai" }));
    expect(window.localStorage.getItem("modsa-lang")).toBe("th");
    expect(screen.getByRole("button", { name: "Switch to Thai" }).getAttribute("aria-pressed")).toBe("true");
  });
});
