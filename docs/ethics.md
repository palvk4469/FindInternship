# Ethics & platform rules

FindIntern helps students apply faster. It must never make them look bad in front of recruiters, or get their accounts banned. These rules are enforced in code and are required for every contribution.

1. **Review first.** New users start in review mode: nothing is submitted until the student has seen a dry-run preview. Auto-submit is opt-in per platform and only for high-confidence matches.
2. **No invented facts.** Resume and cover-letter tailoring may reorder, select and rephrase only facts the student has confirmed in their profile. A guard rejects new skills, companies, titles, dates or grades. Screening answers that can't be derived from profile facts go to the student instead of being guessed.
3. **No evasion.** We do not solve CAPTCHAs, spoof browser fingerprints, use "stealth" plugins, rotate proxies, or bypass firewalls and paywalls. A blocked request becomes a "needs your action" hand-off.
4. **Logged-in actions use the student's own session**, from their own browser window on their own machine. We never ask for or store portal passwords; only session cookies the student creates by logging in themselves, encrypted at rest.
5. **Be polite.** Per-host rate limits, random delays between submissions (75–180 s by default) and daily caps (20/day by default).
6. **Never twice.** One application per job per student, across all platforms and channels (email and form).
7. **Prefer official channels.** Public APIs (Greenhouse, Lever, Ashby, SmartRecruiters, Recruitee, …) come before public listing pages, which come before anything behind a login.
8. **Respect terms of service.** Sources declare whether a platform allows automated applying. If it doesn't, FindIntern only lists and prepares; the student submits.

## How sending works

- **Review mode (default):** nothing is sent until the student presses *Send* on a prepared email they can edit.
- **Auto mode (opt-in):** only matches the AI scored at or above the student's auto-apply score are acted on. Email applications are queued; anything else becomes a hand-off. At most 10 automatic hand-offs per day.
- Every send re-checks the caps (20/day and 10 per site by default), the company cooldown and that the listing is still open. Emails are spaced 75–180 s apart.
- **Application forms:** FindIntern reads Greenhouse, Lever and Ashby forms and prepares every answer. When a form has bot protection (most do; checked on live forms 2026-11-03), the student submits it, because clicking past a CAPTCHA, even an invisible one, would be evading it. Forms without protection may be submitted for the student, only after they review the answers (or in auto mode, only when every answer came from their own profile or earlier answers).
- Demographic questions are never guessed ("Prefer not to say" if offered, otherwise left blank or asked). Consent, sponsorship, referral and background questions are answered only by the student.
- Logged-in portals (Internshala, Naukri, LinkedIn) are never automated.
- **LinkedIn profiles** come only from the student: the PDF they save with LinkedIn's own "Save to PDF", or text they paste. A LinkedIn URL is kept as a link and never fetched.

## Outreach emails

- **The student sends, one at a time.** A draft is never sent until the student presses Send, from their own mailbox. No bulk sends, no sequences to lists.
- **Honest drafts.** Drafts use only confirmed facts. Sentences claiming skills or numbers the facts don't support, or company facts (funding, launches, customers) that the job listing or news headline doesn't state, are removed; if too much is removed, a plain template is used.
- **Limits.** Outreach shares the daily email limit with applications, with at most 10 outreach emails a day, one active email per company, and the same 75–180 s spacing. Addresses whose owners opted out are refused.

- **Follow-ups.** At most two per email, in the same thread, on day 4 and day 10, each waiting for the student's approval unless they turn on auto-send for that one email. A reply, a bounce or closing the email stops them.

## Reply tracking

- **Off by default, and read-only.** The student turns it on in Settings. The inbox is opened with IMAP `EXAMINE` (read-only), so nothing is marked read, moved or deleted.
- **Only our threads.** Message headers from the last few days are compared with the Message-IDs of emails FindIntern sent. Other mail is never opened: only a reply or bounce to one of our emails has the first few KB of its text read, to tell the kind of reply.
- **Nothing kept but the outcome.** Only the kind (interested, neutral, not now, auto-reply, bounce) and the time are stored. Never the sender's text.
- **A failed sign-in turns tracking off** and shows why, instead of retrying with the password.

## Chat co-pilot

- **Buttons do what the web does, no more.** "Draft email" only writes a draft. "Send" runs the same checks (daily limits, opt-outs, quality score, verified mailbox) as the web button. Nothing is sent from a picks message without a second, explicit press on the draft itself.
- **Only the owner.** Buttons and commands work only in the private chat linked to the account, and only on that student's own matches and emails.

## Contact data

FindIntern helps students reach the people who hire, so it handles some personal data about people who aren't its users. Rules, in line with India's DPDP Act (purpose limitation, data minimisation, the right to erasure):

- **Published only.** An address is shown only if the company published it for hiring: a job listing's apply email or description, or its own post in Hacker News' "Who is hiring?" thread. Each one links to where it was published.
- **Never guessed or probed.** No name-pattern guessing (first.last@…), no SMTP "verification", no enrichment services, nothing from LinkedIn.
- **Minimal.** Only the address, the company and the source link. Names and titles are stored only when a student adds a contact themselves, and those stay private to that student.
- **Erasure.** Anyone can remove their address at `/contacts/optout` (confirmed by a link sent to that address). Only a hash is kept so it is never re-added, and students can't add it back.
- **Retention.** Public contacts not seen again in a listing or post for a year are deleted.
- **Use.** Students see contacts to write to them themselves, one at a time, from their own mailbox. FindIntern never sends bulk mail to them.

