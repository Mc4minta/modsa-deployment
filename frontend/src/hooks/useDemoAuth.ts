import { useCallback, useEffect, useState } from "react";

const DEMO_AUTH_KEY = "modsa-demo-auth";

function read(): string | null {
  try {
    return localStorage.getItem(DEMO_AUTH_KEY);
  } catch {
    return null;
  }
}

/**
 * Frontend-only mock of "is someone signed in" — no backend exists yet (see
 * docs/auth-design.md). Stores the entered KMUTT email in localStorage so the
 * sample login page and the chat top bar can demo a full sign-in/sign-out loop.
 * This is not real authentication: anyone can set this value from devtools.
 */
export function useDemoAuth() {
  const [email, setEmail] = useState<string | null>(read);

  useEffect(() => {
    function onStorage(event: StorageEvent) {
      if (event.key === DEMO_AUTH_KEY) setEmail(event.newValue);
    }
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const signIn = useCallback((value: string) => {
    try {
      localStorage.setItem(DEMO_AUTH_KEY, value);
    } catch {
      /* ignore */
    }
    setEmail(value);
  }, []);

  const signOut = useCallback(() => {
    try {
      localStorage.removeItem(DEMO_AUTH_KEY);
    } catch {
      /* ignore */
    }
    setEmail(null);
  }, []);

  return { email, signIn, signOut };
}
