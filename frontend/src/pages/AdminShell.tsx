import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { useLanguage } from "../i18n/LanguageContext";
import MockBanner from "../components/MockBanner";
import StaticPage from "./StaticPage";

interface AdminShellProps {
  titleKey: string;
  children: ReactNode;
}

export default function AdminShell({ titleKey, children }: AdminShellProps) {
  const { t } = useLanguage();
  return (
    <StaticPage titleKey={titleKey} wide>
      <MockBanner />
      <h1>{t("adminTitle")}</h1>
      <nav className="admin-tabs" aria-label={t("adminTitle")}>
        <NavLink to="/admin" end>
          {t("adminOverview")}
        </NavLink>
        <NavLink to="/admin/documents">{t("adminDocuments")}</NavLink>
      </nav>
      {children}
    </StaticPage>
  );
}
