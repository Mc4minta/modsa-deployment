import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { useLanguage } from "../i18n/LanguageContext";
import { useInView } from "../hooks/useInView";
import { useDemoAuth } from "../hooks/useDemoAuth";
import { useScrollProgress } from "../hooks/useScrollProgress";
import { usePrefersReducedMotion } from "../hooks/usePrefersReducedMotion";
import LanguageSwitcher from "../components/LanguageSwitcher";
import ThemeToggle from "../components/ThemeToggle";
import Wordmark from "../components/Wordmark";
import Icon from "../components/Icon";
import HowItWorks from "../components/landing/HowItWorks";
import StatsBand from "../components/landing/StatsBand";
import Testimonial from "../components/landing/Testimonial";
import FaqTeaser from "../components/landing/FaqTeaser";
import FinalCta from "../components/landing/FinalCta";
import ScrollProgressBar from "../components/landing/ScrollProgressBar";
import StickyChatCta from "../components/landing/StickyChatCta";

const FEATURES = [
  { icon: "document", titleKey: "landingFeature1Title", bodyKey: "landingFeature1Body" },
  { icon: "scholarship", titleKey: "landingFeature2Title", bodyKey: "landingFeature2Body" },
  { icon: "welfare", titleKey: "landingFeature3Title", bodyKey: "landingFeature3Body" },
];

export default function LandingPage() {
  const { t } = useLanguage();
  const features = useInView<HTMLDivElement>();
  const noAccounts = useInView<HTMLDivElement>();
  const heroRef = useRef<HTMLElement>(null);
  const footerRef = useRef<HTMLElement>(null);
  const landingRef = useRef<HTMLDivElement>(null);
  const { progress, scrollY } = useScrollProgress(landingRef);
  const { email: demoEmail, signOut } = useDemoAuth();
  const reducedMotion = usePrefersReducedMotion();
  const parallaxY = reducedMotion ? 0 : scrollY;
  // Matches the design canvas: every "chat now" CTA routes through sign-in first;
  // once demo-signed-in (see docs/auth-design.md §2.4) they go straight to /chat.
  const chatHref = demoEmail ? "/chat" : "/login";

  useEffect(() => {
    const previous = document.title;
    document.title = `MOD-SA | ${t("appTagline")}`;
    return () => {
      document.title = previous;
    };
  }, [t]);

  return (
    <div className="landing" ref={landingRef}>
      <ScrollProgressBar progress={progress} />
      <section className="landing-hero" ref={heroRef}>
        <div
          className="landing-deco-parallax landing-deco-rings"
          style={{ transform: `translateY(${parallaxY * 0.12}px)` }}
        >
          <img className="landing-deco" src="/brand/graphics/search-rings.svg" alt="" />
        </div>
        <div
          className="landing-deco-parallax landing-deco-dots"
          style={{ transform: `translateY(${parallaxY * -0.1}px)` }}
        >
          <img className="landing-deco" src="/brand/graphics/dot-pattern.svg" alt="" />
        </div>
        <div
          className="landing-deco-parallax landing-deco-antenna"
          style={{ transform: `translateY(${parallaxY * 0.15}px)` }}
        >
          <img className="landing-deco" src="/brand/graphics/antenna.svg" alt="" />
        </div>

        <div className="landing-hero-nav">
          <Link to="/" className="wordmark-link" aria-label={`MOD-SA: ${t("navHome")}`}>
            <Wordmark withIcon />
          </Link>
          <nav className="landing-hero-links" aria-label={t("navMain")}>
            <a href="#features">{t("landingNavFeatures")}</a>
            <Link to="/faq">{t("navFaq")}</Link>
            <a href="#contact">{t("landingNavContact")}</a>
            {demoEmail && (
              <button type="button" className="landing-signout-link" onClick={signOut}>
                {t("loginSignOut")}
              </button>
            )}
          </nav>
          <div className="landing-hero-controls">
            <LanguageSwitcher />
            <ThemeToggle />
          </div>
          <Link to={chatHref} className="landing-chat-now">
            {t("landingChatNow")}
          </Link>
        </div>

        <div className="landing-hero-copy">
          <span className="landing-badge">
            <span className="landing-badge-dot" aria-hidden="true" />
            <strong>{t("landingBadgeNew")}</strong> {t("landingBadgeText")}
          </span>
          <h1 className="landing-hero-title">
            {t("landingHeroPre")} <mark>{t("landingHeroHighlight")}</mark>
            <br />
            {t("landingHeroLine2")}
          </h1>
          <p className="landing-hero-subtext">{t("landingHeroSubtext")}</p>
          <div className="landing-hero-actions">
            <Link to={chatHref} className="landing-btn landing-btn-light">
              {t("landingCtaStart")}
            </Link>
            <Link to="/about" className="landing-btn landing-btn-outline">
              {t("landingCtaLearn")}
            </Link>
          </div>
        </div>
      </section>

      <div className="landing-card" aria-hidden="true">
        <div className="landing-card-header">
          <img src="/brand/ui/assistant-avatar.svg" alt="" width={22} height={22} />
          <span className="landing-card-name">MOD-SA</span>
        </div>
        <div className="landing-card-body">
          <div className="landing-card-chat">
            <div className="landing-card-user">{t("landingCardUser")}</div>
            <div className="landing-card-ai">
              <img src="/brand/ui/assistant-avatar.svg" alt="" width={24} height={24} />
              <span>{t("landingCardAi")}</span>
            </div>
          </div>
          <div className="landing-card-sources">
            <div className="landing-card-sources-label">{t("landingCardSources")}</div>
            <div className="landing-card-source">{t("landingCardSource1")}</div>
            <div className="landing-card-source">{t("landingCardSource2")}</div>
          </div>
        </div>
      </div>

      <section className="landing-features" id="features">
        <div
          ref={features.ref}
          className={`landing-section-inner landing-reveal${features.inView ? " is-visible" : ""}`}
        >
          <h2 className="landing-section-heading">{t("landingFeaturesHeading")}</h2>
          <div className="landing-feature-grid">
            {FEATURES.map((feature) => (
              <article className="landing-feature-card" key={feature.titleKey}>
                <Icon name={feature.icon} size={28} className="landing-feature-icon" />
                <h3>{t(feature.titleKey)}</h3>
                <p>{t(feature.bodyKey)}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="landing-no-accounts-section">
        <div
          ref={noAccounts.ref}
          className={`landing-no-accounts landing-reveal${noAccounts.inView ? " is-visible" : ""}`}
        >
          <img src="/brand/mascot/help.svg" alt="" width={64} height={64} />
          <div className="landing-no-accounts-copy">
            <h2>{t("landingNoAccountsTitle")}</h2>
            <p>{t("landingNoAccountsBody")}</p>
          </div>
          <Link to="/faq" className="landing-btn landing-btn-outline-dark">
            {t("landingNoAccountsCta")}
          </Link>
        </div>
      </section>

      <HowItWorks />
      <StatsBand />
      <Testimonial />
      <FaqTeaser />
      <FinalCta href={chatHref} />

      <footer className="landing-footer" id="contact" ref={footerRef}>
        <Wordmark withIcon />
        <span>{t("poweredBy")}</span>
      </footer>

      <StickyChatCta heroRef={heroRef} footerRef={footerRef} scrollY={scrollY} href={chatHref} />
    </div>
  );
}
