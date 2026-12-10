import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useLanguage } from "../i18n/LanguageContext";
import { useSession } from "../mock/session";
import MockBanner from "../components/MockBanner";
import StaticPage from "./StaticPage";

export default function SettingsPage() {
  const { t, lang, switchLanguage } = useLanguage();
  const { user, signOut } = useSession();
  const navigate = useNavigate();
  const [confirming, setConfirming] = useState(false);
  const [deleted, setDeleted] = useState(false);

  return (
    <StaticPage titleKey="settingsTitle">
      <MockBanner />
      <h1>{t("settingsTitle")}</h1>
      {user && (
        <p className="page-lead">
          {user.name} · {user.email}
        </p>
      )}

      <h2>{t("language")}</h2>
      <div className="settings-row">
        <label htmlFor="settings-lang">{t("language")}</label>
        <select id="settings-lang" value={lang} onChange={(event) => switchLanguage(event.target.value as "en" | "th")}>
          <option value="th">ไทย</option>
          <option value="en">English</option>
        </select>
      </div>

      <h2>{t("settingsHistoryH")}</h2>
      <p>{t("settingsHistoryP")}</p>
      {deleted ? (
        <p className="page-note" role="status">
          {t("settingsHistoryDone")}
        </p>
      ) : confirming ? (
        <div className="settings-row" role="alertdialog" aria-label={t("settingsHistoryConfirm")}>
          <span>{t("settingsHistoryConfirm")}</span>
          <button
            type="button"
            className="btn-primary"
            onClick={() => {
              setDeleted(true);
              setConfirming(false);
            }}
          >
            {t("deleteChat")}
          </button>
          <button type="button" className="btn-secondary" onClick={() => setConfirming(false)}>
            {t("cancel")}
          </button>
        </div>
      ) : (
        <button type="button" className="btn-secondary" onClick={() => setConfirming(true)}>
          {t("settingsHistoryButton")}
        </button>
      )}

      <h2>{t("signOut")}</h2>
      <button
        type="button"
        className="btn-secondary"
        onClick={() => {
          signOut();
          navigate("/");
        }}
      >
        {t("signOut")}
      </button>
    </StaticPage>
  );
}
