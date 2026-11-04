"""Render a tailored resume to an ATS-friendly PDF (single column, real text, no tables)."""

import asyncio
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.models import Profile
from app.schemas.profile import ProfileFacts
from app.schemas.tailoring import TailoredContent

MAX_PDF_BYTES = 2 * 1024 * 1024
_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


class RenderError(Exception):
    pass


def view_model(profile: Profile, facts: ProfileFacts, content: TailoredContent) -> dict[str, Any]:
    exp = {e.id: e for e in facts.experience}
    proj = {p.id: p for p in facts.projects}
    edu = {e.id: e for e in facts.education}
    ach = {a.id: a for a in facts.achievements}
    cert = {c.id: c for c in facts.certifications}
    links = profile.links or {}
    return {
        "name": profile.full_name,
        "contact": [x for x in (profile.phone, profile.location) if x],
        "links": [links[k] for k in ("linkedin", "github", "portfolio") if links.get(k)],
        "summary": content.summary,
        "skills": content.skills,
        "experience": [
            {"entry": exp[i.source_id], "bullets": [b.text for b in i.bullets]}
            for i in content.experience if i.source_id in exp
        ],
        "projects": [
            {"entry": proj[i.source_id], "bullets": [b.text for b in i.bullets]}
            for i in content.projects if i.source_id in proj
        ],
        "education": [edu[i] for i in content.education_ids if i in edu],
        "achievements": [ach[i].text for i in content.achievement_ids if i in ach],
        "certifications": [cert[i].text for i in content.certification_ids if i in cert],
        "languages": facts.languages,
    }  # fmt: skip


def render_html(profile: Profile, facts: ProfileFacts, content: TailoredContent) -> str:
    return _env.get_template("resume.html").render(**view_model(profile, facts, content))


def _no_fetching(url: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
    raise ValueError(f"Resume templates don't load external resources: {url}")


def _html_to_pdf(html: str) -> bytes:
    from weasyprint import HTML  # imported lazily: needs system Pango libraries

    pdf: bytes = HTML(string=html, url_fetcher=_no_fetching).write_pdf()
    return pdf


async def render_pdf(profile: Profile, facts: ProfileFacts, content: TailoredContent) -> bytes:
    # Rendering takes a moment of CPU: don't hold up other requests.
    pdf = await asyncio.to_thread(_html_to_pdf, render_html(profile, facts, content))
    if len(pdf) > MAX_PDF_BYTES:
        raise RenderError("The generated PDF is larger than 2 MB.")
    return pdf
