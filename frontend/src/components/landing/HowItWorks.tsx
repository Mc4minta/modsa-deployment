import type { CSSProperties } from "react";
import { useLanguage } from "../../i18n/LanguageContext";
import { useInView } from "../../hooks/useInView";
import Icon from "../Icon";

const STEPS = [
  { icon: "search", titleKey: "landingHowStep1Title", bodyKey: "landingHowStep1Body" },
  { icon: "document", titleKey: "landingHowStep2Title", bodyKey: "landingHowStep2Body" },
  { icon: "check", titleKey: "landingHowStep3Title", bodyKey: "landingHowStep3Body" },
  { icon: "chat", titleKey: "landingHowStep4Title", bodyKey: "landingHowStep4Body" },
];

export default function HowItWorks() {
  const { t } = useLanguage();
  const { ref, inView } = useInView<HTMLDivElement>();

  return (
    <section className="landing-how">
      <div
        ref={ref}
        className={`landing-section-inner landing-reveal${inView ? " is-visible" : ""}`}
      >
        <h2 className="landing-section-heading">{t("landingHowHeading")}</h2>
        <ol className="landing-how-grid landing-reveal-stagger">
          {STEPS.map((step, index) => (
            <li className="landing-how-card" style={{ "--i": index } as CSSProperties} key={step.titleKey}>
              <span className="landing-how-number" aria-hidden="true">
                {index + 1}
              </span>
              <Icon name={step.icon} size={24} className="landing-how-icon" />
              <h3>{t(step.titleKey)}</h3>
              <p>{t(step.bodyKey)}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
