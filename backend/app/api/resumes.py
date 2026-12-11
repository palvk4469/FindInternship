import asyncio
import hashlib
import re
import uuid
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from app.deps import SessionDep, VerifiedUser
from app.models import Preferences, Profile, Resume, UserSettings
from app.ratelimit import limit
from app.schemas.profile import ExtractionResult, ProfileFacts, ProfileOut
from app.schemas.resume import ResumeOut, ResumeUpdate
from app.services.llm import LLMError, LLMQuotaError, can_read_scans, for_user, get_llm
from app.services.resume.autofill import fill_preferences, same_facts, with_scheme
from app.services.resume.extract import extract_facts
from app.services.resume.merge import merge_facts
from app.services.resume.pdf import MAX_BYTES, InvalidPDF, read_pdf
from app.storage import resolve, save_bytes
from app.workers.queue import enqueue

from .profile import get_profile, profile_out

SCANNED_MESSAGE = (
    "We couldn't read text from this PDF. It may be a scanned image. "
    "Upload a text-based PDF, or fill in your profile by hand."
)
# A scan the worker hasn't finished by then is queued again (the worker may have restarted).
READING_STALE = timedelta(minutes=10)

router = APIRouter(prefix="/resumes", tags=["resumes"])

MAX_RESUMES = 10


def resume_out(resume: Resume) -> ResumeOut:
    out = ResumeOut.model_validate(resume)
    out.has_extraction = bool(resume.extracted)
    out.extraction_method = (resume.extracted or {}).get("method", "")
    return out


def _stored_facts(resume: Resume) -> ProfileFacts:
    return ProfileFacts.model_validate((resume.extracted or {}).get("facts", {}))


async def _forget_basic_read(session: SessionDep, user_id: uuid.UUID, resume: Resume) -> None:
    """When a resume the basic reader handled is read again, drop that earlier version so the
    two don't appear side by side. Only if the student hasn't confirmed or edited anything."""
    profile = await session.get(Profile, user_id)
    if profile is None or profile.facts_confirmed_at is not None:
        return
    rows = list(
        await session.scalars(
            select(Resume).where(Resume.user_id == user_id).order_by(Resume.created_at)
        )
    )
    read = [r for r in rows if r.extracted]
    expected, without_this = ProfileFacts(), ProfileFacts()
    for row in read:
        expected = merge_facts(expected, _stored_facts(row))
        if row.id != resume.id:
            without_this = merge_facts(without_this, _stored_facts(row))
    if same_facts(ProfileFacts.model_validate(profile.facts or {}), expected):
        profile.facts = without_this.model_dump()


async def _get_owned(session: SessionDep, user_id: uuid.UUID, resume_id: uuid.UUID) -> Resume:
    resume = await session.get(Resume, resume_id)
    if resume is None or resume.user_id != user_id:
        raise HTTPException(404, "Resume not found")
    return resume


@router.get("")
async def list_resumes(user: VerifiedUser, session: SessionDep) -> list[ResumeOut]:
    rows = list(
        await session.scalars(
            select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at)
        )
    )
    now = datetime.now(UTC)
    for r in rows:
        if r.status == "reading" and r.updated_at < now - READING_STALE:
            r.updated_at = now
            await enqueue("read_scanned_resume", str(r.id), retry=int(now.timestamp()) // 60)
    await session.commit()
    return [resume_out(r) for r in rows]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit("upload", per_user=(30, 3600)))],
)
async def upload_resume(
    file: UploadFile, user: VerifiedUser, session: SessionDep, label: str = ""
) -> ResumeOut:
    count = await session.scalar(select(func.count()).where(Resume.user_id == user.id)) or 0
    if count >= MAX_RESUMES:
        raise HTTPException(400, f"You can keep up to {MAX_RESUMES} resumes. Delete one first.")
    data = await file.read(MAX_BYTES + 1)
    try:
        pdf = await asyncio.to_thread(read_pdf, data)
    except InvalidPDF as exc:
        raise HTTPException(422, str(exc)) from None
    digest = hashlib.sha256(data).hexdigest()
    duplicate = await session.scalar(
        select(Resume).where(Resume.user_id == user.id, Resume.sha256 == digest)
    )
    if duplicate:
        raise HTTPException(409, f"You already uploaded this file as “{duplicate.label}”.")

    # A scan has no text, but Gemini can read its pages: the worker does that, then reads the
    # resume like any other (see `read_scanned_resume`).
    reading = pdf.scanned and can_read_scans(await session.get(UserSettings, user.id))
    filename = re.sub(r'[\\/\x00-\x1f"]', "_", file.filename or "resume.pdf")[-255:]
    resume_id = uuid.uuid4()
    resume = Resume(
        id=resume_id,
        user_id=user.id,
        label=(label or filename.removesuffix(".pdf"))[:100],
        filename=filename,
        storage_path=save_bytes(user.id, "resumes", f"{resume_id}.pdf", data),
        size_bytes=len(data),
        sha256=digest,
        page_count=pdf.page_count,
        text=pdf.text,
        status="reading" if reading else "needs_review" if pdf.scanned else "uploaded",
        error=SCANNED_MESSAGE if pdf.scanned and not reading else "",
    )
    session.add(resume)
    await session.commit()
    if reading:
        await enqueue("read_scanned_resume", str(resume.id))
    return resume_out(resume)


