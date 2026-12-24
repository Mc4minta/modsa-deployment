import { useLanguage } from "../i18n/LanguageContext";
import Icon from "./Icon";

const starters = [
  {
    icon: <Icon name="student-support" />,
    titleKey: "starterAdmissionsTitle",
    questionKey: "starterAdmissionsQ",
  },
  {
    icon: <Icon name="document" />,
    titleKey: "starterRegistrationTitle",
    questionKey: "starterRegistrationQ",
  },
  {
    icon: <Icon name="wallet" />,
    titleKey: "starterTuitionTitle",
    questionKey: "starterTuitionQ",
  },
  {
    icon: <Icon name="scholarship" />,
    titleKey: "starterScholarshipsTitle",
    questionKey: "starterScholarshipsQ",
  },
  {
    icon: <Icon name="calendar" />,
    titleKey: "starterCalendarTitle",
    questionKey: "starterCalendarQ",
  },
];

interface StarterQuestionsProps {
  onSelect: (question: string) => void;
}

export default function StarterQuestions({ onSelect }: StarterQuestionsProps) {
  const { t } = useLanguage();

  return (
    <div className="starter-questions" id="starter-questions">
      <div className="starter-grid">
        {starters.map((s, i) => (
          <button
            key={i}
            className="starter-card"
            title={t(s.titleKey)}
            onClick={() => onSelect(t(s.questionKey))}
            id={`starter-card-${i}`}
          >
            <span className="starter-icon">{s.icon}</span>
            <span className="starter-question">{t(s.questionKey)}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