## Sources and their terms (checked 2026-11-03)

| Source | Access | What FindIntern does |
| --- | --- | --- |
| Greenhouse, Lever, Ashby | Official public board APIs | Lists jobs; prepares applications |
| SmartRecruiters (checked 2026-12-06) | Official public Posting API, made for showing jobs on other sites | Lists internships and entry-level roles; reads a description only for new postings |
| Workable (checked 2026-12-07) | Public jobs widget API (`apply.workable.com/api/v1/widget/accounts/<account>`) that Workable offers for showing a company's jobs on other sites; robots.txt allows everything | Lists jobs with their descriptions, one request per company |
| Breezy HR (checked 2026-12-07) | Public careers feed (`<company>.breezy.hr/json`) for listing jobs on other sites; robots.txt allows it | Lists jobs; reads a job page only for new postings |
| AICTE National Internship Portal (checked 2026-12-07) | Not included: listings load from `/api/`, which robots.txt disallows | none |
| Adzuna (checked 2026-12-07) | Not included: robots.txt on the API host disallows everything | none |
| Recruitee (checked 2026-12-06) | Public Careers Site API that companies' own career pages use | Lists jobs; the recruiting mailbox address in the response is not stored |
| Careerlift | Paused 2026-12-07: its terms of use don't allow reusing its listings, even though robots.txt allows the pages | none. The source is off by default and its listings were closed; an admin can turn it on again only with Careerlift's permission |
| Internshala | Public category pages; robots.txt disallows detail, search and query URLs, which FindIntern never fetches | Lists jobs; the student applies with their own account |
| Remotive | Not included: its API terms forbid showing its jobs behind a sign-up | none |
| Funding news: Inc42, YourStory, TechCrunch startups (checked 2026-12-06) | Public RSS feeds; robots.txt allows them; content signals permit search and reference use and forbid AI training | Every two hours, keeps only the headline, link and date of startup funding stories, as a hiring signal. No article text, no AI |
| Hacker News "Who is hiring?" (checked 2026-12-06) | Public HN Search API (Algolia): one request for the month's thread | Keeps posts that mention interns or junior roles, India, or remote work open worldwide, linking back to the post. Posters publish these to be contacted about jobs |
| Codeforces (checked 2026-12-06) | Official public API (codeforces.com/apiHelp); robots.txt allows all | For students who link a handle: rating, contests and solved problems, at most once a day, one call every 2 seconds |
| AtCoder (checked 2026-12-06) | Public profile pages; robots.txt disallows `/users/*/history/`, which FindIntern never fetches | For students who link a username: rating, rated matches and affiliation (to prove the account), at most once a day |
| AtCoder Problems (checked 2026-12-06) | Community API (kenkoooo.com) that asks for a second or more between requests | Solved problems for linked usernames, read incrementally |
| LeetCode (checked 2026-12-06) | No public API; robots.txt disallows `/graphql` | By default never fetched by the server: the student's extension reads their own stats with their own sign-in. A self-hoster may turn on `LEETCODE_SERVER_SYNC`, off by default, to read public profiles daily anyway |
| Google careers (checked 2026-12-08) | Not included: no documented jobs API; robots.txt disallows the paged results and candidate-prep paths, and Google's terms bar automated access against those instructions | none. Its hiring and interview-tips pages are linked from the "How they hire" guide |
| Meta careers (checked 2026-12-08) | Not included: robots.txt says collecting data from Facebook by automated means is prohibited | none. The guide quotes its public hiring-process page with a link |
| Amazon jobs (checked 2026-12-08) | Not included: its conditions of use forbid collecting or using its job postings and data mining | none. The guide quotes its public hiring-process pages with links |
| Apple, Microsoft and Netflix careers (checked 2026-12-08) | Not included: no documented jobs API; Apple's site terms bar page-scraping, robots and spiders, and the others publish no terms that allow reuse | none. The guide links their careers pages, and quotes Microsoft's public hiring page |
| Lists of companies hiring (checked 2026-12-08) | A public list of remote-hiring companies, used once to find careers pages | Only company names and board links are taken; jobs come from each company's own public board API, as for any other board. The list's own descriptions are not copied |
| Company hiring guides (`backend/app/content/companies.json`, checked 2026-12-08) | Each company's own public careers and interview-prep pages, read once by hand | Short paraphrases of the rounds, what each company says it looks for, and its own prep links, with the source and date. Not fetched by the server |
| Workday | Not included: its careers API isn't documented for reuse, and on 2026-12-06 it began answering FindIntern's honest User-Agent with an error page after a few requests. A refusal is a stop, not something to work around (re-checked 2026-12-06: most career sites still answer 429). Board discovery recognises Workday links only to say they aren't supported | none |
