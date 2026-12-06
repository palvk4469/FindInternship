# Architecture

```
┌──────────┐  /api/*   ┌──────────┐        ┌──────────┐
│   web    │ ────────▶ │   api    │ ─────▶ │ Postgres │
│ Next.js  │ (rewrite) │ FastAPI  │        └──────────┘
└──────────┘           └────┬─────┘              ▲
                            │ enqueue            │
                       ┌────▼─────┐        ┌─────┴────┐
                       │  Redis   │ ─────▶ │  worker  │ ──▶ job sites / SMTP
                       └──────────┘        │   arq    │
                                           └──────────┘
```

- **web**: Next.js App Router. The browser only talks to `/api/*` on the web origin, which Next rewrites to the API. This keeps the auth cookie first-party.
- **api**: FastAPI with async SQLAlchemy and Alembic migrations. It owns auth, profile, preferences, jobs, matches and applications.
- **worker**: arq tasks for slow or scheduled work: `harvest_source`, `match_user`, `tailor`, `apply`, `send_digest`.
- **Postgres**: every user-owned row has a `user_id`, so the same schema serves self-hosted (one user) and hosted (many users) setups.

## Pipeline

1. **Harvest**: source plugins discover listings, which are normalized into `jobs`. Duplicates across sites are linked via `canonical_key` / `duplicate_of`.
2. **Match**: hard filters (job type, location, eligibility, stipend, scam flags, already applied), then an LLM fit score with reasons and the best base resume.
3. **Tailor**: the LLM proposes a resume and cover letter as structured JSON. Each bullet cites the profile fact it comes from, and the guard rejects anything unsupported. The result is rendered to PDF.
4. **Apply**: an applier chosen by `apply_kind` (`email`, `ats_form`, `portal`) prepares an application plan, then either submits it or produces a **hand-off** (`needs_action`) for the student.
5. **Notify**: instant alerts for new jobs (`services/alerts.py`), hand-off emails, daily digest.

## Freshness and alerts

- Company board sources (official JSON APIs) run every hour; scraped listing pages every 12 hours. `harvest_due` checks hourly.
- When a harvest stores new jobs, the worker scores them for every student right away (`match_all`) instead of waiting for the next scheduled run.
- After matching, `send_alerts` collects jobs first seen in the last 24 hours that come from a followed company, fit a saved search (`watches`, same rules as the Jobs page filters), or are a match the student would see on Matches. `alert_log` keeps each job to one alert. Messages are grouped, spaced at least 30 minutes apart and capped at 6 a day, and go by email and, if connected, Telegram.
- Telegram linking uses a one-time code in a `t.me/<bot>?start=` link; the `telegram_poll` cron reads the bot's updates every minute, so no public webhook is needed.

## Hiring signals

`services/signals/` reads startup funding headlines from public RSS feeds and the monthly Hacker News "Who is hiring?" thread every two hours (`signals_due` cron). Rules in `signals/parse.py` keep a headline only when the company name can be read with confidence, and skip investor funds, results and roundups. Signals are stored in `company_signals`, one per link, and are not jobs: they're matched to jobs and followed companies by normalized company name (`latest_by_company`), and listed on Hiring now (`GET /api/signals`).

`services/outreach/` drafts and sends outreach emails. `draft.py` writes from confirmed facts (AI with a template fallback) and runs the cover-letter guard plus a check for unsupported company claims; `quality.py` scores reply-worthiness with actionable notes. Sending reuses the application email path: personal SMTP, the shared daily limit, spacing, and the commit-before-send rule (an `outreach` row stuck in `sending` goes back to draft with a "check your Sent folder" note, never re-sent). The `dispatch` cron sends due outreach after applications.

`services/contacts.py` runs after each signal check and stores hiring addresses published in open job listings and recent HN hiring posts (`company_contacts`), refreshing `last_seen_at` and deleting public contacts unseen for a year. `contact_opt_outs` keeps the SHA-256 of every removed address so it is never stored again.

## Matching and tailoring

