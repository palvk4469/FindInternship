import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select

from app.deps import AdminUser, SessionDep, VerifiedUser
from app.models import CompanyBoard, HarvestRun, Job, SourceState
from app.ratelimit import limit
from app.schemas.auth import Message
from app.schemas.jobs import BoardIn, BoardOut, BoardUpdate, SourceOut, SourceUpdate
from app.sources import BOARD_PROVIDERS, SOURCES
from app.sources.boards import board_company, board_jobs
from app.sources.fetch import HttpFetcher, SourceError
from app.workers.queue import enqueue

router = APIRouter(tags=["sources"])


@router.get("/sources")
async def list_sources(user: VerifiedUser, session: SessionDep) -> list[SourceOut]:
    counts = dict(
        (
            await session.execute(
                select(Job.source, func.count()).where(Job.status == "open").group_by(Job.source)
            )
        ).all()
    )
    out = []
    for name, src in SOURCES.items():
        state = await session.get(SourceState, name)
        last = await session.scalar(
            select(HarvestRun).where(HarvestRun.source == name)
            .order_by(HarvestRun.started_at.desc()).limit(1)
        )  # fmt: skip
        out.append(
            SourceOut(
                name=name,
                display_name=src.display_name,
                homepage=src.homepage,
                apply_capability=src.apply_capability,
                uses_boards=src.uses_boards,
                terms_note=src.terms_note,
                enabled=state.enabled if state else True,
                last_run_at=state.last_run_at if state else None,
                last_success_at=state.last_success_at if state else None,
                paused_until=state.paused_until if state else None,
                last_error=state.last_error if state else "",
                open_jobs=counts.get(name, 0),
                last_run={
                    "status": last.status,
                    "found": last.found,
                    "new": last.new,
                    "duplicates": last.duplicates,
                    "closed": last.closed,
                }
                if last
                else None,
            )  # fmt: skip
        )
    return out


@router.patch("/sources/{name}")
async def update_source(
    name: str, body: SourceUpdate, user: AdminUser, session: SessionDep
) -> Message:
    if name not in SOURCES:
        raise HTTPException(404, "Unknown source")
    state = await session.get(SourceState, name) or SourceState(name=name)
    state.enabled = body.enabled
    if body.enabled:
        state.paused_until = None
    session.add(state)
    await session.commit()
    return Message(
        message=f"{SOURCES[name].display_name} {'enabled' if body.enabled else 'disabled'}."
    )


@router.post("/sources/{name}/run", status_code=status.HTTP_202_ACCEPTED)
async def run_source_now(name: str, user: AdminUser) -> Message:
    if name not in SOURCES:
        raise HTTPException(404, "Unknown source")
    await enqueue("harvest_source", name)
    return Message(message=f"Checking {SOURCES[name].display_name} for new jobs…")


@router.get("/boards")
async def list_boards(user: VerifiedUser, session: SessionDep) -> list[BoardOut]:
    rows = await session.scalars(
        select(CompanyBoard).order_by(CompanyBoard.provider, CompanyBoard.company)
    )
    return [BoardOut.model_validate(b) for b in rows]


@router.post(
    "/boards",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit("boards", per_user=(30, 3600)))],
)
async def add_board(body: BoardIn, user: AdminUser, session: SessionDep) -> BoardOut:
    assert body.provider in BOARD_PROVIDERS
    existing = await session.scalar(
        select(CompanyBoard).where(
            CompanyBoard.provider == body.provider, CompanyBoard.token == body.token
        )
    )
    if existing:
        raise HTTPException(409, "That board is already added.")
    source = SOURCES[body.provider]
    url = source.board_url(body.token)  # type: ignore[attr-defined]
    try:
        async with HttpFetcher(max_retries=1) as fetcher:
            data = await fetcher.get_json(url)
    except SourceError:
        raise HTTPException(
            422, f"Couldn't find a {body.provider.title()} board called “{body.token}”."
        ) from None
    jobs = board_jobs(data)
    if body.provider == "smartrecruiters" and not jobs:
        # SmartRecruiters answers an unknown company with an empty list instead of a 404.
        raise HTTPException(
            422, f"SmartRecruiters has no open jobs for “{body.token}”. Use the name in "
            "jobs.smartrecruiters.com/<name>, which is case-sensitive."
        )  # fmt: skip
    company = body.company.strip() or board_company(jobs)
    board = CompanyBoard(
        provider=body.provider, token=body.token, company=company or body.token,
        job_count=len(jobs),
    )  # fmt: skip
    session.add(board)
    await session.commit()
    await enqueue("harvest_source", body.provider)
    return BoardOut.model_validate(board)


@router.patch("/boards/{board_id}")
async def update_board(
    board_id: uuid.UUID, body: BoardUpdate, user: AdminUser, session: SessionDep
) -> BoardOut:
    board = await session.get(CompanyBoard, board_id)
    if board is None:
        raise HTTPException(404, "Board not found")
    board.enabled = body.enabled
    await session.commit()
    return BoardOut.model_validate(board)


@router.delete("/boards/{board_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_board(board_id: uuid.UUID, user: AdminUser, session: SessionDep) -> None:
    board = await session.get(CompanyBoard, board_id)
    if board is None:
        raise HTTPException(404, "Board not found")
    await session.delete(board)
    await session.commit()
