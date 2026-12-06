"""Developer commands: `harvest <source>|all` and `discover-boards <tokens.txt>`."""

import asyncio
import re
import sys
from pathlib import Path

from app.db import SessionLocal
from app.services.harvest import run_source
from app.sources import SOURCES
from app.sources.boards import board_jobs
from app.sources.fetch import HttpFetcher, SourceError

PROVIDERS = ("greenhouse", "lever", "ashby", "smartrecruiters", "recruitee")
_INDIA = re.compile(
    r"india|bengaluru|bangalore|mumbai|delhi|gurgaon|gurugram|noida|pune|hyderabad|chennai|"
    r"kolkata|ahmedabad|jaipur|kochi|indore|chandigarh|remote - in\b",
    re.I,
)
_STUDENT = re.compile(r"\b(intern|internship|trainee|apprentice|graduate|new grad|fresher)\b", re.I)


async def _harvest(names: list[str]) -> None:
    for name in names:
        async with SessionLocal() as session:
            run = await run_source(session, name)
        print(
            f"{name:12} {run.status:8} found={run.found} new={run.new} updated={run.updated} "
            f"duplicates={run.duplicates} closed={run.closed} {run.error[:200]}"
        )


async def _discover(path: str) -> None:
    """Try candidate company boards and report what each lists, so good ones can be added.
    Lines are `provider:token` or just `token` (tried on every provider)."""
    lines = [ln.strip() for ln in (await asyncio.to_thread(Path(path).read_text)).splitlines()]
    pairs: list[tuple[str, str]] = []
    for line in filter(lambda ln: ln and not ln.startswith("#"), lines):
        if ":" in line:
            provider, _, token = line.partition(":")
            pairs.append((provider.strip(), token.strip()))
        else:
            pairs += [(provider, line) for provider in PROVIDERS]
    print(f"{'provider':11}{'token':34}{'jobs':>6}{'india':>7}{'student':>9}{'india+student':>15}")
    async with HttpFetcher(max_retries=0) as fetcher:
        for provider, token in pairs:
            source = SOURCES[provider]
            try:
                data = await fetcher.get_json(source.board_url(token))  # type: ignore[attr-defined]
            except SourceError:
                continue  # no such board on this provider
            rows = [
                (str(j.get("title") or j.get("text") or j.get("name") or ""),
                 str(j.get("location") or j.get("categories") or ""))
                for j in board_jobs(data) if isinstance(j, dict)
            ]  # fmt: skip
            if not rows and provider == "smartrecruiters":
                continue  # unknown companies return an empty list
            india = [r for r in rows if _INDIA.search(r[1])]
            student = [r for r in rows if _STUDENT.search(r[0])]
            both = [r for r in india if _STUDENT.search(r[0])]
            print(
                f"{provider:11}{token:34}{len(rows):>6}{len(india):>7}{len(student):>9}{len(both):>15}"
            )


def main() -> None:
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "discover-boards":
        asyncio.run(_discover(args[1]))
        return
    if len(args) != 2 or args[0] != "harvest" or (args[1] != "all" and args[1] not in SOURCES):
        print(f"usage: python -m app.cli harvest <{'|'.join(SOURCES)}|all>")
        raise SystemExit(2)
    asyncio.run(_harvest(list(SOURCES) if args[1] == "all" else [args[1]]))


if __name__ == "__main__":
    main()