1. **Hard filters** (`services/matching/filters.py`) remove jobs the student can't or doesn't want to take, and record a reason for each, shown as "why were the others left out?".
2. **Keyword score** (`keywords.py`) for every remaining job: role similarity (word level, with acronyms like SDE and ML expanded), coverage of the listing's technologies, and skill breadth.
3. **AI assessment** (`assess.py`) for the best keyword matches, at most 25 per run and 80 per day per student. Ineligible jobs are capped at 30.
4. **Tailoring** (`services/resume/tailor.py`): the AI returns references to fact ids plus rephrased bullets. Names, titles, dates and grades are rendered from the facts, never from AI output.
5. **Guard** (`guard.py`) reverts any bullet that adds numbers or technologies, removes skills the student doesn't have, and drops cover-letter sentences with unsupported claims. Sentences about wanting to *learn* a skill are allowed.

Known limits of the guard: it checks numbers, technologies/skills and fact references. It can't detect every invented claim in free text (for example a made-up soft skill), which is why students review the cover letter before it's sent.

## Application forms

`app/appliers/`:

- `browser.py`: headless Chromium with an SSRF guard (allow-listed ATS hosts, public addresses only, navigation pinned to those hosts).
- `extract_form.js` + `form_reader.py`: reads questions the way a person does (`<label for>`, `aria-labelledby`, group legends, nearby label elements), groups radios and checkboxes, opens React-style dropdowns to read their options, and detects bot protection and login walls.
- `answers.py`: answer sources in order of trust (profile → remembered → safe default → AI draft for review). Short identity labels only match identity rules, so "experience in *mobile*?" isn't answered with a phone number.
- `form_fill.py`: fills from the plan and submits, then classifies the result (confirmed / errors / unknown).

The worker task `analyze_application` reads the form when an application is created; the dispatcher submits approved forms.

## Browser extension

`extension/` is a Manifest V3 extension with no build step. The popup asks the FindIntern server (`/api/extension/*`, personal access token) for the kit matching the current tab's URL. Greenhouse forms embedded on company sites are matched by `gh_jid`. On request it injects `extract_form.js`, a copy of the server's reader that the tests keep identical, plus `fill.js`, which fills values the way React forms expect and attaches the tailored PDF. The student presses Submit and then "I submitted it".

## Threads, follow-ups and replies

Sent outreach keeps its Message-ID in `thread_refs`. `outreach_followups` (hourly) prepares a follow-up when `next_followup_at` passes: `ready` for the student to approve, or `queued` when auto-send is on. `dispatch` sends it with `Re:` and `In-Reply-To`/`References`, then schedules the next one (day 10) or stops after two. `mail_sync` (every 10 minutes) logs in to each opted-in inbox over IMAP (`services/mail/imap.py`, read-only), searches recent mail, and matches `In-Reply-To`/`References` (or a bounce's quoted Message-ID) against outreach and application Message-IDs. `services/replies.py` marks outreach `replied` (or `failed` on a bounce), moves applications `submitted → replied`, stops follow-ups and notifies.

## Telegram co-pilot, outcomes and prep

`daily_picks` (hourly) sends each student with Telegram connected up to 3 new matches (score ≥ 60, open, not applied to, `matches.picked_at` empty) once a day after their `picks_hour`. Messages carry inline keyboards; `telegram_poll` now also reads `callback_query` updates and passes them to `services/copilot.py`, which checks the chat is private, the presser owns it, and the match or outreach belongs to the linked student before acting. Keyboards are removed after one press. `services/outcomes.py` aggregates sent and replied counts from `outreach` and `applications` on request (nothing extra is stored). `services/prep.py` builds the prep pack on request from facts, the job (`build_report`) and `company_signals`.

WhatsApp isn't built in: the WhatsApp Business Cloud API needs a verified business account and pre-approved message templates for anything the student didn't just message about, which a self-hosted copy rarely has. A self-hoster who has one could send the same picks text through it; Telegram stays the supported chat channel.

## Application state machine

```
preparing (forms) → ready → queued → submitting → submitted → replied (reply tracking)
                       │          │
                       ├──────────┴──▶ needs_action ──▶ submitted (marked by student)
                       └──▶ skipped / failed
```

The status is written as `submitting` *before* the final click. On a crash, those rows become `needs_action` ("please verify"), never an automatic retry, so a job is never applied to twice.

## Key directories (backend)

| Path | Purpose |
| --- | --- |
| `app/api/` | HTTP routes |
| `app/models/` | SQLAlchemy models |
| `app/services/` | LLM providers, resume parsing/tailoring, matching, dedupe, mail |
| `app/sources/` | job source plugins |
| `app/appliers/` | application channels and hand-offs |
| `app/workers/` | arq tasks and cron |
