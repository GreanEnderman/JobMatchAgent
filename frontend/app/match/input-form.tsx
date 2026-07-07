"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { startMatchingAction } from "./actions";
import { inputContentByMode, inputStateContent, type MatchHeroMode, type MatchInputState } from "./data";
import { getMatchLoadingHref, getStartMatchingHref, matchFlowMode } from "./runtime";

const CITY_KEYWORDS = ["shanghai", "beijing", "shenzhen", "guangzhou", "hangzhou", "hong kong", "\u4e0a\u6d77", "\u5317\u4eac", "\u6df1\u5733", "\u5e7f\u5dde", "\u676d\u5dde", "\u9999\u6e2f"] as const;
const JOB_TYPE_KEYWORDS = ["internship", "intern", "campus_fulltime", "fulltime", "full-time", "\u5b9e\u4e60", "\u5168\u804c", "\u6821\u62db"] as const;
const START_PAYLOAD_KEY = "match:start-payload";

function hasKeyword(text: string, keywords: readonly string[]): boolean {
  const lowered = text.toLowerCase();
  return keywords.some((keyword) => lowered.includes(keyword));
}

function deriveInputState(backgroundText: string, preferenceText: string): MatchInputState {
  const background = backgroundText.trim();
  const preference = preferenceText.trim();

  if (!background && !preference) {
    return "default";
  }

  return preference.length > 0 && hasKeyword(preference, CITY_KEYWORDS) && hasKeyword(preference, JOB_TYPE_KEYWORDS)
    ? "filled"
    : "invalid";
}

function Icon({ name, className }: { name: string; className?: string }) {
  const classes = className ? `match-icon ${className}` : "match-icon";

  switch (name) {
    case "spark":
      return <svg viewBox="0 0 24 24" className={classes} aria-hidden="true"><path d="m12 4 1.7 4.3L18 10l-4.3 1.7L12 16l-1.7-4.3L6 10l4.3-1.7L12 4Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" /></svg>;
    case "briefcase":
      return <svg viewBox="0 0 24 24" className={classes} aria-hidden="true"><path d="M8 7V5h8v2M4.5 8.5h15v10h-15v-10Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" /></svg>;
    case "rocket":
      return <svg viewBox="0 0 24 24" className={classes} aria-hidden="true"><path d="M13 4c3 1 5 3 6 6l-4 2-4-4 2-4Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" /><path d="M11 8 6 13l5 5 5-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" /><path d="M5 19c1.6-.2 2.8-1.4 3-3-1.6.2-2.8 1.4-3 3Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" /></svg>;
    case "upload":
      return <svg viewBox="0 0 24 24" className={classes} aria-hidden="true"><path d="M12 4v10" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /><path d="m8.5 7.5 3.5-3.5 3.5 3.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /><path d="M6 14v4h12v-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>;
    case "arrow-right":
      return <svg viewBox="0 0 24 24" className={classes} aria-hidden="true"><path d="m9 6 6 6-6 6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>;
    case "warning":
      return <svg viewBox="0 0 24 24" className={classes} aria-hidden="true"><path d="M12 4 4 19h16L12 4Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" /><path d="M12 9v4M12 16h.01" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>;
    case "shield":
      return <svg viewBox="0 0 24 24" className={classes} aria-hidden="true"><path d="M12 3 5.5 5.5v5c0 4.4 2.7 8.3 6.5 9.5 3.8-1.2 6.5-5.1 6.5-9.5v-5L12 3Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" /></svg>;
    case "info":
      return <svg viewBox="0 0 24 24" className={classes} aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth="1.6" /><path d="M12 10v5M12 7h.01" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>;
    default:
      return <svg viewBox="0 0 24 24" className={classes} aria-hidden="true"><circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" strokeWidth="1.8" /></svg>;
  }
}

function StatusBanner({ tone, title, text }: { tone: "info" | "danger" | "success"; title: string; text: string }) {
  return (
    <section className={`match-status-banner is-${tone}`}>
      <span className="match-status-banner-icon">
        <Icon name={tone === "danger" ? "warning" : tone === "success" ? "shield" : "info"} />
      </span>
      <div>
        <strong>{title}</strong>
        <p>{text}</p>
      </div>
    </section>
  );
}

