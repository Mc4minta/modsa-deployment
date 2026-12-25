import { Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import App from "./App";
import LandingPage from "./pages/LandingPage";
import AboutPage from "./pages/AboutPage";
import FaqPage from "./pages/FaqPage";
import PrivacyPage from "./pages/PrivacyPage";
import { useAuth } from "./hooks/useAuth";
import { useLanguage } from "./i18n/LanguageContext";
import LoginPage from "./pages/LoginPage";

export default function AppRoutes() {
  const { auth, signOut, logoutError, refresh } = useAuth();
  const { t } = useLanguage();
  const onSignOut = auth.status === "signedIn" ? signOut : undefined;
  const canChat = auth.status === "signedIn" || auth.status === "public";
  const login = <LoginPage status={auth.status} retry={refresh} />;
  return (
    <Suspense fallback={null}>
      {logoutError && onSignOut && <div className="auth-alert" role="alert">{t("logoutError")}</div>}
      <Routes>
        <Route path="/" element={<LandingPage signOut={onSignOut} canChat={canChat} />} />
        <Route path="/chat" element={
          canChat
            ? <App key={auth.status === "signedIn" ? auth.scope : "public"}
                historyScope={auth.status === "signedIn" ? auth.scope : undefined} signOut={onSignOut} />
            : auth.status === "loading" ? login : <Navigate to="/login" replace />
        } />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/faq" element={<FaqPage />} />
        <Route path="/privacy" element={<PrivacyPage />} />
        <Route path="/login" element={canChat ? <Navigate to="/chat" replace /> : login} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
