import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useSession, type Role } from "../mock/session";

/** Sends visitors who are not signed in (or lack the role) away from a protected screen. */
export default function RequireRole({ role, children }: { role?: Role; children: ReactNode }) {
  const { user } = useSession();
  const location = useLocation();

  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (role && user.role !== role) return <Navigate to="/" replace />;
  return <>{children}</>;
}