export function MatchInputForm({ mode, initialBackgroundText, initialPreferenceText }: { mode: MatchHeroMode; initialBackgroundText?: string; initialPreferenceText?: string }) {
  const router = useRouter();
  const content = inputContentByMode[mode];
  const [backgroundText, setBackgroundText] = useState(initialBackgroundText ?? "");
  const [preferenceText, setPreferenceText] = useState(initialPreferenceText ?? "");
  const state = useMemo(() => deriveInputState(backgroundText, preferenceText), [backgroundText, preferenceText]);
  const stateContent = inputStateContent[state];
  const isStartDisabled = Boolean(stateContent.disabled);
  const startHref = isStartDisabled ? undefined : getStartMatchingHref();
  const loadingHref = getMatchLoadingHref("/match/recommendations");

  return (
    <>
      <form
        action={matchFlowMode === "real" ? startMatchingAction : undefined}
        onSubmit={(event) => {
          if (matchFlowMode !== "real" || isStartDisabled) {
            return;
          }

          const form = event.currentTarget;
          const formData = new FormData(form);
          sessionStorage.setItem(
            START_PAYLOAD_KEY,
            JSON.stringify({
              background_text: String(formData.get("background_text") ?? ""),
              preference_text: String(formData.get("preference_text") ?? "")
            })
          );
          event.preventDefault();
          router.push(loadingHref);
        }}
      >
        <div className="match-input-stack">
          <section className="match-input-block">
            <div className="match-input-block-head">
              <div>
                <span className="match-input-eyebrow">{"\u80fd\u529b\u753b\u50cf"}</span>
                <h2>{"\u6211\u7684\u80cc\u666f / \u7b80\u5386\u6458\u8981"}</h2>
              </div>
              <span className="match-input-badge">{"\u53ef\u7c98\u8d34\u7b80\u5386"}</span>
            </div>
            <div className={`match-textarea-wrap ${state === "invalid" ? "is-invalid" : ""}`}>
              <textarea name="background_text" value={backgroundText} onChange={(event) => setBackgroundText(event.target.value)} placeholder={content.backgroundPlaceholder} />
              <span className="match-textarea-corner"><Icon name="spark" /></span>
            </div>
          </section>
          <section className="match-input-block match-input-block-secondary">
            <div className="match-input-block-head">
              <div>
                <span className="match-input-eyebrow">{"\u6c42\u804c\u610f\u5411"}</span>
                <h2>{"\u6211\u60f3\u627e\u4ec0\u4e48\u5de5\u4f5c"}</h2>
              </div>
              <span className="match-input-badge is-blue">{"\u81ea\u7136\u8bed\u8a00\u63cf\u8ff0\u504f\u597d"}</span>
            </div>
            <div className={`match-textarea-wrap match-textarea-wrap-secondary ${state === "invalid" ? "is-invalid" : ""}`}>
              <textarea name="preference_text" value={preferenceText} onChange={(event) => setPreferenceText(event.target.value)} placeholder={content.preferencePlaceholder} />
              <span className="match-textarea-corner"><Icon name="briefcase" /></span>
            </div>
          </section>
        </div>
        <p className={`match-field-note ${state === "invalid" ? "is-danger" : ""}`}>{stateContent.helperText}</p>
        {matchFlowMode === "real" ? (
          <button type="submit" className={`match-button match-button-primary match-button-wide ${isStartDisabled ? "is-disabled" : ""}`} disabled={isStartDisabled}>
            <span>{stateContent.ctaLabel ?? content.cta}</span>
            <Icon name="rocket" />
          </button>
        ) : (
          <button type="button" className={`match-button match-button-primary match-button-wide ${isStartDisabled ? "is-disabled" : ""}`} disabled={isStartDisabled} onClick={() => { if (startHref) window.location.href = startHref; }}>
            <span>{stateContent.ctaLabel ?? content.cta}</span>
            <Icon name="rocket" />
          </button>
        )}
      </form>
      <div className="match-input-actions">
        <div className="match-upload-cluster">
          <Link href="/match/profile/resume" className="match-pill-button">
            <Icon name="upload" />
            <span>{"\u4e0a\u4f20\u7b80\u5386"}</span>
          </Link>
          {content.showUploadHint ? <span className="match-upload-hint-dot" aria-hidden="true" /> : null}
        </div>
        <span className="match-divider" />
        <Link href="/match/profile/resume" className="match-link-action">
          <span>{"\u586b\u5199\u7ed3\u6784\u5316\u7b80\u5386"}</span>
          <Icon name="arrow-right" />
        </Link>
      </div>
      <StatusBanner tone={stateContent.bannerTone} title={stateContent.bannerTitle} text={stateContent.bannerText} />
    </>
  );
}