import { afterEach, describe, expect, it, vi } from "vitest";

vi.hoisted(() => {
  vi.stubEnv("VITE_PORTAL_MOCK", "true");
});

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { LanguageProvider } from "../i18n/LanguageContext";
import { ThemeProvider } from "../theme/ThemeContext";
import { SessionProvider } from "../mock/session";
import { resetMockDocuments } from "../mock/portalApi";
import AppRoutes from "../AppRoutes";

function renderAt(path: string) {
  window.localStorage.setItem("modsa-lang", "en");
  return render(
    <ThemeProvider>
      <LanguageProvider>
        <MemoryRouter initialEntries={[path]}>
          <SessionProvider>
            <AppRoutes />
          </SessionProvider>
        </MemoryRouter>
      </LanguageProvider>
    </ThemeProvider>
  );
}

afterEach(() => {
  resetMockDocuments();
});

describe("portal screens with the mock flag", () => {
  it("shows the login page with a demo banner and returns to the chat after sign-in", async () => {
    renderAt("/login");
    expect((await screen.findAllByRole("note"))[0].textContent).toContain("Demo screen");
    fireEvent.click(screen.getByRole("button", { name: "Sign in with KMUTT account" }));
    await waitFor(() => expect(screen.getByLabelText("Ask MOD-SA anything about student affairs...")).not.toBeNull());
  });

  it("sends a signed-out visitor from /admin to /login", async () => {
    renderAt("/admin");
    expect((await screen.findByRole("heading", { level: 1 })).textContent).toBe("Sign in");
  });

  it("keeps students out of /admin", async () => {
    renderAt("/login");
    fireEvent.click(await screen.findByRole("button", { name: "Sign in with KMUTT account" }));
    fireEvent.click(await screen.findByLabelText("Account: Demo Student"));
    expect(screen.queryByRole("link", { name: "Admin" })).toBeNull();
  });

  it("lets an admin reach the overview with stats, unanswered questions and feedback", async () => {
    renderAt("/login");
    fireEvent.click(await screen.findByLabelText("Admin"));
    fireEvent.click(screen.getByRole("button", { name: "Sign in with KMUTT account" }));
    fireEvent.click(await screen.findByLabelText("Account: Demo Admin"));
    fireEvent.click(screen.getByRole("link", { name: "Admin" }));

    expect(await screen.findByText("Questions per day")).not.toBeNull();
    expect(screen.getByText("No verified answer")).not.toBeNull();
    expect(screen.getByText("Unanswered questions")).not.toBeNull();
    expect(screen.getByText("Recent feedback")).not.toBeNull();
    expect(screen.getByRole("img", { name: /Questions per day/ })).not.toBeNull();
  });

  it("uploads a document and rebuilds the index on the documents page", async () => {
    renderAt("/login");
    fireEvent.click(await screen.findByLabelText("Admin"));
    fireEvent.click(screen.getByRole("button", { name: "Sign in with KMUTT account" }));
    fireEvent.click(await screen.findByLabelText("Account: Demo Admin"));
    fireEvent.click(screen.getByRole("link", { name: "Admin" }));
    fireEvent.click(await screen.findByRole("link", { name: "Documents" }));

    expect(await screen.findByText("academic_calendar_2569.json")).not.toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Upload" }));
    expect(screen.getByText("Choose a file first.")).not.toBeNull();

    const input = screen.getByLabelText("Add a document") as HTMLInputElement;
    const file = new File(["x"], "new_notice.pdf", { type: "application/pdf" });
    fireEvent.change(input, { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload" }));
    expect(await screen.findByText("new_notice.pdf")).not.toBeNull();
    expect(screen.getByText("Waiting for reindex")).not.toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Rebuild the index" }));
    expect(await screen.findByText(/Index rebuilt/, undefined, { timeout: 3000 })).not.toBeNull();
    expect(screen.queryByText("Waiting for reindex")).toBeNull();
  });

  it("signs out from settings and goes back to the chat", async () => {
    renderAt("/login");
    fireEvent.click(await screen.findByRole("button", { name: "Sign in with KMUTT account" }));
    fireEvent.click(await screen.findByLabelText("Account: Demo Student"));
    fireEvent.click(screen.getByRole("link", { name: "Settings" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Settings" })).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Delete all my history" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(screen.getByRole("status").textContent).toContain("deleted");
    fireEvent.click(screen.getAllByRole("button", { name: "Sign out" })[0]);
    await waitFor(() => expect(screen.getByRole("link", { name: "Sign in" })).not.toBeNull());
  });
});
