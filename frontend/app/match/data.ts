export type MatchHeroMode = "default" | "supplement" | "reset";
export type MatchInputState = "default" | "filled" | "invalid" | "submitting";
export type MatchResumeState = "default" | "invalid" | "saved";
export type MatchLoadingState = "loading" | "error";
export type MatchRecommendationsState = "default" | "empty" | "error";
export type MatchDetailState = "default" | "saved" | "applied" | "expired";
export type MatchAdjustChoice = "supplement" | "resume" | "reset";
export type MatchResetChoice = "upload" | "rewrite";

export type MatchInputContent = {
  title: string;
  subtitle: string;
  cta: string;
  backgroundPlaceholder: string;
  preferencePlaceholder: string;
  showUploadHint: boolean;
};

export type MatchInputStateContent = {
  helperText: string;
  bannerTone: "info" | "danger" | "success";
  bannerTitle: string;
  bannerText: string;
  ctaLabel?: string;
  disabled?: boolean;
};

export type MatchOverviewChip = {
  label: string;
  value: string;
  tone: "dark" | "blue";
};

export type MatchTag = { label: string; tone: "dark" | "soft" };

export type MatchJob = {
  id: string;
  title: string;
  company: string;
  city: string;
  salary: string;
  score: number;
  scoreTone: "dark" | "blue";
  actionLabel: string;
  actionTone: "dark" | "blue";
  logoText: string;
  logoTone: "dark" | "blue" | "teal";
  reasonTone: "gray" | "blue";
  reasonIcon: "spark" | "bolt" | "rocket";
  reasons: string[];
  tags: MatchTag[];
  saved?: boolean;
};

export type MatchDetail = {
  id: string;
  title: string;
  company: string;
  city: string;
  district: string;
  salary: string;
  openings: string;
  published: string;
  benefits: string[];
  score: number;
  scoreLabel: string;
  summary: string;
  recruiter: {
    name: string;
    role: string;
    quote: string;
    initials: string;
  };
  facts: Array<{
    label: string;
    value: string;
  }>;
  recommendationCards: Array<{
    title: string;
    text: string;
    icon: "brain" | "trend" | "group";
  }>;
  requirements: Array<{
    title: string;
    text: string;
    icon: "shield" | "code" | "globe" | "chart";
  }>;
  workContent: string[];
  idealProfile: string[];
  skillTags: string[];
};

export type MatchStatusPanel = {
  title: string;
  description: string;
  actionLabel: string;
  actionHref: string;
};

export const inputContentByMode: Record<MatchHeroMode, MatchInputContent> = {
  default: {
    title: "Tell us about your background",
    subtitle: "Paste your resume summary and job preferences so the agent can start matching.",
    cta: "Start matching",
    backgroundPlaceholder:
      "Example: Computer Science student with internship experience in Python, SQL, analytics, or frontend projects...",
    preferencePlaceholder:
      "Example: Shanghai or remote, internship roles, AI engineer or data roles, salary expectations, preferred companies...",
    showUploadHint: true,
  },
  supplement: {
    title: "Add more signal",
    subtitle: "The more concrete examples you provide, the better the recommendation quality will be.",
    cta: "Update and retry",
    backgroundPlaceholder: "Add projects, internships, tools, industries, or strengths that were missing before...",
    preferencePlaceholder: "Clarify target cities, role families, salary, remote preference, and must-have conditions...",
    showUploadHint: false,
  },
  reset: {
    title: "Rewrite your profile",
    subtitle: "Clear the current draft and create a new matching profile from scratch.",
    cta: "Reset and continue",
    backgroundPlaceholder: "Write a fresh background summary here...",
    preferencePlaceholder: "Write a fresh preference summary here...",
    showUploadHint: false,
  },
};

