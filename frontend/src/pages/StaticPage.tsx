import { useEffect, type ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import { useLanguage } from "../i18n/LanguageContext";
import LanguageSwitcher from "../components/LanguageSwitcher";
import ThemeToggle from "../components/ThemeToggle";
import AccountMenu from "../components/AccountMenu";
import Wordmark from "../components/Wordmark";

interface StaticPageProps {
  titleKey: string;
  children: ReactNode;
  /** Wider content column for data screens such as admin. */
  wide?: boolean;
}

const NAV = [
  { to: "/about", key: "navAbout" },
  { to: "/faq", key: "navFaq" },
  { to: "/privacy", key: "navPrivacy" },
];

export default function StaticPage({ titleKey, children, wide = false }: StaticPageProps) {
  const { t } = useLanguage();
  const title = t(titleKey);

  useEffect(() => {
    const previous = document.title;
    document.title = `${title} | MOD-SA`;
    return () => {
      document.title = previous;
    };
  }, [title]);

  return (
    <div className="page">
      <header className="page-header">
        <Link to="/" className="wordmark-link" aria-label={`MOD-SA: ${t("navChat")}`}>
          <Wordmark />
        </Link>
        <nav className="page-nav" aria-label={t("navMain")}>
          <Link to="/">{t("navChat")}</Link>
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to}>
              {t(item.key)}
            </NavLink>
          ))}
        </nav>
        <div className="page-header-actions">
          <LanguageSwitcher />
          <ThemeToggle />
          <AccountMenu />
        </div>
      </header>
      <main className={wide ? "page-main page-main-wide" : "page-main"} id="main-content">
        {children}
        <p className="page-cta">
          <Link to="/">{t("backToChat")}</Link>
        </p>
      </main>
      <footer className="page-footer">
        <nav aria-label={t("footerNav")}>
          {NAV.map((item) => (
            <Link key={item.to} to={item.to}>
              {t(item.key)}
            </Link>
          ))}
        </nav>
        <span>{t("poweredBy")}</span>
      </footer>
    </div>
  );
}
