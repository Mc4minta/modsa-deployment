import { useLanguage } from "../i18n/LanguageContext";

export default function MockBanner() {
  const { t } = useLanguage();
  return (
    <p className="mock-banner" role="note">
      {t("mockBanner")}
    </p>
  );
}
