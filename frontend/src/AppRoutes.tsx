import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import App from "./App";
import AboutPage from "./pages/AboutPage";
import FaqPage from "./pages/FaqPage";
import PrivacyPage from "./pages/PrivacyPage";
import RequireRole from "./components/RequireRole";

// UI-only screens with fake data. The flag must stay a literal import.meta.env comparison
// here: Vite replaces it at build time, so with the flag off these branches are dead code
// and the pages and src/mock/portalApi are not emitted at all.
const LoginPage = import.meta.env.VITE_PORTAL_MOCK === "true" ? lazy(() => import("./pages/LoginPage")) : null;
const SettingsPage = import.meta.env.VITE_PORTAL_MOCK === "true" ? lazy(() => import("./pages/SettingsPage")) : null;
const AdminPage = import.meta.env.VITE_PORTAL_MOCK === "true" ? lazy(() => import("./pages/AdminPage")) : null;
const AdminDocumentsPage = import.meta.env.VITE_PORTAL_MOCK === "true" ? lazy(() => import("./pages/AdminDocumentsPage")) : null;

export default function AppRoutes() {
  return (
    <Suspense fallback={null}>
      <Routes>
        <Route path="/" element={<App />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/faq" element={<FaqPage />} />
        <Route path="/privacy" element={<PrivacyPage />} />
        {LoginPage && <Route path="/login" element={<LoginPage />} />}
        {SettingsPage && (
          <Route
            path="/settings"
            element={
              <RequireRole>
                <SettingsPage />
              </RequireRole>
            }
          />
        )}
        {AdminPage && (
          <Route
            path="/admin"
            element={
              <RequireRole role="admin">
                <AdminPage />
              </RequireRole>
            }
          />
        )}
        {AdminDocumentsPage && (
          <Route
            path="/admin/documents"
            element={
              <RequireRole role="admin">
                <AdminDocumentsPage />
              </RequireRole>
            }
          />
        )}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