export const inputStateContent: Record<MatchInputState, MatchInputStateContent> = {
  default: {
    helperText: "Fill in both fields to start the matching flow.",
    bannerTone: "info",
    bannerTitle: "Ready to match",
    bannerText: "We will combine your profile, preferences, and live job data to generate recommendations.",
  },
  filled: {
    helperText: "Your information looks complete and ready for matching.",
    bannerTone: "success",
    bannerTitle: "Looks good",
    bannerText: "You can continue editing, or start matching now.",
  },
  invalid: {
    helperText: "Please provide a little more detail in both fields before we can start.",
    bannerTone: "danger",
    bannerTitle: "More information needed",
    bannerText: "Add clearer background details and job preferences so the system can score jobs reliably.",
    ctaLabel: "Complete the form",
    disabled: true,
  },
  submitting: {
    helperText: "Your profile is being processed and matched against current openings.",
    bannerTone: "info",
    bannerTitle: "Matching in progress",
    bannerText: "Please wait while we analyze your profile and rank relevant jobs.",
    ctaLabel: "Matching...",
    disabled: true,
  },
};

export const defaultBackgroundDraft =
  "I am a 2026 Computer Science student with internship experience in Python, SQL, analytics, and product-facing engineering work.";

export const defaultPreferenceDraft =
  "Looking for internship roles in Shanghai, Singapore, or remote-friendly teams. Interested in AI engineer, data, or platform roles.";

export const resumeValidationMessages = [
  "Add a short summary of your education, internship, or project experience.",
  "List a few tools or technologies you are comfortable using.",
  "Describe the kinds of roles, cities, or work styles you want next.",
];

export const recommendationStatusPanels: Record<Exclude<MatchRecommendationsState, "default">, MatchStatusPanel> = {
  empty: {
    title: "No strong matches yet",
    description: "Try adding more skills, narrowing the target role, or relaxing location and salary constraints.",
    actionLabel: "Adjust my profile",
    actionHref: "/match/recommendations?sheet=adjust-info&choice=supplement",
  },
  error: {
    title: "We could not load recommendations",
    description: "Please go back to your input page and try the matching flow again.",
    actionLabel: "Back to input",
    actionHref: "/match/profile/input?state=filled",
  },
};

export const loadingErrorPanel: MatchStatusPanel = {
  title: "Loading interrupted",
  description: "Something went wrong while preparing your recommendation list. Please retry the matching flow.",
  actionLabel: "Return to input",
  actionHref: "/match/profile/input?state=filled",
};

export const detailStateContent: Record<MatchDetailState, MatchStatusPanel> = {
  default: {
    title: "Ready to apply",
    description: "This role looks aligned with your current profile and preferences.",
    actionLabel: "Apply to this role",
    actionHref: "#apply",
  },
  saved: {
    title: "Saved for later",
    description: "You can come back to this role after comparing it with other recommendations.",
    actionLabel: "Back to recommendations",
    actionHref: "/match/recommendations",
  },
  applied: {
    title: "Application sent",
    description: "Track your next steps and keep refining your profile for the next round.",
    actionLabel: "View more jobs",
    actionHref: "/match/recommendations",
  },
  expired: {
    title: "This role may be outdated",
    description: "The posting may be closed or stale. Browse the latest list for fresher opportunities.",
    actionLabel: "Browse latest jobs",
    actionHref: "/match/recommendations",
  },
};

export const loadingMessages = [
  "Syncing the latest openings...",
  "Scoring your profile against live jobs...",
  "Ranking the most relevant roles...",
  "Preparing a recommendation summary...",
];

export const overviewChips: MatchOverviewChip[] = [
  { label: "Jobs reviewed", value: "12", tone: "dark" },
  { label: "High matches", value: "5", tone: "blue" },
];

