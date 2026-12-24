import { useRef, useEffect, useState } from "react";
import { useLanguage } from "../i18n/LanguageContext";
import MessageBubble from "./MessageBubble";
import StarterQuestions from "./StarterQuestions";
import type { Message } from "../types";

interface ChatPanelProps {
  messages: Message[];
  isLoading: boolean;
  onStarterSelect: (question: string) => void;
  onRetry: (question: string) => void;
  onViewSources: (message: Message) => void;
}

export default function ChatPanel({ messages, isLoading, onStarterSelect, onRetry, onViewSources }: ChatPanelProps) {
  const { t } = useLanguage();
  const chatPanelRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const isNearBottomRef = useRef(true);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(() => (
    typeof window !== "undefined" && typeof window.matchMedia === "function"
      ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
      : false
  ));

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return undefined;
    const mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    const handleChange = (event: MediaQueryListEvent) => setPrefersReducedMotion(event.matches);
    mediaQuery.addEventListener?.("change", handleChange);
    return () => mediaQuery.removeEventListener?.("change", handleChange);
  }, []);

  const handleScroll = () => {
    const element = chatPanelRef.current;
    if (!element) return;
    isNearBottomRef.current = element.scrollHeight - element.scrollTop - element.clientHeight < 48;
  };

  useEffect(() => {
    if (isNearBottomRef.current) {
      bottomRef.current?.scrollIntoView({
        behavior: prefersReducedMotion ? "auto" : "smooth",
        block: "end",
      });
    }
  }, [messages, isLoading, prefersReducedMotion]);

  const isEmpty = messages.length === 0;

  return (
    <div
      ref={chatPanelRef}
      className="chat-panel"
      id="chat-panel"
      onScroll={handleScroll}
      aria-label={t("appName")}
    >
      {isEmpty ? (
        <div className="welcome-state">
          <img
            className="welcome-mascot"
            src="/brand/mascot/welcome.svg"
            alt=""
            width={150}
            height={116}
          />
          <h2 className="welcome-title">{t("welcomeTitle")}</h2>
          <p className="welcome-subtitle">{t("welcomeSubtitle")}</p>
          <p className="welcome-hint">{t("welcomeHint")}</p>
          <StarterQuestions onSelect={onStarterSelect} />
        </div>
      ) : (
        <div
          className="messages-container"
          role="log"
          aria-live="polite"
          aria-relevant="additions text"
          aria-busy={isLoading}
        >
          {messages
            .filter((msg) => msg.status !== "pending")
            .map((msg) => (
              <MessageBubble key={msg.id} message={msg} onRetry={onRetry} onViewSources={onViewSources} />
            ))}
          {isLoading && (
            <div className="message-row message-ai" role="status" aria-live="polite">
              <img className="message-avatar" src="/brand/ui/assistant-avatar.svg" alt="" width={32} height={32} />
              <div className="message-content-wrapper">
                <div className="message-bubble bubble-ai">
                  <div className="typing-indicator" id="typing-indicator">
                    <span className="typing-dot" />
                    <span className="typing-dot" />
                    <span className="typing-dot" />
                    <span className="typing-label">{t("thinking")}</span>
                  </div>
                </div>
              </div>
            </div>
          )}
          <div ref={bottomRef} aria-hidden="true" />
        </div>
      )}
    </div>
  );
}
