"""Developer commands: `python -m app.cli harvest <source>|all`."""

import asyncio
import sys

from app.db import SessionLocal
from app.services.harvest import run_source
from app.sources import SOURCES


async def _harvest(names: list[str]) -> None:
    for name in names:
        async with SessionLocal() as session:
            run = await run_source(session, name)
        print(
            f"{name:12} {run.status:8} found={run.found} new={run.new} updated={run.updated} "
            f"duplicates={run.duplicates} closed={run.closed} {run.error[:200]}"
        )


def main() -> None:
    args = sys.argv[1:]
    if len(args) != 2 or args[0] != "harvest" or (args[1] != "all" and args[1] not in SOURCES):
        print(f"usage: python -m app.cli harvest <{'|'.join(SOURCES)}|all>")
        raise SystemExit(2)
    asyncio.run(_harvest(list(SOURCES) if args[1] == "all" else [args[1]]))


if __name__ == "__main__":
    main()
