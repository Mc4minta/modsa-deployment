import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

export type Role = "student" | "admin";

export interface MockUser {
  name: string;
  email: string;
  role: Role;
}

interface SessionValue {
  user: MockUser | null;
  signIn: (role: Role) => void;
  signOut: () => void;
}

const SessionContext = createContext<SessionValue | undefined>(undefined);

/**
 * Fake session for the UI mock. It lives in memory only: no token, no storage, no network.
 * TODO(owner): replace with the real KMUTT sign-in once an auth design is approved.
 */
export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<MockUser | null>(null);

  const signIn = useCallback((role: Role) => {
    setUser(
      role === "admin"
        ? { name: "Demo Admin", email: "admin@example.invalid", role }
        : { name: "Demo Student", email: "student@example.invalid", role }
    );
  }, []);
  const signOut = useCallback(() => setUser(null), []);
  const value = useMemo(() => ({ user, signIn, signOut }), [user, signIn, signOut]);

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used within SessionProvider");
  return ctx;
}
