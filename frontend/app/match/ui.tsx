import type { ReactNode } from "react";
import Link from "next/link";

import {
  recommendationFeedbackAction,
  saveResumeProfileAction
} from "./actions";
import { MatchInputForm } from "./input-form";
import {
  adjustOptions,
  defaultBackgroundDraft,
  defaultPreferenceDraft,
  detailStateContent,
  inputContentByMode,
  jobDetail,
  jobs as defaultJobs,
  loadingErrorPanel,
  loadingMessages,
  overviewChips as defaultOverviewChips,
  recommendationStatusPanels,
  resumeValidationMessages,
  resetOptions,
  type MatchAdjustChoice,
  type MatchDetail,
  type MatchDetailState,
  type MatchHeroMode,
  type MatchInputState,
  type MatchJob,
  type MatchLoadingState,
  type MatchOverviewChip,
  type MatchRecommendationsState,
  type MatchResetChoice,
  type MatchResumeState
} from "./data";
import { MatchLoadingRedirect } from "./loading-redirect";
import { MatchLoadingRunner } from "./loading-runner";
import { MatchLoadingMessage } from "./loading-message";
import {
  getContinueSearchHref,
  getDetailPrimaryHref,
  getDetailSavedHref,
  getMockHref,
  getResetConfirmHref,
  getResumeDraftReturnHref,
  getStartMatchingHref,
  matchFlowMode
} from "./runtime";

function Icon({ name, className }: { name: string; className?: string }) {
  const classes = className ? `match-icon ${className}` : "match-icon";

  switch (name) {
    case "arrow-left":
      return <span className={classes} aria-hidden="true">{"<-"}</span>;
    case "arrow-right":
      return <span className={classes} aria-hidden="true">{"->"}</span>;
    case "rocket":
      return <span className={classes} aria-hidden="true">{"^"}</span>;
    case "upload":
      return <span className={classes} aria-hidden="true">{"^"}</span>;
    case "shield":
      return <span className={classes} aria-hidden="true">{"o"}</span>;
    case "spark":
      return <span className={classes} aria-hidden="true">{"*"}</span>;
    case "bolt":
      return <span className={classes} aria-hidden="true">{"!"}</span>;
    case "bookmark":
      return <span className={classes} aria-hidden="true">{"#"}</span>;
    case "filter":
      return <span className={classes} aria-hidden="true">{"="}</span>;
    case "tune":
      return <span className={classes} aria-hidden="true">{"+"}</span>;
    case "brain":
      return <span className={classes} aria-hidden="true">{"*"}</span>;
    case "trend":
      return <span className={classes} aria-hidden="true">{"^"}</span>;
    case "group":
      return <span className={classes} aria-hidden="true">{"o"}</span>;
    case "code":
      return <span className={classes} aria-hidden="true">&lt;/&gt;</span>;
    case "globe":
      return <span className={classes} aria-hidden="true">{"O"}</span>;
    case "chart":
      return <span className={classes} aria-hidden="true">{"[]"}</span>;
    case "send":
      return <span className={classes} aria-hidden="true">{">"}</span>;
    case "briefcase":
      return <span className={classes} aria-hidden="true">{"[]"}</span>;
    default:
      return <span className={classes} aria-hidden="true">{"?"}</span>;
  }
}

function MatchAction({
  href,
  className,
  disabled = false,
  children
}: {
  href?: string;
  className: string;
  disabled?: boolean;
  children: ReactNode;
}) {
  if (!href || disabled) {
    return (
      <button type="button" className={className} disabled={disabled}>
        {children}
      </button>
    );
  }

  return (
    <Link href={href} className={className}>
      {children}
    </Link>
  );
}