@router.patch("/{resume_id}")
async def update_resume(
    resume_id: uuid.UUID, body: ResumeUpdate, user: VerifiedUser, session: SessionDep
) -> ResumeOut:
    resume = await _get_owned(session, user.id, resume_id)
    if body.label is not None:
        resume.label = body.label.strip()
    if body.tags is not None:
        resume.tags = sorted({t.strip().lower() for t in body.tags if t.strip()})
    await session.commit()
    return resume_out(resume)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(resume_id: uuid.UUID, user: VerifiedUser, session: SessionDep) -> None:
    resume = await _get_owned(session, user.id, resume_id)
    resolve(user.id, resume.storage_path).unlink(missing_ok=True)
    await session.delete(resume)
    await session.commit()


@router.get("/{resume_id}/file")
async def download_resume(
    resume_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> FileResponse:
    resume = await _get_owned(session, user.id, resume_id)
    path = resolve(user.id, resume.storage_path)
    if not path.exists():
        raise HTTPException(404, "File missing")
    return FileResponse(path, media_type="application/pdf", filename=resume.filename)


@router.post("/{resume_id}/extract", dependencies=[Depends(limit("extract", per_user=(20, 3600)))])
async def extract_resume(
    resume_id: uuid.UUID,
    user: VerifiedUser,
    session: SessionDep,
    method: Literal["auto", "basic"] = "auto",
) -> ExtractionResult:
    """Extract structured facts from the resume. `basic` skips the LLM."""
    resume = await _get_owned(session, user.id, resume_id)
    # Read the file again, so resumes uploaded earlier benefit from better text extraction.
    path = resolve(user.id, resume.storage_path)
    if path.exists():
        with suppress(InvalidPDF):
            pdf = await asyncio.to_thread(read_pdf, path.read_bytes())
            if not pdf.scanned:  # a scan keeps the text Gemini read from it
                resume.text = pdf.text
    if len(resume.text) < 50:
        raise HTTPException(422, "There's no readable text in this resume to extract.")
    llm = (
        for_user(get_llm(await session.get(UserSettings, user.id)), user.id)
        if method == "auto"
        else None
    )
    try:
        result, used = await extract_facts(resume.text, llm)
    except LLMQuotaError as exc:
        raise HTTPException(503, str(exc)) from None
    except LLMError as exc:
        raise HTTPException(502, f"{exc} You can retry, or use basic extraction instead.") from None
    await save_extraction(session, user.id, resume, result, used)
    return result


async def save_extraction(
    session: SessionDep, user_id: uuid.UUID, resume: Resume, result: ExtractionResult, used: str
) -> None:
    """Keep a resume's read, and fill an empty profile from it. Commits."""
    if (resume.extracted or {}).get("method") == "heuristic":
        await _forget_basic_read(session, user_id, resume)
    resume.extracted = {"method": used, **result.model_dump()}
    resume.status = "extracted"
    resume.error = ""
    # A phone may close (or the student look away) before it asks to add this to the profile,
    # which left new students with no skills, no preferences and no matches. An empty profile
    # takes the read at once; adding it again later changes nothing.
    profile = await get_profile(session, user_id)
    facts = ProfileFacts.model_validate(profile.facts or {})
    first = not (facts.skills or facts.experience or facts.education)
    if first:
        await apply_extraction(session, user_id, result)
    await session.commit()
    if first:
        await enqueue("match_user", str(user_id))


@router.post("/{resume_id}/merge")
async def merge_into_profile(
    resume_id: uuid.UUID, user: VerifiedUser, session: SessionDep
) -> ProfileOut:
    """Add this resume's facts to the profile and fill any blank details and preferences.
    The student must re-confirm the facts after."""
    resume = await _get_owned(session, user.id, resume_id)
    if not resume.extracted:
        raise HTTPException(400, "Extract this resume first.")
    extraction = ExtractionResult.model_validate(
        {k: v for k, v in resume.extracted.items() if k != "method"}
    )
    profile = await apply_extraction(session, user.id, extraction)
    await session.commit()
    # Show matches right away instead of at the next hourly run.
    await enqueue("match_user", str(user.id))
    return profile_out(profile)


async def apply_extraction(
    session: SessionDep, user_id: uuid.UUID, extraction: ExtractionResult
) -> Profile:
    """Merge extracted facts into the profile and fill blank details and preferences.
    The student must re-confirm the facts after. The caller commits."""
    profile: Profile = await get_profile(session, user_id)
    merged = merge_facts(ProfileFacts.model_validate(profile.facts or {}), extraction.facts)
    profile.facts = merged.model_dump()
    profile.facts_confirmed_at = None
    contact = extraction.contact
    profile.full_name = profile.full_name or contact.full_name
    profile.phone = profile.phone or contact.phone
    profile.location = profile.location or contact.location
    links = dict(profile.links or {})
    for key, value in contact.links.model_dump().items():
        if value and not links.get(key):
            links[key] = with_scheme(value) if isinstance(value, str) else value
    profile.links = links
    prefs = await session.get(Preferences, user_id)
    if prefs is None:
        prefs = Preferences(user_id=user_id)
        session.add(prefs)
    prefs.data = fill_preferences(prefs.data, extraction)
    return profile


@router.post("/import", dependencies=[Depends(limit("resume_import", per_user=(10, 3600)))])
async def import_profile(
    body: ExtractionResult, user: VerifiedUser, session: SessionDep
) -> ProfileOut:
    """Bring in the profile read on the "Try it" page before signing up. Like any upload, the
    facts stay unconfirmed until the student checks them."""
    profile = await apply_extraction(session, user.id, body)
    await session.commit()
    await enqueue("match_user", str(user.id))
    return profile_out(profile)
