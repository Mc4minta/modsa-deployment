import { useRef } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useLanguage } from "../i18n/LanguageContext";
import { useSession } from "../mock/session";
import { PORTAL_MOCK } from "../mock/flag";

/** Sign-in link or avatar menu. Renders nothing unless the UI mock is enabled. */
export default function AccountMenu() {
  const { t } = useLanguage();
  const { user, signOut } = useSession();
  const navigate = useNavigate();
  const detailsRef = useRef<HTMLDetailsElement>(null);

  if (!PORTAL_MOCK) return null;

  if (!user) {
    return (
      <Link className="btn-secondary account-signin" to="/login">
        {t("signIn")}
      </Link>
    );
  }

  const close = () => {
    if (detailsRef.current) detailsRef.current.open = false;
  };

  return (
    <details className="account-menu" ref={detailsRef}>
      <summary aria-label={`${t("account")}: ${user.name}`} title={user.name}>
        <span className="account-avatar" aria-hidden="true">
          {user.name.charAt(0).toUpperCase()}
        </span>
      </summary>
      <div className="account-panel">
        <p className="account-name">{user.name}</p>
        <p className="account-email">{user.email}</p>
        <nav aria-label={t("account")} onClick={close}>
          <Link to="/settings">{t("settingsTitle")}</Link>
          {user.role === "admin" && <Link to="/admin">{t("adminTitle")}</Link>}
          <button
            type="button"
            onClick={() => {
              signOut();
              navigate("/");
            }}
          >
            {t("signOut")}
          </button>
        </nav>
      </div>
    </details>
  );
}
