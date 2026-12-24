import { Link } from "react-router-dom";
import { useLanguage } from "../../i18n/LanguageContext";
import { useInView } from "../../hooks/useInView";

export default function FinalCta({ href }: { href: string }) {
  const { t } = useLanguage();
  const { ref, inView } = useInView<HTMLDivElement>();

  return (
    <section className="landing-final-cta-section">
      <div
        ref={ref}
        className={`landing-final-cta landing-reveal${inView ? " is-visible" : ""}`}
      >
        <h2>{t("landingFinalCtaTitle")}</h2>
        <p>{t("landingFinalCtaBody")}</p>
        <Link to={href} className="landing-btn landing-btn-brand">
          {t("landingFinalCtaButton")}
        </Link>
      </div>
    </section>
  );
}
