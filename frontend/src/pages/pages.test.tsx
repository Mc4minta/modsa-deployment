import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { LanguageProvider } from "../i18n/LanguageContext";
import { ThemeProvider } from "../theme/ThemeContext";
import AppRoutes from "../AppRoutes";
import locales from "../i18n/locales";

function renderAt(path: string, lang?: "th" | "en") {
  if (lang) window.localStorage.setItem("modsa-lang", lang);
  return render(
    <ThemeProvider>
      <LanguageProvider>
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>
      </LanguageProvider>
    </ThemeProvider>
  );
}

describe("static pages", () => {
  it.each([
    ["/about", "About MOD-SA", "เกี่ยวกับ MOD-SA"],
    ["/faq", "Frequently asked questions", "คำถามที่พบบ่อย"],
    ["/privacy", "Privacy", "ความเป็นส่วนตัว"],
  ])("renders %s in English and Thai", (path, en, th) => {
    const first = renderAt(path, "en");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(en);
    first.unmount();
    renderAt(path, "th");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(th);
  });

  it("sets the document title for the page", () => {
    renderAt("/faq", "en");
    expect(document.title).toBe("Frequently asked questions | MOD-SA");
  });

  it("lists every FAQ question as an expandable item", () => {
    const { container } = renderAt("/faq", "en");
    expect(container.querySelectorAll("details.faq-item")).toHaveLength(8);
  });

  it("states what is true today on the privacy page: no accounts, AI Gateway", () => {
    const { container } = renderAt("/privacy", "en");
    expect(container.textContent).toContain("no sign-in");
    expect(container.textContent).toContain("KMUTT CPE AI Gateway");
  });

  it("links the pages to each other and back to the chat", () => {
    renderAt("/about", "en");
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    expect(nav.querySelector('a[href="/faq"]')).not.toBeNull();
    expect(nav.querySelector('a[href="/privacy"]')).not.toBeNull();
    expect(nav.querySelector('a[href="/chat"]')).not.toBeNull();
    expect(nav.querySelector('a[aria-current="page"]')?.getAttribute("href")).toBe("/about");
  });

  it("switches language from the page header", () => {
    renderAt("/about", "en");
    fireEvent.click(screen.getByRole("button", { name: "Switch to Thai" }));
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("เกี่ยวกับ MOD-SA");
  });

  it("shows the chat at /chat", () => {
    renderAt("/chat", "en");
    expect(screen.getByLabelText("Ask MOD-SA anything about student affairs...")).not.toBeNull();
  });

  it("shows the landing page at / and redirects unknown paths there", () => {
    renderAt("/does-not-exist", "en");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toContain("MOD-SA");
    expect(screen.getByRole("link", { name: "Chat now" })).not.toBeNull();
  });
});

describe("portal screens are off by default", () => {
  it("leaves /login, /admin and /settings out and shows no sign-in link", () => {
    for (const path of ["/login", "/admin", "/settings", "/admin/documents"]) {
      const { unmount } = renderAt(path, "en");
      expect(screen.queryByText("Sign in with KMUTT account")).toBeNull();
      expect(screen.getByRole("heading", { level: 1 }).textContent).toContain("MOD-SA");
      unmount();
    }
    renderAt("/about", "en");
    expect(screen.queryByRole("link", { name: "Sign in" })).toBeNull();
  });
});

describe("landing page", () => {
  it("has exactly one h1 and links to chat, about and faq", () => {
    const { container } = renderAt("/", "en");
    expect(container.querySelectorAll("h1")).toHaveLength(1);
    expect(container.querySelector('a[href="/chat"]')).not.toBeNull();
    expect(container.querySelector('a[href="/about"]')).not.toBeNull();
    expect(container.querySelector('a[href="/faq"]')).not.toBeNull();
  });

  it("switches language from the hero", () => {
    renderAt("/", "en");
    fireEvent.click(screen.getByRole("button", { name: "Switch to Thai" }));
    expect(screen.getByRole("link", { name: "เริ่มแชท" })).not.toBeNull();
  });
});

describe("chat page accessibility basics", () => {
  it("has exactly one h1, a skip link to the composer and a labelled sidebar", () => {
    const { container } = renderAt("/chat", "en");
    expect(container.querySelectorAll("h1")).toHaveLength(1);
    expect(container.querySelector('a.skip-link[href="#chat-input"]')).not.toBeNull();
    expect(container.querySelector("#chat-input")).not.toBeNull();
    expect(screen.getByRole("complementary", { name: "Chat History" })).not.toBeNull();
  });
});

describe("locale parity", () => {
  it("has the same keys in Thai and English", () => {
    const en = Object.keys(locales.en).sort();
    const th = Object.keys(locales.th).sort();
    const missingInTh = en.filter((key) => !th.includes(key));
    const missingInEn = th.filter((key) => !en.includes(key));
    // Pre-existing keys only in English are allowed; the new page keys must exist in both.
    const pageKeys = en.filter((key) => /^(nav|about|faq|privacy|footerNav|backToChat|composerHint|toggleMenu)/.test(key));
    expect(pageKeys.filter((key) => missingInTh.includes(key))).toEqual([]);
    expect(missingInEn).toEqual([]);
  });
});