export function MatchShell({
  activeTab,
  footer = "default",
  mutedStatus = false,
  children
}: {
  activeTab: "Input" | "Ranking" | "Detail";
  footer?: "default" | "simple" | "detail";
  mutedStatus?: boolean;
  children: ReactNode;
}) {
  const tabs: Array<{ label: "Input" | "Ranking"; href: string }> = [
    { label: "Input", href: "/match/profile/input" },
    { label: "Ranking", href: "/match/recommendations" }
  ];

  return (
    <div className="match-app-shell">
      <header className="match-topbar">
        <div className="match-topbar-inner">
          <div className="match-brand-row">
            <div className="match-brand">AcquisitionAgent</div>
            <nav className="match-nav" aria-label="Match flow">
              {tabs.map((tab) => (
                <Link key={tab.label} href={tab.href} className={tab.label === activeTab ? "is-active" : undefined}>
                  {tab.label}
                </Link>
              ))}
            </nav>
          </div>
          <div className="match-topbar-actions">
            <Link href="/match/debug" className="match-link-action">
              Debug
            </Link>
            <span className={`match-status ${mutedStatus ? "is-muted" : ""}`}>Status: Active</span>
          </div>
        </div>
      </header>
      {children}
      {footer === "default" ? <footer className="match-footer">Powered by JobMatchAgent</footer> : null}
    </div>
  );
}

function StatusBanner({
  tone,
  title,
  text
}: {
  tone: "info" | "danger" | "success";
  title: string;
  text: string;
}) {
  return (
    <section className={`match-status-banner is-${tone}`}>
      <strong>{title}</strong>
      <p>{text}</p>
    </section>
  );
}

function FeatureCard({
  icon,
  title,
  text,
  tone
}: {
  icon: string;
  title: string;
  text: string;
  tone: "blue" | "dark";
}) {
  return (
    <article className="match-feature-card">
      <span className={`match-feature-icon ${tone === "blue" ? "is-blue" : ""}`}>
        <Icon name={icon} />
      </span>
      <h3>{title}</h3>
      <p>{text}</p>
    </article>
  );
}

export function MatchInputPage({
  mode = "default",
  state = "default",
  draft,
  preferenceDraft
}: {
  mode?: MatchHeroMode;
  state?: MatchInputState;
  draft?: string;
  preferenceDraft?: string;
}) {
  const content = inputContentByMode[mode];

  return (
    <MatchShell activeTab="Input" footer="simple">
      <main className="match-hero-page">
        <div className="match-hero-glow match-hero-glow-right" />
        <div className="match-hero-glow match-hero-glow-left" />
        <section className="match-input-section">
          <div className="match-heading">
            <h1>{content.title}</h1>
            <p>{content.subtitle}</p>
          </div>

          <section className="match-card match-input-card">
            <MatchInputForm
              mode={mode}
              initialBackgroundText={draft ?? (state === "default" || state === "invalid" ? "" : defaultBackgroundDraft)}
              initialPreferenceText={
                preferenceDraft ?? (state === "default" || state === "invalid" ? "" : defaultPreferenceDraft)
              }
            />
          </section>

          <section className="match-feature-grid">
            <FeatureCard icon="brain" title={"\u667a\u80fd\u89e3\u6790"} text={"\u81ea\u52a8\u63d0\u53d6\u80cc\u666f\u6458\u8981\u4e2d\u7684\u7ecf\u5386\u3001\u6280\u80fd\u4e0e\u610f\u5411\u7ebf\u7d22\u3002"} tone="blue" />
            <FeatureCard icon="shield" title={"\u53ef\u89e3\u91ca\u6027"} text={"\u8f93\u5165\u9875\u3001\u52a0\u8f7d\u9875\u548c\u7ed3\u679c\u9875\u4f1a\u6309\u9636\u6bb5\u53cd\u9988\u5f53\u524d\u6d41\u7a0b\u72b6\u6001\u3002"} tone="dark" />
            <FeatureCard icon="trend" title={"\u5feb\u901f\u8fed\u4ee3"} text={"\u5f53\u63a8\u8350\u4e0d\u7406\u60f3\u65f6\uff0c\u53ef\u4ee5\u7ee7\u7eed\u8865\u5145\u504f\u597d\u5e76\u7acb\u5373\u91cd\u65b0\u8ba1\u7b97\u3002"} tone="dark" />
          </section>
        </section>
      </main>
    </MatchShell>
  );
}

type ResumeDraft = {
  schoolName?: string;
  major?: string;
  grade?: string;
  graduationDate?: string;
  internships?: string;
  projects?: string;
  skills?: string[];
  certificates?: string;
  targetDirections?: string;
  languages?: string;
  validationMessages?: string[];
};

