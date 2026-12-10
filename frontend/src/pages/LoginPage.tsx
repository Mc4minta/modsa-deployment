import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useLanguage } from "../i18n/LanguageContext";
import { useSession, type Role } from "../mock/session";
import MockBanner from "../components/MockBanner";
import StaticPage from "./StaticPage";

export default function LoginPage() {
  const { t } = useLanguage();
  const { signIn } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const [role, setRole] = useState<Role>("student");
  const from = (location.state as { from?: string } | null)?.from || "/";

  const handleSignIn = () => {
    signIn(role);
    navigate(from, { replace: true });
  };

  return (
    <StaticPage titleKey="loginTitle">
      <MockBanner />
      <h1>{t("loginTitle")}</h1>
      <p className="page-lead">{t("loginLead")}</p>
      <ul>
        <li>{t("loginPerk1")}</li>
        <li>{t("loginPerk2")}</li>
      </ul>

      <button type="button" className="btn-primary login-button" onClick={handleSignIn}>
        {t("signInKmutt")}
      </button>
      <p className="login-note">{t("loginGuest")}</p>

      <fieldset className="mock-role">
        <legend>{t("mockRoleLegend")}</legend>
        <label>
          <input type="radio" name="role" checked={role === "student"} onChange={() => setRole("student")} />
          {t("mockRoleStudent")}
        </label>
        <label>
          <input type="radio" name="role" checked={role === "admin"} onChange={() => setRole("admin")} />
          {t("mockRoleAdmin")}
        </label>
      </fieldset>
    </StaticPage>
  );
}
