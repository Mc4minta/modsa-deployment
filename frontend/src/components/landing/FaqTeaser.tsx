import { useState } from "react";
import { Link } from "react-router-dom";
import { useLanguage } from "../../i18n/LanguageContext";
import { useInView } from "../../hooks/useInView";

// Reuses existing FAQ copy (frontend/src/i18n/locales.ts) rather than duplicating strings.
const TEASER_IDS = [1, 2, 5];

export default function FaqTeaser() {
  const { t } = useLanguage();
  const { ref, inView } = useInView<HTMLDivElement>();
  const [openId, setOpenId] = useState<number | null>(null);

  return (
    <section className="landing-faq-teaser-section">
      <div
        ref={ref}
        className={`landing-section-inner landing-reveal${inView ? " is-visible" : ""}`}
      >
        <h2 className="landing-section-heading">{t("landingFaqTeaserHeading")}</h2>
        <div className="landing-faq-teaser-list">
          {TEASER_IDS.map((id) => {
            const isOpen = openId === id;
            const panelId = `landing-faq-teaser-panel-${id}`;
            const buttonId = `landing-faq-teaser-button-${id}`;
            return (
              <div className="landing-faq-teaser-item" key={id}>
                <h3>
                  <button
                    type="button"
                    id={buttonId}
                    className="landing-faq-teaser-question"
                    aria-expanded={isOpen}
                    aria-controls={panelId}
                    onClick={() => setOpenId(isOpen ? null : id)}
                  >
                    <span>{t(`faqQ${id}`)}</span>
                    <span className="landing-faq-teaser-chevron" aria-hidden="true">
                      {isOpen ? "–" : "+"}
                    </span>
                  </button>
                </h3>
                <div
                  id={panelId}
                  role="region"
                  aria-labelledby={buttonId}
                  className="landing-faq-teaser-answer"
                  hidden={!isOpen}
                >
                  <p>{t(`faqA${id}`)}</p>
                </div>
              </div>
            );
          })}
        </div>
        <Link to="/faq" className="landing-faq-teaser-link">
          {t("landingFaqTeaserCta")}
        </Link>
      </div>
    </section>
  );
}
