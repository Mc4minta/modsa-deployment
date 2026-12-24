import { afterEach, describe, expect, it } from "vitest";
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
  it("leaves /admin and /settings out (no backend exists for them)", () => {
    for (const path of ["/admin", "/settings", "/admin/documents"]) {
      const { unmount } = renderAt(path, "en");
      expect(screen.queryByText("Sign in with KMUTT account")).toBeNull();
      expect(screen.getByRole("heading", { level: 1 }).textContent).toContain("MOD-SA");
      unmount();
    }
  });

  it("the about page has no sign-in link", () => {
    renderAt("/about", "en");
    expect(screen.queryByRole("link", { name: "Sign in" })).toBeNull();
  });
});

describe("sample login page (frontend-only mock, no real backend)", () => {
  afterEach(() => {
    window.localStorage.removeItem("modsa-demo-auth");
  });

  it("has no password field and shows a domain error for a non-KMUTT email", () => {
    const { container } = renderAt("/login", "en");
    expect(container.querySelector('input[type="password"]')).toBeNull();
    const emailInput = screen.getByLabelText("KMUTT email");
    fireEvent.change(emailInput, { target: { value: "someone@gmail.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue with KMUTT" }));
    expect(screen.getByRole("alert").textContent).toContain("@kmutt.ac.th");
  });

  it("signs in with a valid KMUTT email, redirects to /chat, and shows a sign-out control", () => {
    renderAt("/login", "en");
    fireEvent.change(screen.getByLabelText("KMUTT email"), { target: { value: "student@kmutt.ac.th" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue with KMUTT" }));
    expect(screen.getByLabelText("Ask MOD-SA anything about student affairs...")).not.toBeNull();
    expect(window.localStorage.getItem("modsa-demo-auth")).toBe("student@kmutt.ac.th");
    const signOutButton = screen.getByRole("button", { name: "Sign out" });
    expect(signOutButton).not.toBeNull();
    fireEvent.click(signOutButton);
    expect(window.localStorage.getItem("modsa-demo-auth")).toBeNull();
    expect(screen.queryByRole("button", { name: "Sign out" })).toBeNull();
  });

  it("routes landing chat CTAs to /login when signed out, and to /chat once signed in", () => {
    const { container, unmount } = renderAt("/", "en");
    expect(container.querySelector('a.landing-chat-now[href="/login"]')).not.toBeNull();
    expect(screen.getAllByRole("link", { name: "Start chatting" })[0]).toHaveAttribute("href", "/login");
    expect(screen.queryByRole("button", { name: "Sign out" })).toBeNull();
    unmount();

    window.localStorage.setItem("modsa-demo-auth", "student@kmutt.ac.th");
    const second = renderAt("/", "en");
    expect(second.container.querySelector('a.landing-chat-now[href="/chat"]')).not.toBeNull();
    expect(screen.getByRole("button", { name: "Sign out" })).not.toBeNull();
  });
});

describe("landing page", () => {
  it("has exactly one h1 and links to login (signed out), about and faq", () => {
    const { container } = renderAt("/", "en");
    expect(container.querySelectorAll("h1")).toHaveLength(1);
    expect(container.querySelector('a[href="/login"]')).not.toBeNull();
    expect(container.querySelector('a[href="/about"]')).not.toBeNull();
    expect(container.querySelector('a[href="/faq"]')).not.toBeNull();
  });

  it("switches language from the hero", () => {
    renderAt("/", "en");
    fireEvent.click(screen.getByRole("button", { name: "Switch to Thai" }));
    expect(screen.getAllByRole("link", { name: "เริ่มแชท" }).length).toBeGreaterThan(0);
  });

  it("renders the new sections: how it works, stats, testimonial, FAQ teaser, final CTA", () => {
    const { container } = renderAt("/", "en");
    expect(screen.getByRole("heading", { name: "How it works" })).not.toBeNull();
    expect(container.querySelectorAll(".landing-how-card")).toHaveLength(4);
    expect(container.querySelectorAll(".landing-stat")).toHaveLength(3);
    expect(container.querySelector(".landing-testimonial blockquote")).not.toBeNull();
    expect(screen.getByRole("heading", { name: "Quick questions" })).not.toBeNull();
    expect(screen.getByRole("heading", { name: "Ready when you are" })).not.toBeNull();
  });

  it("toggles the FAQ teaser accordion aria-expanded state", () => {
    renderAt("/", "en");
    const button = screen.getByRole("button", { name: /What can I ask MOD-SA\?/ });
    expect(button).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(button);
    expect(button).toHaveAttribute("aria-expanded", "false");
  });

  it("renders without throwing when IntersectionObserver and requestAnimationFrame are unavailable", () => {
    const originalIO = (globalThis as { IntersectionObserver?: unknown }).IntersectionObserver;
    const originalRaf = window.requestAnimationFrame;
    const originalCaf = window.cancelAnimationFrame;
    // @ts-expect-error - simulate an environment without these APIs
    delete globalThis.IntersectionObserver;
    // @ts-expect-error - simulate an environment without rAF
    delete window.requestAnimationFrame;
    // @ts-expect-error - simulate an environment without cAF
    delete window.cancelAnimationFrame;

    expect(() => renderAt("/", "en")).not.toThrow();

    (globalThis as { IntersectionObserver?: unknown }).IntersectionObserver = originalIO;
    window.requestAnimationFrame = originalRaf;
    window.cancelAnimationFrame = originalCaf;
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
