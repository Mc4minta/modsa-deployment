import type { CSSProperties } from "react";
import { useLanguage } from "../../i18n/LanguageContext";
import { useInView } from "../../hooks/useInView";
import { useCountUp } from "../../hooks/useCountUp";

// Only verifiable, defensible facts about the service itself — no invented usage metrics.
const STATS = [
  { target: 24, suffix: "landingStatsSuffixHours", labelKey: "landingStatsHoursLabel" },
  { target: 2, suffix: "", labelKey: "landingStatsLanguagesLabel" },
  { target: 0, suffix: "", labelKey: "landingStatsAccountsLabel" },
];

function Stat({ target, suffix, labelKey, index, active }: { target: number; suffix: string; labelKey: string; index: number; active: boolean }) {
  const { t } = useLanguage();
  const value = useCountUp(target, active);
  return (
    <div className="landing-stat" style={{ "--i": index } as CSSProperties}>
      <span className="landing-stat-value">
        {value}
        {suffix ? t(suffix) : ""}
      </span>
      <span className="landing-stat-label">{t(labelKey)}</span>
    </div>
  );
}

export default function StatsBand() {
  const { t } = useLanguage();
  const { ref, inView } = useInView<HTMLDivElement>();

  return (
    <section className="landing-stats-section">
      <div
        ref={ref}
        className={`landing-section-inner landing-stats landing-reveal landing-reveal-stagger${inView ? " is-visible" : ""}`}
      >
        <h2 className="landing-section-heading landing-stats-heading">{t("landingStatsHeading")}</h2>
        <div className="landing-stats-grid">
          {STATS.map((stat, index) => (
            <Stat key={stat.labelKey} {...stat} index={index} active={inView} />
          ))}
        </div>
      </div>
    </section>
  );
}
