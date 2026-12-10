import { useEffect, useState } from "react";
import { useLanguage } from "../i18n/LanguageContext";
import { mockPortalApi, type FeedbackItem, type PortalStats, type UnansweredItem } from "../mock/portalApi";
import AdminShell from "./AdminShell";

function percent(part: number, total: number): string {
  return total === 0 ? "0%" : `${Math.round((part / total) * 100)}%`;
}

export default function AdminPage() {
  const { t } = useLanguage();
  const [stats, setStats] = useState<PortalStats | null>(null);
  const [unanswered, setUnanswered] = useState<UnansweredItem[] | null>(null);
  const [feedback, setFeedback] = useState<FeedbackItem[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([mockPortalApi.getStats(), mockPortalApi.getUnanswered(), mockPortalApi.getFeedback()])
      .then(([nextStats, nextUnanswered, nextFeedback]) => {
        if (!active) return;
        setStats(nextStats);
        setUnanswered(nextUnanswered);
        setFeedback(nextFeedback);
      })
      .catch(() => active && setFailed(true));
    return () => {
      active = false;
    };
  }, []);

  if (failed) {
    return (
      <AdminShell titleKey="adminTitle">
        <p className="page-note" role="alert">
          {t("adminLoadFailed")}
        </p>
      </AdminShell>
    );
  }

  if (!stats || !unanswered || !feedback) {
    return (
      <AdminShell titleKey="adminTitle">
        <p role="status">{t("loading")}</p>
      </AdminShell>
    );
  }

  const peak = Math.max(...stats.days.map((day) => day.questions));
  const rated = stats.helpfulCount + stats.notHelpfulCount;

  return (
    <AdminShell titleKey="adminTitle">
      <div className="stat-grid">
        <div className="stat-card">
          <span className="stat-label">{t("statQuestions")}</span>
          <span className="stat-value">{stats.totalQuestions}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">{t("statNoAnswer")}</span>
          <span className="stat-value">{percent(stats.noAnswerCount, stats.totalQuestions)}</span>
          <span className="stat-sub">
            {stats.noAnswerCount} / {stats.totalQuestions}
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">{t("statHelpful")}</span>
          <span className="stat-value">{percent(stats.helpfulCount, rated)}</span>
          <span className="stat-sub">
            {stats.helpfulCount} / {rated}
          </span>
        </div>
      </div>

      <h2>{t("adminPerDay")}</h2>
      <div
        className="bar-chart"
        role="img"
        aria-label={`${t("adminPerDay")}: ${stats.days.map((day) => day.questions).join(", ")}`}
      >
        {stats.days.map((day) => (
          <div className="bar-col" key={day.day}>
            <span className="bar-value">{day.questions}</span>
            <span className="bar" style={{ height: `${Math.max(4, (day.questions / peak) * 100)}%` }} />
            <span className="bar-label">{day.day}</span>
          </div>
        ))}
      </div>

      <h2>{t("adminUnanswered")}</h2>
      <p className="muted-text">{t("adminUnansweredHint")}</p>
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th scope="col">{t("colQuestion")}</th>
              <th scope="col">{t("colDate")}</th>
              <th scope="col">{t("colTimes")}</th>
            </tr>
          </thead>
          <tbody>
            {unanswered.map((item) => (
              <tr key={item.id}>
                <td>{item.question}</td>
                <td>{item.date}</td>
                <td>{item.times}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>{t("adminFeedback")}</h2>
      <ul className="feedback-list">
        {feedback.map((item) => (
          <li key={item.id}>
            <span className={item.helpful ? "rating rating-up" : "rating rating-down"}>
              {item.helpful ? t("ratingHelpful") : t("ratingNotHelpful")}
            </span>
            <span>{item.question}</span>
            <span className="muted-text">{item.date}</span>
          </li>
        ))}
      </ul>
    </AdminShell>
  );
}
