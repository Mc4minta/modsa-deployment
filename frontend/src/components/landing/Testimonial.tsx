import { useLanguage } from "../../i18n/LanguageContext";
import { useInView } from "../../hooks/useInView";

// PLACEHOLDER QUOTE. Not a real student and not collected from anyone — kept visually
// obvious (the "sample quote" label below) until the owner supplies a real testimonial.
export default function Testimonial() {
  const { t } = useLanguage();
  const { ref, inView } = useInView<HTMLDivElement>();

  return (
    <section className="landing-testimonial-section">
      <div
        ref={ref}
        className={`landing-section-inner landing-reveal${inView ? " is-visible" : ""}`}
      >
        <figure className="landing-testimonial">
          <span className="landing-testimonial-tag">{t("landingTestimonialTag")}</span>
          <blockquote>&ldquo;{t("landingTestimonialQuote")}&rdquo;</blockquote>
          <figcaption>{t("landingTestimonialAttribution")}</figcaption>
        </figure>
      </div>
    </section>
  );
}
