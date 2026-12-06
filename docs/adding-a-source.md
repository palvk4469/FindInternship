# Adding a job source

A source is one module in `backend/app/sources/` that turns a job platform into `RawJob` records. FindIntern then normalizes them (stipend, job type, city…), stores them, links duplicates across sites, and closes listings that disappear.

## 1. Pick the most official access path

1. **Public API** meant for redistribution (Greenhouse, Lever, Ashby, SmartRecruiters, Recruitee). For a company-board provider, set `uses_boards = True`, give it a `board_url(token)`, add it to `BoardIn.provider`, and use `iter_boards` (one request per board) or, for paged APIs, your own loop like `smartrecruiters.py`.
2. **Public listing pages** that robots.txt allows, preferring structured data (`application/ld+json` `JobPosting`, embedded framework payloads) over CSS selectors.
3. Never pages behind a login, and never anything robots.txt or the site's terms forbid. Read the terms: Remotive, for example, forbids showing its jobs behind a sign-up, so FindIntern doesn't include it.

## 2. Implement the plugin

```python
from collections.abc import AsyncIterator
from datetime import timedelta

from app.sources.base import HarvestContext, RawJob, Source


class ExampleBoard(Source):
    name = "example"                      # stable id stored on every job
    display_name = "Example Jobs"
    homepage = "https://example.com"
    apply_capability = "prepare"          # list_only | prepare | auto (only if terms allow)
    complete_listing = False              # True only if each run sees *every* open job
    run_every = timedelta(hours=12)
    min_interval = 5.0                    # seconds between requests to the site
    terms_note = "Public listing pages, allowed by robots.txt."

    async def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]:
        html = await ctx.fetcher.get_html("https://example.com/internships/")  # robots.txt enforced
        for card in parse_cards(html):
            yield RawJob(external_id=card.id, url=card.url, company=card.company, role=card.title,
                         location=card.city, stipend_text=card.stipend)
```

Then register it in `SOURCES` in `backend/app/sources/__init__.py`.

Guidelines:

- Use `ctx.fetcher` for every request. It sets the User-Agent, rate-limits per host, retries 429/5xx, enforces robots.txt (`get_html`) and raises `BlockedError` on 403s or bot challenges. **Don't catch `BlockedError` to try another way.**
- Fill only what the site states. Leave `job_type`, `workplace` and the stipend numbers empty to let the normalizer infer them from text.
- If listing pages are cheap and detail pages are expensive, skip details for ids in `ctx.known_ids` and yield `RawJob(..., touch_only=True)` instead (see `careerlift.py`).
- Raise `SourceError` when a page parses to zero jobs. It usually means the layout changed, and the run should be marked failed rather than closing every job.

## 3. Test it offline

Save small, **anonymized** samples of real responses to `backend/tests/fixtures/<source>/`: trim descriptions, and replace recruiter emails and personal names. Then add parser tests (see `tests/test_sources.py`). `tests/sources_helpers.py` serves fixtures through a mock transport, so harvest tests never touch the network.

Try it live (politely) against your dev database:

```bash
cd backend && python -m app.cli harvest example
```

## 4. Document it

Describe the access method, rate limit and terms in the module docstring and in `terms_note`; it's shown to users on the Sources page.
