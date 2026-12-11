"""Scanned resumes: PDFs made of page images, with no text to read. Gemini reads the pages,
then the resume is read like any other, so a student with only a phone scan still gets a
profile and matches without doing anything."""

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Resume, UserSettings
from app.services.llm import LLMError, for_user, get_llm, read_scanned_pdf
from app.services.resume.extract import extract_facts
from app.services.resume.pdf import MIN_TEXT_CHARS
from app.storage import resolve

log = logging.getLogger(__name__)
MAX_TEXT_CHARS = 60_000  # as much as an extraction reads


async def read_scanned(session: AsyncSession, resume_id: uuid.UUID) -> str:
    from app.api.resumes import SCANNED_MESSAGE, save_extraction

    resume = await session.get(Resume, resume_id)
    if resume is None or resume.status != "reading":
        return "skipped"
    user_settings = await session.get(UserSettings, resume.user_id)
    path = resolve(resume.user_id, resume.storage_path)
    text = ""
    if path.exists():
        try:
            text = await read_scanned_pdf(user_settings, resume.user_id, path.read_bytes())
        except LLMError as exc:
            log.warning("couldn't read scanned resume %s: %s", resume_id, exc)
    if len(text) < MIN_TEXT_CHARS:
        resume.status, resume.error = "needs_review", SCANNED_MESSAGE
        await session.commit()
        return "unreadable"
    resume.text, resume.status, resume.error = text[:MAX_TEXT_CHARS], "uploaded", ""
    await session.commit()
    # Read it as the upload page would have: with AI, or without it when that fails.
    llm = for_user(get_llm(user_settings), resume.user_id)
    try:
        result, used = await extract_facts(resume.text, llm)
    except LLMError as exc:
        log.warning("AI read of scanned resume %s failed, reading without AI: %s", resume_id, exc)
        result, used = await extract_facts(resume.text, None)
    await save_extraction(session, resume.user_id, resume, result, used)
    return used
