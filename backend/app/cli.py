"""Developer commands: `harvest <source>|all`, `discover-boards <file> [--save]`,
`backfill-jobs` (recompute derived job fields, such as the level, for stored jobs) and
`fill-empty-profiles [--dry-run]` (fill empty profiles from resumes already read)."""

import asyncio
import sys
from pathlib import Path

from app.db import SessionLocal
from app.services import discovery
from app.services.harvest import backfill_derived, run_source
from app.sources import SOURCES
from app.sources.fetch import HttpFetcher, SourceError


async def _harvest(names: list[str]) -> None:
    for name in names:
        async with SessionLocal() as session:
            run = await run_source(session, name)
        print(
            f"{name:12} {run.status:8} found={run.found} new={run.new} updated={run.updated} "
            f"duplicates={run.duplicates} closed={run.closed} {run.error[:200]}"
        )


async def _discover(path: str, save: bool) -> None:
    """Try candidate company boards and report what each lists, so good ones can be added.
    Lines are `provider:token`, a careers link, or just a name (tried on every provider).
    With --save, boards that list jobs go to the admin's suggestion queue."""
    lines = [ln.strip() for ln in (await asyncio.to_thread(Path(path).read_text)).splitlines()]
    pairs: list[tuple[str, str]] = []
    for line in filter(lambda ln: ln and not ln.startswith("#"), lines):
        hit = discovery.detect(line)
        if hit and hit[0] in discovery.UNSUPPORTED:
            print(f"skipped {line}: {discovery.UNSUPPORTED[hit[0]]}")
        elif hit:
            pairs.append(hit)
        elif ":" in line:
            provider, _, token = line.partition(":")
            pairs.append((provider.strip(), token.strip()))
        else:
            pairs += [(p, line) for p in discovery.PROVIDERS]
    print(f"{'provider':16}{'token':44}{'jobs':>6}{'india':>7}{'student':>9}")
    found: list[discovery.Found] = []
    async with HttpFetcher(max_retries=0, min_interval=1.5) as fetcher:
        for provider, token in pairs:
            try:
                f = await discovery.probe(fetcher, provider, token)
            except SourceError:
                continue  # no such board on this provider
            found.append(f)
            print(f"{provider:16}{token:44}{f.job_count:>6}{f.india_count:>7}{f.student_count:>9}")
    if save:
        async with SessionLocal() as session:
            n = await discovery.save_found(session, [f for f in found if f.job_count])
        print(f"Queued {n} new boards for review on the Sources page.")


async def _backfill() -> None:
    async with SessionLocal() as session:
        print(f"Updated {await backfill_derived(session)} open jobs.")


async def _fill_profiles(dry_run: bool) -> None:
    from app.services.resume.backfill import fill_empty_profiles
    from app.workers.queue import enqueue

    async with SessionLocal() as session:
        filled = await fill_empty_profiles(session, dry_run=dry_run)
    for user_id in filled:
        print(f"{'would fill' if dry_run else 'filled'}: {user_id}")
        if not dry_run:
            await enqueue("match_user", str(user_id))
    print(f"{len(filled)} profiles{' (dry run, nothing changed)' if dry_run else ''}.")


def main() -> None:
    args = sys.argv[1:]
    if args and args[0] == "fill-empty-profiles" and args[1:] in ([], ["--dry-run"]):
        asyncio.run(_fill_profiles(dry_run=args[1:] == ["--dry-run"]))
        return
    if args == ["backfill-jobs"]:
        asyncio.run(_backfill())
        return
    if len(args) in (2, 3) and args[0] == "discover-boards" and args[2:] in ([], ["--save"]):
        asyncio.run(_discover(args[1], save=args[2:] == ["--save"]))
        return
    if len(args) != 2 or args[0] != "harvest" or (args[1] != "all" and args[1] not in SOURCES):
        print(f"usage: python -m app.cli harvest <{'|'.join(SOURCES)}|all>")
        raise SystemExit(2)
    asyncio.run(_harvest(list(SOURCES) if args[1] == "all" else [args[1]]))


if __name__ == "__main__":
    main()
