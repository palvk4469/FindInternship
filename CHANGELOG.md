# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- The landing page, README and page descriptions no longer say "autopilot" or "without the copy-paste". They promise what's true: the right internships, a clear note of how much work each is to apply for, and a minute or two to apply, with a plain answer about accounts on company sites.

### Added
- Hiring contacts: Hiring now shows, for each company, the hiring emails it published itself (a job listing's apply address, or its own Hacker News hiring post), each linking to where it was published, plus a LinkedIn people search for the student to open themselves. Students can save contacts they found, visible only to them. Addresses are never guessed or probed. Anyone can remove theirs at /contacts/optout (confirmed by email), and it's never shown or added again. Public contacts not seen for a year are deleted.
- Hiring now: companies that just raised money (startup funding headlines from Inc42, YourStory and TechCrunch's public feeds) or posted in Hacker News' monthly "Who is hiring?" thread (internships, junior roles, India or remote worldwide), checked every two hours. Companies with internships open come first; students can follow one or ask for it to be tracked. Jobs, the public list and Following show a "Raised $20 Mn · 3 days ago" badge linking to the source. Only headlines and links are kept, for 180 days. `SIGNALS=false` turns it off.
- "See which internships fit you" at /try: drop a resume or your LinkedIn "Save to PDF" export (or paste the text) and see the open internships that fit, each with why, what's missing and whether you meet the criteria, plus tips to strengthen the profile. No signup, no AI and nothing stored on the server. After signing up, onboarding offers to bring that profile in, still unconfirmed. FindIntern never opens linkedin.com.
- A public, read-only list of open jobs at /internships (newest first, search and filters, duplicates merged, risky listings flagged) with live counts, so visitors see what FindIntern finds before signing up. `PUBLIC_JOBS=false` turns it off. It isn't offered to search engines, since the listings come from other sites.
- When things open: the Programs page shows a 12-month calendar of when applications usually open, and signed-in students can turn on a reminder a week before (email, and Telegram if connected). Two programs open to students in India were added from their official sites, the Science Academies Summer Research Fellowship and Mitacs Globalink, and Google Summer of Code now has its March application month.
- Company hiring history: FindIntern records how many internships each company posts per month, kept even after old jobs are deleted. Followed companies show when they posted, and "usually posts internships in August" once the same month repeats across two years. Existing internships seed the history.
- SmartRecruiters and Recruitee company boards through their public APIs. SmartRecruiters keeps internships and entry-level roles only, and reads descriptions just for new postings. 16 more company boards with jobs in India (Paytm, Freshworks, Experian, Bosch, MongoDB, Okta, Zscaler, Tower Research, OpenAI and others). `discover-boards` tries the new providers too.
- Students can suggest companies to track from the Following page; admins see them on Sources, most requested first, with any careers link given.
- Instant job alerts: follow a company from any job, or save a search, and FindIntern tells you as soon as it finds a new job that fits, along with strong new matches. Alerts are grouped, at most one every 30 minutes and 6 a day, never repeat a job, and can be turned off in Settings. A new Following page lists what you follow.
- Optional Telegram alerts: set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_BOT_USERNAME`, and students connect their account from Settings with one tap. The worker polls the bot, so no public webhook is needed. Sending /stop disconnects.
- "New since your last visit": the Jobs page marks jobs found since you last looked and can show only those, and the Dashboard says how many there are. The Jobs page can also list one company's jobs.
- Company career boards (Greenhouse, Lever, Ashby) are checked every hour instead of every six, and new jobs are matched and alerted straight after a check instead of at the next hourly match.
- A public "Is this offer real?" checker: paste an offer or message to see scam red flags. No login, no links opened, nothing stored.
- A public resume-versus-job report: paste a job description and a resume to see which technologies the resume shows. It never suggests adding skills you don't have.
- Career paths (backend, full stack, data/ML) with checked resource links, a project per step, and how often each skill appears in the internships FindIntern tracks.
- A public list of paid student programs (GSoC, Outreachy, MLH Fellowship, LFX Mentorship) with only what each program's own site states. Programs opening soon are mentioned in the digest.
- Matches say whether you meet a listing's CGPA, branch and batch requirements (yes, no or not stated). CGPA and branch only warn; a bad parse never hides a job.
- Eight more India-based company boards, and `python -m app.cli discover-boards <tokens.txt>` to find more.
- Usage numbers for admins (System page): students active in the last 7 days, students who applied, median hours from sign-up to first application, and answers to a new "Is this a good match for you?" question on every match. Activity is recorded at most twice a day.
- Every job shows how much work applying is, from its apply link: apply by email, no account needed, uses your Internshala account, or may need an account on the company site. Easy ones come first when scores are close.
- Matches scored by keywords alone use a lower cut-off (70% of your threshold), so real internships like a 51 are no longer hidden. "Software Engineering" now matches "Software Engineer" and "Developer" in role titles, and existing matches are scored again once.
- Uploading a resume now fills in contact details, facts and job preferences (suggested roles, keywords, graduation year), and only blank fields. Without an AI key, FindIntern reads education, experience, projects, achievements and certifications from the resume's sections. Adding a key later re-reads it automatically. Onboarding starts with the resume.
- When a server's shared AI key runs out of quota, students are told to add their own key, on resume reading and the Matches page, and matching stops retrying.
- OpenRouter as an AI provider, only using hosts that don't store or train on requests. `SHARED_AI_MATCHING=false` keeps a small shared quota for resume reading, tailoring and form answers.
- Hosting for other people on a small server: `MAX_USERS`, `OPERATOR_CONTACT`, `docker-compose.small.yml` for 1 GB of memory, `scripts/deploy.sh`, `scripts/backup.sh` and an Azure for Students guide.
- Landing page explaining the product before sign-up, a privacy page, 404 and error pages, page metadata, robots rules and an app icon. Logged-in visitors go straight to the dashboard.
- `scripts/init-env.sh` creates `.env` with random secrets. `ADMIN_EMAIL` decides who the admin is.
- Hardening: Redis-backed rate limits, request-size limit, security headers (API and web), request IDs and optional JSON logs, readiness endpoint, worker heartbeat and an admin System page, daily data-retention cleanup, closed or college-domain-only sign-ups, an automated cross-user isolation test over every endpoint, dependency audits in CI and Dependabot.
- Production deployment: `docker-compose.prod.yml` with Caddy (automatic HTTPS), nothing but 80/443 exposed, production settings.
- Browser extension (Chrome/Edge/Brave): fills FindIntern's prepared answers and tailored resume into the application form you have open, highlights what you still need to answer, and records the application when you've submitted. It never presses Submit. Uses revocable personal access tokens (Settings → Browser extension).
- Application forms (Greenhouse, Lever, Ashby): a headless browser reads every question (labels, required fields, dropdown/radio/checkbox options) and prepares answers from the profile, remembered answers, safe defaults ("Prefer not to say" on demographic questions) and, for the rest, AI drafts from confirmed facts that are always marked for review. Consent, sponsorship and referral questions are only ever answered by the student. Answers the student types are remembered for later forms (manage them in Settings).
- Forms with bot protection (CAPTCHA, Turnstile), which in practice is most ATS forms, are never submitted automatically: the student gets an application kit with every answer and copy buttons. Forms without protection can be submitted for the student after review, with confirmation detection, a screenshot, and the same crash safety and caps as email. A form that changed or rejected the submission goes back to the student and is never resubmitted on its own.
- The form browser only opens allow-listed ATS hosts that resolve to public addresses.
- Applying: one application per job across all sites (database constraint plus a duplicate-group check), with a full status history. Email applications go from the student's own mailbox with the tailored PDF attached, after the student approves them (review mode) or automatically for strong AI-scored matches (auto mode).
- Send safety: re-checks before every email (listing still open, not paused, daily and per-site caps, company cooldown, working email settings), 75–180 s random spacing, and `submitting` saved before sending so a crash is never re-sent blindly. Rejected passwords pause sending and alert the student; connection errors retry up to 3 times.
- Hand-offs for jobs applied on their own site: an email with the tailored resume, cover letter and apply link, plus "I applied" / "Skip" links that open a confirmation page (safe from email link scanners).
- Applications page (Needs you / Sending / Applied / Closed), an Apply flow on matches with an editable email, and a daily digest at 8 am local time (can be turned off).
- Matching: hard filters with reasons (job type, city/country, remote-region limits, pay, excluded companies/keywords, graduation batch, duration, years of experience, risky listings), a keyword score for every job, and an AI assessment (score, strengths, gaps, eligibility, best resume) for the most promising ones, with a daily cap. Matches refresh hourly and whenever preferences or confirmed facts change.
- Tailoring: per-job resume and cover letter built only from confirmed facts. A guard reverts invented numbers, tools and skills, unknown entries and unsupported cover-letter claims, and lists every change it made. Works without an AI key (relevance ordering and a template letter).
- ATS-friendly PDF resumes (single column, real text, no kerning splits), editable cover letters, shortlist / dismiss, and a Matches page that explains why jobs were left out.
- Job aggregation from Greenhouse, Lever and Ashby public board APIs (17 starter company boards), Careerlift and Internshala public listing pages. Polite fetching: honest User-Agent, robots.txt with wildcard support, per-host spacing, backoff, and automatic pausing when a site blocks us.
- Normalization of stipends (₹/month, ranges, LPA, unpaid), job type, workplace and city; stipends stated only in descriptions are detected.
- Cross-site duplicate detection (same apply link, same company/role/city, or fuzzy role match) with root promotion when the original closes; reposts are caught too.
- Scam and quality flags: fees, commission-only, network marketing, chat-app-only applications, personal recruiter emails, unpaid, implausible pay.
- Jobs page with search and filters, Sources page with status, "check now" and company board management (admin only). The first verified account is the admin.
- `python -m app.cli harvest <source>|all` for contributors.
- Accounts: sign-up with emailed 6-digit codes (10-minute expiry, 5 attempts, resend throttling), login with lockout, password reset and change, log out everywhere. Responses never reveal whether an email is registered.
- Onboarding: details, resume upload (PDF validation, duplicate and scanned-PDF detection), fact extraction (AI or offline fallback), merging facts from several resumes, a facts editor with explicit confirmation, and job preferences.
- Settings: personal SMTP mailer with a test email and actionable error messages, pluggable AI provider (Gemini, OpenAI, Anthropic, Groq, Ollama) with a connection test. Secrets are encrypted at rest.
- Account data export and permanent deletion.
- Project foundation: FastAPI backend, Next.js web app, arq worker, Docker Compose stack (Postgres, Redis, Mailpit), CI and contributor docs.

### Security
- Blocked SSRF through student SMTP settings, redirects in the job fetcher, and sub-resources in the form browser. Mail passwords must travel over TLS in production.
- Links from listings are limited to safe schemes, email headers are cleaned, and job text is marked untrusted in AI prompts. Auto mode leaves personal recruiter addresses for review.
- Stricter production checks and container settings, a full Content-Security-Policy, narrower cross-origin rules, no OpenAPI schema in production, an open-redirect fix on login, pinned Python dependencies, and rate limits on password change and account deletion.

### Fixed
- Very large company boards that take more than one run to read now show their job count on the Sources page.
- Dates like "2026-12-03 13:26:40 UTC" are read correctly.
- Re-running a harvest, match refresh or form read within an hour silently did nothing (the job queue kept finished job ids). A form whose read was interrupted no longer stays "preparing" forever.
- PDF work no longer blocks other API requests. Account export now includes applications, matches, remembered answers and tokens.
