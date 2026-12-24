import { useEffect, useState, type RefObject } from "react";
import { Link } from "react-router-dom";
import { useLanguage } from "../../i18n/LanguageContext";

interface StickyChatCtaProps {
  heroRef: RefObject<HTMLElement | null>;
  footerRef: RefObject<HTMLElement | null>;
  scrollY: number;
  href: string;
}

/** Floating "start chatting" pill: hidden over the hero and over the footer, visible between. */
export default function StickyChatCta({ heroRef, footerRef, scrollY, href }: StickyChatCtaProps) {
  const { t } = useLanguage();
  const [pastHero, setPastHero] = useState(false);
  const [footerVisible, setFooterVisible] = useState(false);

  useEffect(() => {
    setPastHero((heroRef.current?.offsetHeight ?? 560) < scrollY);
  }, [scrollY, heroRef]);

  useEffect(() => {
    const el = footerRef.current;
    if (!el || typeof IntersectionObserver === "undefined") return undefined;
    const observer = new IntersectionObserver(([entry]) => setFooterVisible(entry.isIntersecting), {
      threshold: 0.01,
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [footerRef]);

  const visible = pastHero && !footerVisible;

  return (
    <Link
      to={href}
      className={`landing-sticky-cta${visible ? " is-visible" : ""}`}
      aria-hidden={!visible}
      tabIndex={visible ? 0 : -1}
    >
      {t("landingStickyCta")}
    </Link>
  );
}
