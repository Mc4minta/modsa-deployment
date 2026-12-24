import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useLanguage } from "../i18n/LanguageContext";
import { useDemoAuth } from "../hooks/useDemoAuth";
import LanguageSwitcher from "../components/LanguageSwitcher";
import ThemeToggle from "../components/ThemeToggle";

const KMUTT_EMAIL_RE = /^[^\s@]+@kmutt\.ac\.th$/i;

/**
 * Sample/demo login screen matching the "MODSA Website Design" canvas (Login.dc.html).
 * There is no backend yet (see docs/auth-design.md): a real KMUTT sign-in would redirect
 * to KMUTT's own page and never collect a password here. This mock only checks the email
 * domain client-side, for friendliness, and stores it in localStorage to demo the UI loop.
 */
export default function LoginPage() {
  const { t } = useLanguage();
  const navigate = useNavigate();
  const { signIn } = useDemoAuth();
  const [email, setEmail] = useState("");
  const [showError, setShowError] = useState(false);

  useEffect(() => {
    const previous = document.title;
    document.title = `${t("loginHeading")} | MOD-SA`;
    return () => {
      document.title = previous;
    };
  }, [t]);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = email.trim();
    if (KMUTT_EMAIL_RE.test(trimmed)) {
      setShowError(false);
      signIn(trimmed);
      navigate("/chat");
    } else {
      setShowError(true);
    }
  }

  return (
    <div className="login-page">
      <div className="login-top-controls">
        <LanguageSwitcher />
        <ThemeToggle />
      </div>

      <div className="login-wrap">
        <div className="login-card">
          <div className="login-card-head">
            <img src="/brand/logo/logo-head-board.svg" alt="" width={48} height={48} />
            <h1>{t("loginHeading")}</h1>
            <p>{t("loginSubtitle")}</p>
          </div>

          <form className="login-form" onSubmit={handleSubmit} noValidate>
            <label htmlFor="kmutt-email">{t("loginEmailLabel")}</label>
            <input
              id="kmutt-email"
              name="email"
              type="email"
              inputMode="email"
              autoComplete="username"
              placeholder="yourname@kmutt.ac.th"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            {showError && (
              <div className="login-error" role="alert">
                {t("loginError")}
              </div>
            )}
            <button type="submit" className="login-submit">
              {t("loginContinue")}
            </button>
          </form>

          <p className="login-note">{t("loginNote")}</p>
        </div>
        <Link to="/" className="login-back-link">
          {t("loginBackHome")}
        </Link>
      </div>
    </div>
  );
}
