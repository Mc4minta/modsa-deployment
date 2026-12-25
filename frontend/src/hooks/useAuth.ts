import { clearAllChats } from "../utils/storage";
import { useCallback, useEffect, useRef, useState } from "react";

export type AuthState =
  | { status: "loading" | "offline" | "wrongHost" | "unavailable" | "public" | "guest" | "expired" }
  | { status: "signedIn"; scope: string };

export function useAuth() {
  const [auth, setAuth] = useState<AuthState>({ status: "loading" });
  const [logoutError, setLogoutError] = useState(false);
  const scope = auth.status === "signedIn" ? auth.scope : undefined;
  const previousScope = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (auth.status === "offline") return;
    if (previousScope.current && previousScope.current !== scope) clearAllChats(previousScope.current);
    previousScope.current = scope;
  }, [scope, auth.status]);
  const generation = useRef(0);
  const timer = useRef<number | undefined>(undefined);
  const invalidate = useCallback(() => {
    generation.current++;
    window.clearTimeout(timer.current);
  }, []);

  const refresh = useCallback(async () => {
    const request = ++generation.current;
    try {
      const response = await fetch("/api/auth/me", {
        cache: "no-store", signal: AbortSignal.timeout(10000),
      });
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (request !== generation.current) return;
      window.clearTimeout(timer.current);
      if (data.required === false) {
        setAuth({ status: "public" });
      } else if (data.required !== true || !data.configured) {
        setAuth({ status: "unavailable" });
      } else if (data.originMatches === false) {
        setAuth({ status: "wrongHost" });
      } else if (data.authenticated === true && typeof data.historyScope === "string" &&
                 data.historyScope && Number.isFinite(data.expiresIn) && data.expiresIn > 0) {
        setAuth({ status: "signedIn", scope: data.historyScope });
        timer.current = window.setTimeout(() => setAuth({ status: "expired" }), data.expiresIn * 1000);
      } else {
        setAuth((prev) => ({
          status: prev.status === "signedIn" || prev.status === "expired" ? "expired" : "guest",
        }));
      }
    } catch {
      if (request === generation.current) setAuth({ status: "offline" });
    }
  }, []);

  useEffect(() => {
    try { localStorage.removeItem("modsa-demo-auth"); } catch { /* Browser storage blocked. */ }
    void refresh();
    const expired = () => {
      invalidate();
      setAuth({ status: "expired" });
    };
    const restored = (event: PageTransitionEvent) => { if (event.persisted) void refresh(); };
    const channel = typeof BroadcastChannel === "function" ? new BroadcastChannel("modsa-auth") : null;
    channel?.addEventListener("message", refresh);
    window.addEventListener("pageshow", restored);
    window.addEventListener("focus", refresh);
    window.addEventListener("modsa:unauthorized", expired);
    return () => {
      invalidate();
      channel?.close();
      window.removeEventListener("pageshow", restored);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("modsa:unauthorized", expired);
    };
  }, [refresh, invalidate]);

  const signOut = async () => {
    setLogoutError(false);
    try {
      const response = await fetch("/api/auth/logout", { method: "POST", signal: AbortSignal.timeout(10000) });
      if (response.status !== 204) throw new Error();
      invalidate();
      setAuth({ status: "guest" });
      if (typeof BroadcastChannel === "function") {
        const channel = new BroadcastChannel("modsa-auth");
        channel.postMessage("logout");
        channel.close();
      }
    } catch {
      setLogoutError(true);
    }
  };

  return { auth, signOut, logoutError, refresh };
}
