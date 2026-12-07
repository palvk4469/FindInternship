"""Job source plugins. Register new sources in `SOURCES`."""

from app.sources.ashby import Ashby
from app.sources.base import Board, HarvestContext, RawJob, Source
from app.sources.breezy import Breezy
from app.sources.careerlift import Careerlift
from app.sources.greenhouse import Greenhouse
from app.sources.internshala import Internshala
from app.sources.lever import Lever
from app.sources.recruitee import Recruitee
from app.sources.smartrecruiters import SmartRecruiters
from app.sources.workable import Workable

SOURCES: dict[str, Source] = {
    s.name: s
    for s in (
        Greenhouse(),
        Lever(),
        Ashby(),
        SmartRecruiters(),
        Recruitee(),
        Workable(),
        Breezy(),
        Careerlift(),
        Internshala(),
    )
}
BOARD_PROVIDERS = {name for name, s in SOURCES.items() if s.uses_boards}

__all__ = ["BOARD_PROVIDERS", "SOURCES", "Board", "HarvestContext", "RawJob", "Source"]
