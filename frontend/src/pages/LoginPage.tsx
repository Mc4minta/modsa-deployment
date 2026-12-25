import { useEffect } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useLanguage } from "../i18n/LanguageContext";
import type { AuthState } from "../hooks/useAuth";
import LanguageSwitcher from "../components/LanguageSwitcher";
import Icon from "../components/Icon";
import Wordmark from "../components/Wordmark";
import "./LoginPage.css";
import ThemeToggle from "../components/ThemeToggle";

export default function LoginPage({ status, retry }: { status: AuthState["status"]; retry: () => void }) {
  const { t } = useLanguage();
  const [query] = useSearchParams();
  const unavailable = status === "unavailable" || status === "offline" || status === "wrongHost";
  const error = status === "expired" ? "loginExpired"
    : status === "wrongHost" ? "loginWrongHost"
    : status === "offline" ? "loginOffline"
    : status === "unavailable" ? "loginUnavailable"
    : query.has("error") ? "loginError" : null;

  useEffect(() => {
    const previous = document.title;
    document.title = `${t("loginHeading")} | MOD-SA`;
    return () => {
      document.title = previous;
    };
  }, [t]);

  return (
    <div className="login-page">
      <header className="login-header">
        <Link className="wordmark-link" to="/" aria-label={t("loginBackHome")}>
          <Wordmark withIcon />
        </Link>
        <div className="login-controls">
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
      </header>

      <main className="login-layout">
        <div className="login-welcome">
          <div className="login-art" aria-hidden="true">
            <div className="login-orbit" />
            <img src="/brand/mascot/welcome.svg" alt="" width={281} height={218} />
            <span className="login-satellite login-chat"><Icon name="chat" size={34} /></span>
            <span className="login-satellite login-hat"><Icon name="scholarship" size={32} /></span>
            <svg className="login-stars" viewBox="0 0 400 300" fill="currentColor">
              <path d="M102 41q2 12 12 14-10 2-12 14-2-12-12-14 10-2 12-14M352 140q2 15 14 17-12 2-14 17-2-15-14-17 12-2 14-17"/>
              <circle cx="50" cy="128" r="4" /><circle cx="282" cy="26" r="3" />
              <circle cx="314" cy="253" r="4" />
            </svg>
          </div>
          <p className="login-greeting">{t("loginGreeting")} <strong>MOD-SA</strong></p>
          <p className="login-tagline">{t("appTagline")}</p>
        </div>

        <section className="login-card" aria-labelledby="login-title">
          <h1 id="login-title">{t("loginHeading")}</h1>
          <p className="login-subtitle">{t("loginSubtitle")}</p>
          {error && status !== "loading" && (
            <p className="login-error" role="alert">
              <Icon name="warning" size={19} />{t(error)}
            </p>
          )}
          {status === "loading" ? (
            <p className="login-submit" role="status">{t("loginChecking")}</p>
          ) : unavailable ? (
            <button type="button" className="login-submit" onClick={retry}>
              <Icon name="refresh" />{t("loginRetry")}
            </button>
          ) : (
            <a className="login-submit" href="/api/auth/login">
              {t("loginContinue")}<Icon name="arrow-up-right" size={22} />
            </a>
          )}
          <p className="login-safe">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
              <rect x="5" y="10" width="14" height="11" rx="2" />
              <path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3" />
            </svg>
            {t("loginNote")}
          </p>
          <div className="login-notice" role="note">
            <h2>{t("loginNotice")}</h2>
            <p>{t("loginNoticeBody")}</p>
            <Link to="/privacy">{t("navPrivacy")}<Icon name="arrow-up-right" size={16} /></Link>
          </div>
        </section>
      </main>
      <footer className="login-footer">
        <Link to="/">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M20 12H4m7-7-7 7 7 7" />
          </svg>
          {t("loginBackHome")}
        </Link>
      </footer>
    </div>
  );
}
