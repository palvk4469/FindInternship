export type Onboarding = {
  profile: boolean;
  resumes: boolean;
  facts_confirmed: boolean;
  preferences: boolean;
  email: boolean;
  llm: boolean;
};

export type User = {
  id: string;
  has_extension: boolean;
  email: string;
  verified: boolean;
  is_admin: boolean;
  created_at: string;
  onboarding: Onboarding;
  own_llm: boolean;
};

export type Bullet = { id: string; text: string };

export type Experience = {
  id: string;
  company: string;
  title: string;
  location: string;
  start: string;
  end: string;
  bullets: Bullet[];
};

export type Project = {
  id: string;
  name: string;
  link: string;
  tech: string[];
  bullets: Bullet[];
};

export type Education = {
  id: string;
  institution: string;
  degree: string;
  field: string;
  start: string;
  end: string;
  grade: string;
};

export type Facts = {
  summary: string;
  skills: string[];
  experience: Experience[];
  projects: Project[];
  education: Education[];
  achievements: Bullet[];
  certifications: Bullet[];
  languages: string[];
};

export type Links = { linkedin: string; github: string; portfolio: string; other: string[] };

export type Profile = {
  full_name: string;
  phone: string;
  location: string;
  links: Links;
  work_authorization: string;
  availability: string;
  expected_stipend: number | null;
  facts: Facts;
  facts_confirmed_at: string | null;
};

export type Resume = {
  id: string;
  label: string;
  filename: string;
  size_bytes: number;
  page_count: number;
  tags: string[];
  status: "uploaded" | "extracted" | "needs_review" | "failed";
  error: string;
  created_at: string;
  has_extraction: boolean;
  extraction_method: string;
};

export type JobType = "internship" | "full_time" | "part_time" | "contract";

export type Preferences = {
  roles: string[];
  keywords: string[];
  excluded_keywords: string[];
  excluded_companies: string[];
  locations: string[];
  country: string;
  remote_ok: boolean;
  onsite_ok: boolean;
  job_types: JobType[];
  min_stipend: number | null;
  paid_only: boolean;
  graduation_year: number | null;
  available_from: string | null;
  max_duration_months: number | null;
  mode: "review" | "auto_high_confidence";
  score_threshold: number;
  auto_submit_score: number;
  daily_cap: number;
  per_source_daily_cap: number;
  company_cooldown_days: number;
  paused: boolean;
};

export type Settings = {
  timezone: string;
  llm_provider: string;
  llm_model: string;
  llm_key_set: boolean;
  llm_server_default: string;
  llm_available: boolean;
  shared_ai_limit: number;
  shared_ai_used: number;
  shared_ai_exhausted: boolean;
  using_own_key: boolean;
  smtp_host: string;
  smtp_port: number;
  smtp_username: string;
  smtp_password_set: boolean;
  smtp_starttls: boolean;
  smtp_from_name: string;
  smtp_verified: boolean;
  imap_enabled: boolean;
  imap_host: string;
  imap_port: number;
  imap_checked_at: string | null;
  imap_error: string;
  digest_enabled: boolean;
  alerts_enabled: boolean;
  alerts_email: boolean;
  telegram_available: boolean;
  telegram_connected: boolean;
  picks_enabled: boolean;
  picks_hour: number;
};

export type OutcomeBucket = {
  key: string;
  label: string;
  sent: number;
  replied: number;
  positive: number;
  rate: number | null;
};

export type OutcomesData = {
  tracking: boolean;
  min_for_rate: number;
  total: OutcomeBucket;
  channels: OutcomeBucket[];
  quality: OutcomeBucket[];
  why_now: OutcomeBucket[];
  weeks: { week: string; sent: number; replied: number }[];
  median_reply_days: number | null;
  bounced: number;
};

export type PrepNewsItem = {
  title: string;
  url: string;
  kind: string;
  source: string;
  published_at: string;
};

export type PrepStory = {
  title: string;
  points: string[];
  skills: string[];
  hint: string;
};

export type PrepQuestion = {
  question: string;
  hint: string;
};

export type PrepPack = {
  company: string;
  role: string;
  job_url: string;
  news: PrepNewsItem[];
  open_roles: number;
  coverage: number | null;
  matched: string[];
  missing: string[];
  stories: PrepStory[];
  questions: PrepQuestion[];
  ask_them: string[];
  /** The student's least-practised core topics, when they linked a coding profile. */
  coding_topics: { key: string; label: string; solved: number; links: { label: string; url: string }[] }[];
};

export type Message = { message: string };