function ResumeField({
  label,
  name,
  value,
  placeholder,
  textarea = false
}: {
  label: string;
  name: string;
  value?: string;
  placeholder?: string;
  textarea?: boolean;
}) {
  return (
    <label className="match-form-field">
      <span>{label}</span>
      {textarea ? (
        <textarea name={name} defaultValue={value} placeholder={placeholder} rows={4} />
      ) : (
        <input name={name} defaultValue={value} placeholder={placeholder} />
      )}
    </label>
  );
}

export function MatchResumePage({
  state = "default",
  draft
}: {
  state?: MatchResumeState;
  draft?: ResumeDraft;
}) {
  const validationMessages =
    draft?.validationMessages && draft.validationMessages.length > 0
      ? draft.validationMessages
      : resumeValidationMessages;
  const canContinue = state !== "invalid";

  return (
    <MatchShell activeTab="Input" footer="simple">
      <main className="match-resume-page">
        <section className="match-heading is-compact">
          <h1>{"\u5b8c\u5584\u7ed3\u6784\u5316\u7b80\u5386"}</h1>
          <p>{"\u8fd9\u4e00\u6b65\u4f1a\u628a\u4f60\u7684\u6559\u80b2\u3001\u9879\u76ee\u548c\u6280\u80fd\u62c6\u6210\u66f4\u7a33\u5b9a\u7684\u5b57\u6bb5\uff0c\u65b9\u4fbf\u540e\u7eed\u63a8\u8350\u4e0e\u89e3\u91ca\u3002"}</p>
        </section>

        <form action={matchFlowMode === "real" ? saveResumeProfileAction : undefined} className="match-resume-layout">
          {state === "invalid" ? (
            <StatusBanner tone="danger" title={"\u8fd8\u6709\u5173\u952e\u4fe1\u606f\u5f85\u8865\u5145"} text={validationMessages.join(" ")} />
          ) : null}
          {state === "saved" ? (
            <StatusBanner tone="success" title={"\u7b80\u5386\u5df2\u4fdd\u5b58"} text={"\u7ed3\u6784\u5316\u7b80\u5386\u5df2\u540c\u6b65\uff0c\u53ef\u4ee5\u7ee7\u7eed\u53d1\u8d77\u63a8\u8350\u3002"} />
          ) : null}

          <section className="match-card match-resume-card">
            <h2>{"\u57fa\u672c\u4fe1\u606f"}</h2>
            <div className="match-form-grid is-two">
              <ResumeField label={"\u5b66\u6821"} name="school_name" value={draft?.schoolName} placeholder={"\u4f8b\u5982\uff1a\u540c\u6d4e\u5927\u5b66"} />
              <ResumeField label={"\u4e13\u4e1a"} name="major" value={draft?.major} placeholder={"\u4f8b\u5982\uff1a\u8ba1\u7b97\u673a\u79d1\u5b66\u4e0e\u6280\u672f"} />
              <ResumeField label={"\u5e74\u7ea7"} name="grade" value={draft?.grade} placeholder={"\u4f8b\u5982\uff1a\u5927\u56db / \u5e94\u5c4a"} />
              <ResumeField label={"\u6bd5\u4e1a\u65f6\u95f4"} name="graduation_date" value={draft?.graduationDate} placeholder={"\u4f8b\u5982\uff1a2026-06"} />
            </div>
          </section>

          <section className="match-card match-resume-card">
            <h2>{"\u7ecf\u5386\u4e0e\u6280\u80fd"}</h2>
            <div className="match-form-grid">
              <ResumeField label={"\u5b9e\u4e60\u7ecf\u5386"} name="internships" value={draft?.internships} placeholder={"\u6bcf\u884c\u4e00\u6bb5\u7ecf\u5386"} textarea />
              <ResumeField label={"\u9879\u76ee\u7ecf\u5386"} name="projects" value={draft?.projects} placeholder={"\u6bcf\u884c\u4e00\u4e2a\u9879\u76ee"} textarea />
              <ResumeField label={"\u6280\u80fd\u6807\u7b7e"} name="skills" value={(draft?.skills ?? []).join(", ")} placeholder={"\u4f8b\u5982\uff1aReact, TypeScript, Python"} />
              <ResumeField label={"\u8bc1\u4e66/\u5956\u9879"} name="certificates" value={draft?.certificates} placeholder={"\u4f8b\u5982\uff1a\u82f1\u8bed\u516d\u7ea7 / \u5956\u9879 / \u5f00\u6e90\u9879\u76ee"} />
              <ResumeField label={"\u76ee\u6807\u65b9\u5411"} name="target_directions" value={draft?.targetDirections} placeholder={"\u4f8b\u5982\uff1a\u524d\u7aef\u5f00\u53d1, \u4ea7\u54c1\u8fd0\u8425"} />
              <ResumeField label={"\u8bed\u8a00\u80fd\u529b"} name="languages" value={draft?.languages} placeholder={"\u4f8b\u5982\uff1a\u4e2d\u6587, \u82f1\u8bed"} />
            </div>
          </section>

          <div className="match-inline-actions">
            <MatchAction href={getResumeDraftReturnHref()} className="match-button match-button-soft">
              {"\u8fd4\u56de\u8f93\u5165\u9875"}
            </MatchAction>
            <button type="submit" className="match-button match-button-primary" disabled={!canContinue && matchFlowMode !== "real"}>
              {"\u4fdd\u5b58\u5e76\u7ee7\u7eed"}
            </button>
          </div>
        </form>
      </main>
    </MatchShell>
  );
}

