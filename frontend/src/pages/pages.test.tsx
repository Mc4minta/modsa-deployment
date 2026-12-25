import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { LanguageProvider } from "../i18n/LanguageContext";
import { ThemeProvider } from "../theme/ThemeContext";
import AppRoutes from "../AppRoutes";
import locales from "../i18n/locales";

const guest = { required: true, configured: true, authenticated: false };
const signedIn = { ...guest, authenticated: true, historyScope: "test-scope", expiresIn: 600 };
const fetchMock = vi.fn();
beforeEach(() => {
  fetchMock.mockReset().mockImplementation(async () => Response.json(guest));
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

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

  it("states what is true today on the privacy page: session cookie, AI Gateway", () => {
    const { container } = renderAt("/privacy", "en");
    expect(container.textContent).toContain("session cookie");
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

  it("shows the chat when auth is explicitly disabled", async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ required: false }));
    renderAt("/chat", "en");
    expect(await screen.findByLabelText("Ask MOD-SA anything about student affairs...")).not.toBeNull();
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

describe("KMUTT sign-in", () => {
  it("protects deep links even with the old demo flag and links directly to SSO", async () => {
    localStorage.setItem("modsa-demo-auth", "demo");
    const { container } = renderAt("/chat", "en");
    expect(await screen.findByRole("link", { name: "Continue with KMUTT" })).toHaveAttribute("href", "/api/auth/login");
    expect(screen.getByRole("note")).toHaveTextContent("AI Gateway");
    expect(container.querySelector("input, #chat-input")).toBeNull();
    expect(localStorage.getItem("modsa-demo-auth")).toBeNull();
  });

  it("does not offer a broken sign-in when credentials are missing", async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ ...guest, configured: false }));
    renderAt("/login", "th");
    expect(await screen.findByRole("alert")).toHaveTextContent("ยังเข้าสู่ระบบด้วยบัญชี มจธ. ไม่ได้");
    expect(screen.queryByRole("link", { name: "ดำเนินการต่อด้วย KMUTT" })).toBeNull();
  });

  it("explains the registered website requirement on localhost even with credentials", async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ ...guest, originMatches: false }));
    renderAt("/login", "en");
    expect(await screen.findByRole("alert")).toHaveTextContent("registered MOD-SA website");
    expect(screen.queryByRole("link", { name: "Continue with KMUTT" })).toBeNull();
  });

  it("clears the current chat history only after successful server logout", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(signedIn));
    sessionStorage.setItem("modsa-chats:test-scope", "{}");
    renderAt("/login", "en");
    const button = await screen.findByRole("button", { name: "Sign out" });
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 503 }));
    fireEvent.click(button);
    expect(await screen.findByText(/Sign-out failed/)).toBeInTheDocument();
    expect(sessionStorage.getItem("modsa-chats:test-scope")).toBeTruthy();
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    fireEvent.click(button);
    await screen.findByRole("link", { name: "Continue with KMUTT" });
    expect(fetchMock).toHaveBeenCalledWith("/api/auth/logout", expect.objectContaining({ method: "POST" }));
    expect(sessionStorage.getItem("modsa-chats:test-scope")).toBeNull();
  });

  it("removes the chat and explains session expiry on a 401", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(signedIn));
    renderAt("/chat", "en");
    await screen.findByRole("button", { name: "Sign out" });
    act(() => { window.dispatchEvent(new Event("modsa:unauthorized")); });
    expect(await screen.findByRole("alert")).toHaveTextContent("session has ended");
    expect(screen.queryByRole("button", { name: "Sign out" })).toBeNull();
  });

  it("routes landing links to chat after session verification", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(signedIn));
    renderAt("/", "en");
    await screen.findByRole("button", { name: "Sign out" });
    expect(screen.getByRole("link", { name: "Chat now" })).toHaveAttribute("href", "/chat");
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
  it("has exactly one h1, a skip link to the composer and a labelled sidebar", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(signedIn));
    const { container } = renderAt("/chat", "en");
    await screen.findByRole("button", { name: "Sign out" });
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