export type AlsoOn = { source: string; url: string };

export type Job = {
  id: string;
  source: string;
  url: string;
  apply_url: string;
  apply_kind: "email" | "ats_form" | "portal" | "external";
  company: string;
  role: string;
  location: string;
  workplace: "remote" | "hybrid" | "onsite" | "unknown";
  job_type: JobType;
  stipend_text: string;
  stipend_min: number | null;
  stipend_max: number | null;
  duration_months: number | null;
  skills: string[];
  posted_at: string | null;
  deadline: string | null;
  first_seen: string;
  status: string;
  flags: string[];
  also_on: AlsoOn[];
  effort: Effort;
  /** Why the company is probably hiring now, if there's a recent public sign. */
  signal?: Signal | null;
};

/** A funding round in the news, or a post in Hacker News' "Who is hiring?" thread. */
export type Signal = {
  kind: "funding" | "hiring";
  title: string;
  url: string;
  source: string;
  amount: string;
  published_at: string;
};

export type Effort =
  | "email"
  | "no_account"
  | "internshala_account"
  | "portal_account"
  | "company_account"
  | "unknown";

export type JobDetail = Job & { description: string };

export type JobPage = {
  items: Job[];
  total: number;
  page: number;
  page_size: number;
  /** When you last opened the Jobs page, and how many open jobs appeared since. */
  seen_at: string | null;
  new_count: number;
};

export type WatchFilters = {
  job_type?: string;
  workplace?: string;
  paid_only?: boolean;
  min_stipend?: number | null;
};

/** A company you follow or a search you saved. New jobs that fit one are sent to you at once. */
export type Watch = {
  id: string;
  label: string;
  company: string;
  query: string;
  filters: WatchFilters;
  created_at: string;
  open_jobs: number;
  new_jobs: number;
  /** Months the company posted internships ("2026-08"), and the month(s) it usually does. */
  history: string[];
  usually_opens: string;
  signal?: Signal | null;
};

export type Source = {
  name: string;
  display_name: string;
  homepage: string;
  apply_capability: string;
  uses_boards: boolean;
  terms_note: string;
  enabled: boolean;
  last_run_at: string | null;
  last_success_at: string | null;
  paused_until: string | null;
  last_error: string;
  open_jobs: number;
  last_run: { status: string; found: number; new: number; duplicates: number; closed: number } | null;
};

export type CompanyBoard = {
  id: string;
  provider: "greenhouse" | "lever" | "ashby" | "smartrecruiters" | "recruitee" | "workable" | "breezy";
  token: string;
  company: string;
  enabled: boolean;
  job_count: number;
  last_error: string;
};

/** A company students asked FindIntern to track (admins only). */
export type Suggestion = {
  id: string;
  company: string;
  url: string;
  status: "new" | "added" | "dismissed";
  votes: number;
  tracked: boolean;
  /** "discovered": FindIntern found the board itself, in a listing's links. */
  origin: "student" | "discovered";
  provider: string;
  token: string;
  job_count: number;
  india_count: number;
  student_count: number;
  checked_at: string | null;
  check_error: string;
  created_at: string;
};

export type MatchReasons = {
  summary?: string;
  strengths?: string[];
  gaps?: string[];
  matched_skills?: string[];
  warnings?: string[];
  eligibility?: { status: "yes" | "no" | "unknown"; notes: string[] };
};

export type Match = {
  id: string;
  score: number;
  keyword_score: number;
  method: string;
  reasons: MatchReasons;
  decision: "new" | "shortlisted" | "dismissed";
  feedback: "" | "useful" | "not_useful";
  resume_id: string | null;
  resume_label: string | null;
  has_tailored: boolean;
  application_id: string | null;
  application_status: string | null;
  updated_at: string;
  job: Job;
};

export type MatchPage = { items: Match[]; total: number; page: number; page_size: number };

export type MatchStatus = {
  last_run: {
    started_at: string;
    finished_at: string | null;
    considered: number;
    passed: number;
    llm_scored: number;
    filtered: Record<string, number>;
    error: string;
  } | null;
  reasons: Record<string, string>;
  counts: Record<string, number>;
  facts_confirmed: boolean;
  llm_available: boolean;
  shared_ai_exhausted: boolean;
  using_own_key: boolean;
};

export type TailoredBullet = { source_id: string; text: string };
export type TailoredItem = { source_id: string; bullets: TailoredBullet[] };
export type GuardIssue = { where: string; problem: string; action: string };

export type AtsReport = {
  score: number;
  keyword_score: number | null;
  title_score: number;
  matched: string[];
  missing: string[];
  added: string[];
  checks: { label: string; ok: boolean; tip: string }[];
};

