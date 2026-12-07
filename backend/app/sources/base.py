"""Source plugin contract. See docs/adding-a-source.md."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, ClassVar, Literal

from app.sources.fetch import HttpFetcher

ApplyCapability = Literal["list_only", "prepare", "auto"]

# Official public job-board APIs answer with one small JSON document per company, so they can be
# asked hourly. Scraped listing pages keep a longer interval.
BOARD_RUN_EVERY = timedelta(hours=1)


@dataclass
class RawJob:
    """One listing as a source sees it, before normalization and dedupe."""

    external_id: str
    url: str
    company: str
    role: str
    apply_url: str = ""
    board: str = ""
    location: str = ""
    workplace: str = ""  # remote | hybrid | onsite | "" (detect from text)
    job_type: str = ""  # "" = infer from role/hints
    job_type_hint: str = ""
    stipend_text: str = ""
    stipend_min: int | None = None
    stipend_max: int | None = None
    duration_months: int | None = None
    skills: list[str] = field(default_factory=list)
    description: str = ""
    posted_at: datetime | None = None
    deadline: datetime | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    # Seen in a listing but not re-fetched in detail: only refresh last_seen.
    touch_only: bool = False


@dataclass
class Board:
    token: str
    company: str


@dataclass
class HarvestContext:
    fetcher: HttpFetcher
    boards: list[Board] = field(default_factory=list)
    known_ids: set[str] = field(default_factory=set)
    max_details: int = 30
    # Filled in by sources:
    completed_boards: set[str] = field(default_factory=set)
    board_errors: dict[str, str] = field(default_factory=dict)
    board_counts: dict[str, int] = field(default_factory=dict)


class Source(ABC):
    name: ClassVar[str]
    display_name: ClassVar[str]
    homepage: ClassVar[str]
    # What FindIntern may do with listings from here (see docs/ethics.md).
    apply_capability: ClassVar[ApplyCapability] = "prepare"
    # True if each run sees *every* open listing, so missing ones can be closed.
    complete_listing: ClassVar[bool] = False
    uses_boards: ClassVar[bool] = False
    run_every: ClassVar[timedelta] = timedelta(hours=6)
    min_interval: ClassVar[float] = 1.0  # seconds between requests to one host
    terms_note: ClassVar[str] = ""
    # False for a source that stays off until an admin turns it on (e.g. paused over its terms).
    enabled_by_default: ClassVar[bool] = True

    @abstractmethod
    def discover(self, ctx: HarvestContext) -> AsyncIterator[RawJob]: ...
