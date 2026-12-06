"""The "Try it" page: a resume or LinkedIn PDF in, matching internships out, no signup.

FindIntern never opens linkedin.com: LinkedIn needs a login and its terms forbid automated
access. A LinkedIn URL given here is only kept as a link on the extracted profile.
Nothing is stored. The response carries the extracted profile so the browser can bring it along
after signup (`POST /api/resumes/import`).
"""

import asyncio
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.api.public import public_enabled
from app.deps import SessionDep
from app.ratelimit import limit
from app.schemas.jobs import JobOut
from app.schemas.profile import ExtractionResult
from app.services.resume.extract import heuristic_extract
from app.services.resume.pdf import MAX_BYTES, InvalidPDF, read_pdf
from app.services.try_it import LINKEDIN_PROFILE, find_matches, preferences_for, profile_tips

router = APIRouter(prefix="/public", tags=["public"])

MAX_TEXT = 30_000


class TryMatchOut(BaseModel):
    job: JobOut
    score: int
    strengths: list[str]
    gaps: list[str]
    eligibility: dict[str, object]


class TryOut(BaseModel):
    extraction: ExtractionResult
    roles: list[str]
    graduation_year: int | None
    matches: list[TryMatchOut]
    scanned: int
    filtered: int
    tips: list[str]


def _roles(text: str) -> list[str]:
    return [r.strip()[:80] for r in text.split(",") if r.strip()][:5]


@router.post(
    "/try", dependencies=[Depends(public_enabled), Depends(limit("try_it", per_ip=(10, 3600)))]
)
async def try_it(
    session: SessionDep,
    file: Annotated[UploadFile | None, File()] = None,
    text: Annotated[str, Form(max_length=MAX_TEXT)] = "",
    linkedin: Annotated[str, Form(max_length=200)] = "",
    roles: Annotated[str, Form(max_length=400)] = "",
    city: Annotated[str, Form(max_length=60)] = "",
    graduation_year: Annotated[int | None, Form(ge=2000, le=2100)] = None,
) -> TryOut:
    linkedin = linkedin.strip()
    if linkedin and not LINKEDIN_PROFILE.match(linkedin):
        raise HTTPException(422, "That doesn't look like a LinkedIn profile link "
                                 "(linkedin.com/in/your-name).")  # fmt: skip
    if file is not None and file.filename:
        data = await file.read(MAX_BYTES + 1)
        try:
            pdf = await asyncio.to_thread(read_pdf, data)
        except InvalidPDF as exc:
            raise HTTPException(422, str(exc)) from exc
        if pdf.scanned:
            raise HTTPException(422, "This PDF looks like a scan, so there's no text to read. "
                                     "Paste your resume or profile text instead.")  # fmt: skip
        source = pdf.text
    elif text.strip():
        source = text
    else:
        raise HTTPException(422, "Add a PDF (your resume or LinkedIn's Save to PDF) or paste "
                                 "your profile text.")  # fmt: skip

    extraction = heuristic_extract(source[:MAX_TEXT])
    if linkedin and not extraction.contact.links.linkedin:
        extraction.contact.links.linkedin = linkedin
    prefs = preferences_for(extraction, _roles(roles), city.strip(), graduation_year)
    result = await find_matches(session, extraction, prefs, datetime.now(UTC))
    return TryOut(
        extraction=extraction,
        roles=prefs.roles,
        graduation_year=prefs.graduation_year,
        matches=[
            TryMatchOut(
                job=JobOut.model_validate(m.job),
                score=m.score,
                strengths=m.strengths,
                gaps=m.gaps,
                eligibility=m.eligibility.to_dict(),
            )
            for m in result.matches
        ],  # fmt: skip
        scanned=result.scanned,
        filtered=result.filtered,
        tips=profile_tips(extraction),
    )
