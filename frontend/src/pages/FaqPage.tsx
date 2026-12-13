import { useLanguage } from "../i18n/LanguageContext";
import StaticPage from "./StaticPage";

const ITEMS = [1, 2, 3, 4, 5, 6, 7, 8];

export default function FaqPage() {
  const { t } = useLanguage();
  return (
    <StaticPage titleKey="faqTitle">
      <h1>{t("faqTitle")}</h1>
      <p className="page-lead">{t("faqLead")}</p>
      <div className="faq-list">
        {ITEMS.map((n) => (
          <details className="faq-item" key={n}>
            <summary>{t(`faqQ${n}`)}</summary>
            <div>
              <p>{t(`faqA${n}`)}</p>
            </div>
          </details>
        ))}
      </div>
    </StaticPage>
  );
}
