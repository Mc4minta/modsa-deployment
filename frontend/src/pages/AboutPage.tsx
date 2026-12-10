import { useLanguage } from "../i18n/LanguageContext";
import StaticPage from "./StaticPage";

const TOPICS = ["aboutTopic1", "aboutTopic2", "aboutTopic3", "aboutTopic4", "aboutTopic5", "aboutTopic6"];
const LIMITS = ["aboutLimit1", "aboutLimit2", "aboutLimit3", "aboutLimit4"];

export default function AboutPage() {
  const { t } = useLanguage();
  return (
    <StaticPage titleKey="aboutTitle">
      <h1>{t("aboutTitle")}</h1>
      <p className="page-lead">{t("aboutLead")}</p>

      <h2>{t("aboutKnowsH")}</h2>
      <p>{t("aboutKnowsP")}</p>
      <ul>
        {TOPICS.map((key) => (
          <li key={key}>{t(key)}</li>
        ))}
      </ul>

      <h2>{t("aboutHowH")}</h2>
      <p>{t("aboutHowP1")}</p>
      <p>{t("aboutHowP2")}</p>

      <h2>{t("aboutLimitsH")}</h2>
      <ul>
        {LIMITS.map((key) => (
          <li key={key}>{t(key)}</li>
        ))}
      </ul>

      <h2>{t("aboutContactH")}</h2>
      {/* TODO(owner): add the official Student Affairs contact (office, email or phone) here. */}
      <p>{t("aboutContactP")}</p>
    </StaticPage>
  );
}