export function MatchLoadingPage({
  state = "loading",
  nextHref,
  autoStart = false
}: {
  state?: MatchLoadingState;
  nextHref?: string;
  autoStart?: boolean;
}) {
  return (
    <main className="match-loading-page">
      <header className="match-loading-header">
        <strong>AcquisitionAgent</strong>
        <div className="match-loading-status">
          <span className="match-loading-status-icon" aria-hidden="true">
            o
          </span>
          <span>{"\u667a\u80fd\u5b89\u5168\u5339\u914d\u4e2d"}</span>
        </div>
      </header>

      <section className="match-loading-main">
        <div className="match-loading-blur match-loading-blur-center" aria-hidden="true" />
        <div className="match-loading-blur match-loading-blur-left" aria-hidden="true" />
        <div className="match-loading-blur match-loading-blur-right" aria-hidden="true" />

        <div className="match-loading-content">
          <div className="match-loader-visual">
            <div className="match-loader-ring is-outer" />
            <div className="match-loader-ring is-inner" />
            <div className="match-loader-core">
              <div className="match-loader-core-icon-wrap">
                                <svg viewBox="0 0 48 48" className="match-loader-brain" aria-hidden="true">
                  <rect x="11" y="16" width="26" height="18" rx="5" fill="none" stroke="currentColor" strokeWidth="3.2" />
                  <path d="M18 16v-2.5c0-1.4 1.1-2.5 2.5-2.5h7c1.4 0 2.5 1.1 2.5 2.5V16" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" />
                  <path d="M11 23h26" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" />
                  <circle cx="24" cy="23" r="1.8" fill="currentColor" />
                </svg>
                <div className="match-loader-core-glow" aria-hidden="true" />
              </div>
            </div>
            <span className="match-loader-dot is-top" />
            <span className="match-loader-dot is-right" />
            <span className="match-loader-dot is-bottom" />
          </div>

          <h1>{state === "error" ? loadingErrorPanel.title : "\u6b63\u5728\u4e3a\u4f60\u6574\u7406\u66f4\u5408\u9002\u7684\u804c\u4f4d"}</h1>
          {state === "error" ? (
            <p className="match-loading-subtext">{loadingErrorPanel.description}</p>
          ) : (
            <MatchLoadingMessage messages={loadingMessages} />
          )}

          <div className="match-loading-dots" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>

          <div className="match-loading-preview" aria-hidden="true">
            <div className="match-loading-preview-avatar" />
            <div className="match-loading-preview-body">
              <span />
              <span />
              <span />
              <span />
            </div>
          </div>

          {state === "error" ? (
            <div className="match-loading-recovery">
              <Link href={loadingErrorPanel.actionHref} className="match-button match-button-primary">
                {loadingErrorPanel.actionLabel}
              </Link>
            </div>
          ) : (
            <>
              {autoStart ? <MatchLoadingRunner nextHref={nextHref ?? "/match/recommendations"} /> : null}
              <MatchLoadingRedirect nextHref={autoStart ? undefined : nextHref ?? getStartMatchingHref() ?? "/match/recommendations"} delayMs={2200} />
            </>
          )}
        </div>
      </section>

      <footer className="match-loading-footer">
        <span aria-hidden="true">o</span>
        <span>{"\u60a8\u7684\u804c\u4e1a\u6570\u636e\u5df2\u7ecf\u8fc7\u7aef\u5230\u7aef\u52a0\u5bc6\uff0c\u4ec5\u7528\u4e8e AI \u5339\u914d"}</span>
      </footer>
    </main>
  );
}