export type Tailored = {
  id: string;
  method: string;
  content: {
    summary: string;
    skills: string[];
    experience: TailoredItem[];
    projects: TailoredItem[];
    education_ids: string[];
    achievement_ids: string[];
    certification_ids: string[];
  };
  cover_letter: string;
  issues: GuardIssue[];
  ats: AtsReport | null;
  pdf_ready: boolean;
  stale: boolean;
  updated_at: string;
};

export type ApplicationStatus =
  | "preparing"
  | "ready" | "queued" | "submitting" | "submitted" | "replied" | "needs_action" | "skipped" | "failed" | "withdrawn";

export type ApplicationResult = "" | "interview" | "offer" | "accepted" | "rejected";

export type Application = {
  id: string;
  status: ApplicationStatus;
  result: ApplicationResult;
  result_at: string | null;
  channel: "email" | "form" | "handoff";
  auto: boolean;
  to_address: string;
  subject: string;
  body: string;
  action_reason: string;
  scheduled_at: string | null;
  submitted_at: string | null;
  replied_at?: string | null;
  reply_kind?: string;
  error: string;
  created_at: string;
  updated_at: string;
  match_id: string | null;
  job: Job;
  form_url: string;
  form_plan: FormItem[];
  student_submits: boolean;
  has_screenshot: boolean;
  warnings: string[];
};

export type FormItem = {
  key: string;
  kind: string;
  label: string;
  required: boolean;
  options: string[];
  value: string;
  source: "" | "profile" | "saved" | "default" | "ai" | "resume" | "cover_letter" | "student";
  status: "filled" | "review" | "needs_answer" | "skipped";
  note: string;
};

export type SavedAnswer = { id: string; question: string; answer: string; updated_at: string };

export type ApplicationEvent = { at: string; from_status: string; to_status: string; actor: string; note: string };
export type ApplicationDetail = Application & { events: ApplicationEvent[] };
export type ApplicationPage = { items: Application[]; total: number; counts: Record<string, number> };

export type ReviewFeatureArea = "overall" | "matching" | "tailoring" | "outreach" | "applying" | "prep";
export type ReviewOutcomeTag = "" | "Got replies" | "Landed interview" | "Landed offer" | "Saved hours" | "Still looking";

export type PlatformReview = {
  id: string;
  author_name: string;
  author_role: string;
  rating: number;
  helpful: boolean;
  feature_area: ReviewFeatureArea;
  outcome_tag: ReviewOutcomeTag;
  title: string;
  comment: string;
  helpful_votes: number;
  viewer_voted: boolean;
  is_mine: boolean;
  created_at: string;
  updated_at: string;
};

export type ReviewSummary = {
  /** Every review. */
  total: number;
  /** Reviews that pass the filters, for paging. */
  matching: number;
  average_rating: number;
  helpful_percent: number;
  counts_by_rating: Record<string, number>;
  mine: PlatformReview | null;
  items: PlatformReview[];
  page: number;
  page_size: number;
};

export type SupportKind = "github_star" | "shared" | "contributed" | "tip";
export type SupportChannel = "" | "github_sponsors" | "razorpay" | "buymeacoffee" | "stripe";
export type SupportPurpose = "" | "general" | "hosting" | "ai_credits" | "domain";
export type SupportMilestone =
  | ""
  | "Landed internship"
  | "Landed full-time job"
  | "Got interviews"
  | "Saved hours";

export type SupportAction = {
  id: string;
  supporter_name: string;
  kind: SupportKind;
  channel: SupportChannel;
  purpose: SupportPurpose;
  amount_inr: number | null;
  milestone: SupportMilestone;
  note: string;
  is_mine: boolean;
  created_at: string;
};

export type SupportSummary = {
  channels: {
    github_sponsors_url: string;
    razorpay_url: string;
    buymeacoffee_url: string;
    stripe_url: string;
    message: string;
  };
  counts: {
    total_supporters: number;
    stars_logged: number;
    shares_logged: number;
    tips_logged: number;
  };
  my_kinds: SupportKind[];
  wall: SupportAction[];
};

export type FeedbackTopic =
  | "too_few_jobs"
  | "no_replies"
  | "matches_off"
  | "stale_listings"
  | "slow_or_confusing"
  | "something_else";

export type FeedbackSummary = {
  counts: Partial<Record<FeedbackTopic, number>>;
  items: { id: string; topic: FeedbackTopic; note: string; page: string; email: string | null; created_at: string }[];
};