export const jobs: MatchJob[] = [
  {
    id: "frontend-intern-shanghai",
    title: "Frontend Engineer Intern",
    company: "Blue Orbit AI",
    city: "Shanghai",
    salary: "6k-9k",
    score: 92,
    scoreTone: "dark",
    actionLabel: "View details",
    actionTone: "dark",
    logoText: "BO",
    logoTone: "dark",
    reasonTone: "gray",
    reasonIcon: "spark",
    reasons: ["Strong overlap with React and TypeScript", "Location and internship timing fit well"],
    tags: [
      { label: "React", tone: "dark" },
      { label: "TypeScript", tone: "dark" },
      { label: "Onsite", tone: "soft" },
    ],
  },
  {
    id: "product-ops-hangzhou",
    title: "AI Product Operations Intern",
    company: "North Lake Tech",
    city: "Hangzhou",
    salary: "7k-10k",
    score: 87,
    scoreTone: "blue",
    actionLabel: "View details",
    actionTone: "blue",
    logoText: "NL",
    logoTone: "teal",
    reasonTone: "blue",
    reasonIcon: "rocket",
    reasons: ["Cross-functional experience is relevant", "AI workflow exposure is a plus"],
    tags: [
      { label: "AI", tone: "soft" },
      { label: "Ops", tone: "dark" },
      { label: "Hybrid", tone: "soft" },
    ],
  },
];

export const jobDetail: MatchDetail = {
  id: jobs[0].id,
  title: jobs[0].title,
  company: jobs[0].company,
  city: jobs[0].city,
  district: "Pudong",
  salary: jobs[0].salary,
  openings: "2 openings",
  published: "2 days ago",
  benefits: ["Mentor support", "Return offer track", "Flexible team rituals"],
  score: jobs[0].score,
  scoreLabel: "High match",
  summary: "This role lines up well with your current frontend skills, internship goals, and preferred city.",
  recruiter: {
    name: "Luna Chen",
    role: "Hiring Manager",
    quote: "We value clear execution, curiosity, and ownership in internship candidates.",
    initials: "LC",
  },
  facts: [
    { label: "workplace", value: "onsite" },
    { label: "employment", value: "internship" },
    { label: "team", value: "Frontend Platform" },
    { label: "department", value: "Product Engineering" },
    { label: "locations", value: "Shanghai, Pudong" },
    { label: "source", value: "Greenhouse" },
  ],
  recommendationCards: [
    {
      title: "Strong skill overlap",
      text: "The role explicitly asks for React, TypeScript, and product-facing implementation skills you already demonstrate.",
      icon: "brain",
    },
    {
      title: "Career direction fit",
      text: "It is a practical entry point into frontend platform work with exposure to AI product teams.",
      icon: "trend",
    },
    {
      title: "Team context makes sense",
      text: "The team structure and internship format are friendly to candidates who want mentorship and fast feedback loops.",
      icon: "group",
    },
  ],
  requirements: [
    {
      title: "Engineering basics",
      text: "Comfort with React, TypeScript, component collaboration, and API integration.",
      icon: "code",
    },
    {
      title: "Delivery quality",
      text: "Able to communicate clearly, ship iteratively, and maintain readable code.",
      icon: "shield",
    },
    {
      title: "Product collaboration",
      text: "Interested in working closely with designers, PMs, and other engineers.",
      icon: "globe",
    },
  ],
  workContent: [
    "Build and polish frontend features for recommendation and matching workflows.",
    "Work with backend APIs, design specs, and internal feedback from the product team.",
    "Help improve interaction quality, maintainability, and shipping speed across core surfaces.",
  ],
  idealProfile: ["Curious learner", "Strong communication", "Solid frontend fundamentals", "Comfortable with feedback"],
  skillTags: ["React", "TypeScript", "Next.js", "Design Systems", "API Integration"],
};

export const adjustOptions: Array<{ choice: MatchAdjustChoice; title: string; description: string }> = [
  {
    choice: "supplement",
    title: "Add more background",
    description: "Improve recommendation quality by providing more concrete experience and preferences.",
  },
  {
    choice: "resume",
    title: "Update resume source",
    description: "Upload or rework the resume details that feed into the current profile.",
  },
  {
    choice: "reset",
    title: "Start over",
    description: "Clear the current draft and rebuild the profile from scratch.",
  },
];

export const resetOptions: Array<{ choice: MatchResetChoice; title: string; description: string }> = [
  {
    choice: "upload",
    title: "Upload resume again",
    description: "Use a fresh resume source and let the system rebuild your profile.",
  },
  {
    choice: "rewrite",
    title: "Rewrite manually",
    description: "Start from a blank form and describe your background and preferences again.",
  },
];