function ScoreRing({
  score,
  tone = "dark",
  size = "default"
}: {
  score: number;
  tone?: "dark" | "blue";
  size?: "default" | "large";
}) {
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (Math.max(0, Math.min(score, 100)) / 100) * circumference;

  return (
    <div
      className={`${tone === "blue" ? "match-score-ring is-blue" : "match-score-ring"} ${size === "large" ? "is-large" : ""}`.trim()}
    >
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle className="match-score-track" cx="50" cy="50" r={radius} />
        <circle
          className="match-score-progress"
          cx="50"
          cy="50"
          r={radius}
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
        />
      </svg>
      <div className="match-score-label">
        <strong>{score}</strong>
        <span>MATCH</span>
      </div>
    </div>
  );
}

function factLabel(label: string) {
  switch (label) {
    case "workplace":
      return "宸ヤ綔妯″紡";
    case "employment":
      return "闆囦剑绫诲瀷";
    case "team":
      return "鍥㈤槦";
    case "department":
      return "閮ㄩ棬";
    case "openings":
      return "鎷涜仒鍚嶉";
    case "locations":
      return "鍦扮偣";
    case "source":
      return "鏉ユ簮";
    default:
      return label;
  }
}

function JobCard({ job, saved = false, dimmed = false }: { job: MatchJob; saved?: boolean; dimmed?: boolean }) {
  const detailHref = `/match/recommendations/${job.id}`;
  const overviewFacts = [
    { label: "公司", value: job.company },
    { label: "地点", value: job.city },
    { label: "薪资", value: job.salary },
  ];

  return (
    <article className={`${saved ? "match-card match-job-card is-saved" : "match-card match-job-card"} ${dimmed ? "is-dimmed" : ""}`}>
      <div className="match-job-main">
        <div className="match-job-head">
          <div className="match-job-brand">
            <span className={`${job.logoTone === "blue" ? "match-logo is-blue" : job.logoTone === "teal" ? "match-logo is-teal" : "match-logo"}`}>
              {job.logoText}
            </span>
            <div className="match-job-copy">
              <h3>{job.title}</h3>
              <p>{job.company} {"\u00b7"} {job.city} {"\u00b7"} {job.salary}</p>
            </div>
          </div>
        </div>
        <div className="match-job-body">
          <section className="match-job-overview-box">
            <h4>岗位概览</h4>
            <div className="match-job-overview-grid">
              {overviewFacts.map((fact) => (
                <div key={fact.label} className="match-job-overview-item">
                  <span>{fact.label}</span>
                  <strong>{fact.value}</strong>
                </div>
              ))}
            </div>
            <div className="match-tag-row">
              {job.tags.map((tag) => (
                <span key={tag.label} className={`${tag.tone === "soft" ? "match-outline-pill is-soft" : "match-outline-pill"}`}>
                  {tag.label}
                </span>
              ))}
            </div>
          </section>
          <div className={`${job.reasonTone === "blue" ? "match-reason-box is-blue" : "match-reason-box"}`}>
            <h4>
              <Icon name={job.reasonIcon} />
              <span>Why it fits</span>
            </h4>
            <ul>
              {job.reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </div>
        </div>
      </div>
      <div className="match-job-side">
        <ScoreRing score={job.score} tone={job.scoreTone} />
        <MatchAction
          href={detailHref}
          className={`${job.actionTone === "blue" ? "match-button match-button-fill match-button-cta is-blue" : "match-button match-button-fill match-button-primary"}`}
        >
          {job.actionLabel}
        </MatchAction>
        <form action={recommendationFeedbackAction}>
          <input type="hidden" name="recommendation_id" value={job.id} />
          <input type="hidden" name="action" value={saved ? "unsaved" : "saved"} />
          <input
            type="hidden"
            name="next_path"
            value={saved ? "/match/recommendations" : getDetailSavedHref(job.id) ?? "/match/recommendations"}
          />
          <button type="submit" className="match-button match-button-soft match-button-fill">
            {saved ? "\u53d6\u6d88\u6682\u5b58" : "\u6682\u5b58\u804c\u4f4d"}
          </button>
        </form>
      </div>
    </article>
  );
}

function AdjustmentModal({ choice, detail = false }: { choice: MatchAdjustChoice; detail?: boolean }) {
  return (
    <div className="match-overlay">
      <div className="match-modal-card">
        <h2>{detail ? "\u8c03\u6574\u540e\u518d\u51b3\u5b9a\u662f\u5426\u6295\u9012" : "\u8c03\u6574\u63a8\u8350\u4fe1\u606f"}</h2>
        <div className="match-option-list">
          {adjustOptions.map((option) => (
            <article key={option.choice} className={`match-option-card ${choice === option.choice ? "is-active" : ""}`}>
              <strong>{option.title}</strong>
              <p>{option.description}</p>
            </article>
          ))}
        </div>
        <Link href={choice === "resume" ? "/match/profile/resume" : "/match/profile/input?mode=supplement&state=filled"} className="match-button match-button-primary">
          {"\u7ee7\u7eed"}
        </Link>
      </div>
    </div>
  );
}

function ResetModal({ choice }: { choice: MatchResetChoice }) {
  return (
    <div className="match-overlay">
      <div className="match-modal-card">
        <h2>{"\u786e\u8ba4\u91cd\u7f6e\u5f53\u524d\u5339\u914d\u4fe1\u606f"}</h2>
        <div className="match-option-list">
          {resetOptions.map((option) => (
            <article key={option.choice} className={`match-option-card ${choice === option.choice ? "is-active" : ""}`}>
              <strong>{option.title}</strong>
              <p>{option.description}</p>
            </article>
          ))}
        </div>
        <Link href={getResetConfirmHref(choice) ?? "/match/profile/input?mode=reset"} className="match-button match-button-danger">
          {"\u786e\u8ba4\u91cd\u7f6e"}
        </Link>
        <Link href={getMockHref("/match/recommendations") ?? "/match/recommendations"} className="match-button match-button-soft">
          {"\u53d6\u6d88"}
        </Link>
      </div>
    </div>
  );
}

export function MatchRecommendationsPage({
  state = "default",
  sheet,
  dialog,
  choice = "supplement",
  resetChoice = "upload",
  savedJobId,
  heroTitle,
  heroDescription,
  overviewChips = defaultOverviewChips,
  jobs = defaultJobs
}: {
  state?: MatchRecommendationsState;
  sheet?: string;
  dialog?: string;
  choice?: MatchAdjustChoice;
  resetChoice?: MatchResetChoice;
  savedJobId?: string;
  heroTitle?: string;
  heroDescription?: string;
  overviewChips?: MatchOverviewChip[];
  jobs?: MatchJob[];
}) {
  const statusPanel = state === "default" ? null : recommendationStatusPanels[state];

  return (
    <MatchShell activeTab="Ranking">
      <main className="match-results-page">
        <section className="match-results-hero">
          <div className="match-results-copy">
            <h1>{heroTitle ?? `\u5df2\u4e3a\u4f60\u627e\u5230 ${jobs.length} \u4e2a\u63a8\u8350\u5c97\u4f4d`}</h1>
            <p>{heroDescription ?? "\u57fa\u4e8e\u4f60\u7684\u80cc\u666f\u548c\u504f\u597d\uff0c\u7cfb\u7edf\u5df2\u6574\u7406\u51fa\u5f53\u524d\u4f18\u5148\u7ea7\u66f4\u9ad8\u7684\u63a8\u8350\u7ed3\u679c\u3002"}</p>
          </div>
          <div className="match-results-actions">
            <button type="button" className="match-pill-filter">
              <Icon name="filter" />
              <span>{"\u667a\u80fd\u6392\u5e8f\uff1a\u5339\u914d\u5ea6\u4f18\u5148"}</span>
            </button>
            <Link href="/match/recommendations?sheet=adjust-info&choice=supplement" className="match-button match-button-primary">
              <Icon name="tune" />
              <span>{"\u8c03\u6574\u6211\u7684\u4fe1\u606f"}</span>
            </Link>
          </div>
        </section>

        {statusPanel ? (
          <section className={`match-card match-state-panel ${state === "error" ? "is-danger" : ""}`}>
            <div>
              <h2>{statusPanel.title}</h2>
              <p>{statusPanel.description}</p>
            </div>
            <Link href={statusPanel.actionHref} className="match-button match-button-primary">
              {statusPanel.actionLabel}
            </Link>
          </section>
        ) : null}

        <section className="match-overview-row">
          {overviewChips.map((chip) => (
            <article key={chip.label} className="match-overview-chip">
              <div>
                <small>{chip.label}</small>
                <strong>{chip.value}</strong>
              </div>
            </article>
          ))}
        </section>

        <section className="match-job-list">
          {jobs.map((job) => (
            <JobCard key={job.id} job={job} saved={savedJobId === job.id} dimmed={state === "empty"} />
          ))}
        </section>

        <section className="match-more-card">
          <p>{"\u5982\u679c\u8fd9\u6279\u7ed3\u679c\u8fd8\u4e0d\u591f\u8d34\u8fd1\uff0c\u4f60\u53ef\u4ee5\u7ee7\u7eed\u8865\u5145\u504f\u597d\uff0c\u7cfb\u7edf\u4f1a\u6269\u5c55\u66f4\u591a\u76f8\u8fd1\u5c97\u4f4d\u65b9\u5411\u3002"}</p>
          <Link href={getContinueSearchHref() ?? "/match/profile/input?mode=supplement&state=filled"} className="match-button match-button-muted">
            {"\u7ee7\u7eed\u5bfb\u627e"}
          </Link>
        </section>
      </main>
      {sheet === "adjust-info" ? <AdjustmentModal choice={choice} /> : null}
      {dialog === "reset-confirm" ? <ResetModal choice={resetChoice} /> : null}
    </MatchShell>
  );
}

function DetailSidebar({ detail, state = "default" }: { detail: MatchDetail; state?: MatchDetailState }) {
  const status = detailStateContent[state];

  return (
    <aside className="match-detail-sidebar">
      <section className="match-card match-detail-score-card">
        <ScoreRing score={detail.score} size="large" />
        <h3>{state === "default" ? detail.scoreLabel : status.title}</h3>
        <p>{state === "default" ? detail.summary : status.description}</p>
        <MatchAction
          href={getDetailPrimaryHref(detail.id, state, status.actionHref) ?? status.actionHref}
          className="match-button match-button-primary match-button-fill"
          disabled={state === "expired"}
        >
          {status.actionLabel}
        </MatchAction>
        <MatchAction href={getDetailSavedHref(detail.id)} className="match-button match-button-soft match-button-fill">
          {state === "saved" ? "\u5df2\u6682\u5b58\u804c\u4f4d" : "\u6682\u5b58\u804c\u4f4d"}
        </MatchAction>
      </section>

      <section className="match-card match-recruiter-card">
        <small>{"\u804c\u4f4d\u53d1\u5e03\u8005"}</small>
        <div className="match-recruiter-row">
          <span className="match-avatar is-dark">{detail.recruiter.initials}</span>
          <div>
            <strong>{detail.recruiter.name}</strong>
            <p>{detail.recruiter.role}</p>
          </div>
        </div>
        <blockquote>{detail.recruiter.quote}</blockquote>
      </section>

      <section className="match-card match-office-card" aria-hidden="true">
        <div className="match-office-photo" />
        <div className="match-office-caption">
          <strong>{detail.company}</strong>
          <span>{"\u529e\u516c\u73af\u5883\u9884\u89c8"}</span>
        </div>
      </section>
    </aside>
  );
}

export function MatchDetailPage({
  detail = jobDetail,
  state = "default",
  sheet,
  dialog,
  choice = "supplement",
  resetChoice = "upload"
}: {
  detail?: MatchDetail;
  state?: MatchDetailState;
  sheet?: string;
  dialog?: string;
  choice?: MatchAdjustChoice;
  resetChoice?: MatchResetChoice;
}) {
  const locationMeta = [detail.city, detail.district].filter(
    (value) => value && value !== "-"
  );

  return (
    <MatchShell activeTab="Detail" footer="detail" mutedStatus>
      <main className="match-detail-page">
        <Link href="/match/recommendations" className="match-back-link">
          <Icon name="arrow-left" />
          <span>{"\u8fd4\u56de\u63a8\u8350\u5217\u8868"}</span>
        </Link>

        <div className="match-detail-grid">
          <div className="match-detail-main">
            <section className="match-card match-detail-header">
              <div className="match-detail-brand">
                <span className="match-logo is-dark">{detail.company.slice(0, 2).toUpperCase()}</span>
                <div>
                  <h1>{detail.title}</h1>
                  <div className="match-detail-meta">
                    <span>{detail.company}</span>
                    <span>{locationMeta.length > 0 ? locationMeta.join(" 路 ") : "Location not specified"}</span>
                    <span>{detail.published}</span>
                  </div>
                </div>
              </div>
              <div className="match-detail-comp">
                <strong>{detail.salary}</strong>
                <small>{detail.openings}</small>
                <div className="match-benefit-row">
                  {detail.benefits.map((benefit, index) => (
                    <span key={`benefit-${index}-${benefit}`}>{benefit}</span>
                  ))}
                </div>
              </div>
            </section>

            <section className="match-detail-insight">
              <h2>{"\u4e3a\u4ec0\u4e48\u63a8\u8350\u7ed9\u4f60"}</h2>
              <div className="match-insight-grid">
                {detail.recommendationCards.map((card, index) => (
                  <article key={`insight-${index}-${card.title}`} className="match-insight-card">
                    <h3>{card.title}</h3>
                    <p>{card.text}</p>
                  </article>
                ))}
              </div>
            </section>

            {detail.facts.length > 0 ? (
              <section className="match-card match-detail-facts">
                <h2>{"\u5c97\u4f4d\u6982\u89c8"}</h2>
                <div className="match-fact-grid">
                  {detail.facts.map((fact) => (
                    <article key={`${fact.label}-${fact.value}`} className="match-fact-card">
                      <small>{fact.label}</small>
                      <strong>{fact.value}</strong>
                    </article>
                  ))}
                </div>
              </section>
            ) : null}

            <section className="match-card match-detail-sections">
              {detail.skillTags.length > 0 ? (
                <div>
                  <h2>{"\u6280\u80fd\u5173\u952e\u8bcd"}</h2>
                  <div className="match-ideal-row">
                    {detail.skillTags.map((item, index) => (
                      <span key={`skill-${index}-${item}`} className="match-outline-pill">
                        {item}
                      </span>
                    ))}
                  </div>
                </div>
              ) : null}

              <div>
                <h2>{"\u6838\u5fc3\u8981\u6c42"}</h2>
                <div className="match-requirement-grid">
                  {detail.requirements.map((item, index) => (
                    <article key={`requirement-${index}-${item.title}`} className="match-requirement-card">
                      <div>
                        <h3>{item.title}</h3>
                        <p>{item.text}</p>
                      </div>
                      <span className="match-requirement-icon">
                        <Icon name={item.icon} />
                      </span>
                    </article>
                  ))}
                </div>
              </div>

              <div>
                <h2>{"\u5de5\u4f5c\u5185\u5bb9"}</h2>
                <ol className="match-work-list">
                  {detail.workContent.map((item, index) => (
                    <li key={`work-${index}-${item.slice(0, 24)}`}>
                      <span>{String(index + 1).padStart(2, "0")}</span>
                      <p>{item}</p>
                    </li>
                  ))}
                </ol>
              </div>

              <div>
                <h2>{"\u9002\u5408\u4eba\u7fa4"}</h2>
                <div className="match-ideal-row">
                  {detail.idealProfile.map((item, index) => (
                    <span key={`skill-${index}-${item}`} className="match-outline-pill">
                      {item}
                    </span>
                  ))}
                </div>
              </div>
            </section>
          </div>

          <DetailSidebar detail={detail} state={state} />
        </div>
      </main>
      {sheet === "adjust-info" ? <AdjustmentModal detail choice={choice} /> : null}
      {dialog === "reset-confirm" ? <ResetModal choice={resetChoice} /> : null}
    </MatchShell>
  );
}





