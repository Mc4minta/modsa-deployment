import { useLanguage } from "../i18n/LanguageContext";
import StaticPage from "./StaticPage";

export default function PrivacyPage() {
  const { t } = useLanguage();
  return (
    <StaticPage titleKey="privacyTitle">
      <h1>{t("privacyTitle")}</h1>
      <p className="page-lead">{t("privacyLead")}</p>
      <p className="page-note" role="note">
        {t("privacyStatus")}
      </p>

      <h2>{t("privacyAccountsH")}</h2>
      <p>{t("privacyAccountsP")}</p>

      <h2>{t("privacyQuestionsH")}</h2>
      <p>{t("privacyQuestionsP1")}</p>
      <p>{t("privacyQuestionsP2")}</p>

      <h2>{t("privacyDeviceH")}</h2>
      <p>{t("privacyDeviceP")}</p>

      <h2>{t("privacyThirdH")}</h2>
      <p>{t("privacyThirdP")}</p>

      <h2>{t("privacyOpenH")}</h2>
      {/* TODO(owner): decide and state (1) how long the server keeps question data and logs,
          (2) who can access it, (3) the contact for data requests, (4) the legal wording
          (e.g. PDPA notice) and who at Student Affairs approves it. */}
      <p>{t("privacyOpenP")}</p>
    </StaticPage>
  );
}
