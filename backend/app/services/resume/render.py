"""Render a tailored resume to an ATS-friendly PDF (single column, real text, no tables)."""

import asyncio
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from app.models import Profile
from app.schemas.profile import ProfileFacts
from app.schemas.tailoring import TailoredContent

MAX_PDF_BYTES = 2 * 1024 * 1024
_HERE = Path(__file__).parent
_FONTS = (_HERE / "fonts").resolve()
# Progressively tighter spacing, tried in turn until the resume fits on one page.
_FIT_CLASSES = ("", "fit-1", "fit-2")
_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)

# Figures in a bullet ("1,000+", "45", "68%", "100 ms"), shown in bold the way a recruiter scans
# for impact. Years, single digits and versions ("Next.js 15", "Python 3.12") stay plain.
_METRIC = re.compile(r"(?<![\w.])(?:\d[\d,.]*\d|\d)(?:\+|%|x\b| ?ms\b| ?k\b)?(?![\w])")
_YEAR = re.compile(r"(?:19|20)\d\d")
_VERSIONED = re.compile(r"(?:\.[A-Za-z]+|\b(?:Python|Java|Node|ES|HTML|C\+\+|v)) ?$")


def _emphasize(text: str) -> Markup:
    def bold(m: re.Match[str]) -> str:
        figure = m.group(0)
        before = m.string[max(0, m.start() - 12) : m.start()]
        plain = len(figure) == 1 or _YEAR.fullmatch(figure) or _VERSIONED.search(before)
        return figure if plain else f"<b>{figure}</b>"

    return Markup(_METRIC.sub(bold, str(escape(text))))  # noqa: S704  (escaped first)


_env.filters["metrics"] = _emphasize


class RenderError(Exception):
    pass


def _link(url: str) -> dict[str, str]:
    """A link as printed on the resume: "github.com/asha", clickable to the full address."""
    url = url.strip()
    text = re.sub(r"^https?://(www\.)?", "", url, flags=re.I).rstrip("/")
    href = url if re.match(r"^https?://", url, re.I) else f"https://{url}"
    return {"text": text, "href": href}


def _contact(profile: Profile, email: str) -> list[dict[str, str]]:
    items = [{"text": profile.phone, "href": ""}] if profile.phone else []
    if email:
        items.append({"text": email, "href": f"mailto:{email}"})
    if profile.location:
        items.append({"text": profile.location, "href": ""})
    links = profile.links or {}
    items += [_link(links[k]) for k in ("linkedin", "github", "portfolio") if links.get(k)]
    return items


def view_model(
    profile: Profile, facts: ProfileFacts, content: TailoredContent, email: str = ""
) -> dict[str, Any]:
    exp = {e.id: e for e in facts.experience}
    proj = {p.id: p for p in facts.projects}
    edu = {e.id: e for e in facts.education}
    ach = {a.id: a for a in facts.achievements}
    cert = {c.id: c for c in facts.certifications}
    return {
        "name": profile.full_name,
        "contact": _contact(profile, email),
        "summary": content.summary,
        "skills": content.skills,
        "experience": [
            {"entry": exp[i.source_id], "bullets": [b.text for b in i.bullets]}
            for i in content.experience if i.source_id in exp
        ],
        "projects": [
            {
                "entry": proj[i.source_id],
                "link": _link(proj[i.source_id].link) if proj[i.source_id].link else None,
                "bullets": [b.text for b in i.bullets],
            }
            for i in content.projects if i.source_id in proj
        ],
        "education": [edu[i] for i in content.education_ids if i in edu],
        "achievements": [ach[i].text for i in content.achievement_ids if i in ach],
        "certifications": [cert[i].text for i in content.certification_ids if i in cert],
        "languages": facts.languages,
    }  # fmt: skip


def render_html(
    profile: Profile,
    facts: ProfileFacts,
    content: TailoredContent,
    email: str = "",
    fit_class: str = "",
) -> str:
    model = view_model(profile, facts, content, email)
    return _env.get_template("resume.html").render(**model, fit_class=fit_class)


def _fonts_only() -> Any:
    """A fetcher that loads the bundled fonts and nothing else: no network, no other files."""
    from weasyprint.urls import URLFetcher, URLFetcherResponse

    class FontsOnly(URLFetcher):  # type: ignore[misc]
        def fetch(self, url: str, headers: Any = None) -> URLFetcherResponse:
            if url.startswith("file://"):
                path = Path(unquote(url.removeprefix("file://").split("?")[0])).resolve()
                if path.parent == _FONTS and path.suffix == ".ttf":
                    return URLFetcherResponse(url, path.read_bytes(), {"Content-Type": "font/ttf"})
            raise ValueError(f"Resume templates don't load external resources: {url}")

    return FontsOnly()


def _html_to_pdf(pages: list[str]) -> bytes:
    """The first version that fits on one page, or the tightest one if none does."""
    from weasyprint import HTML  # imported lazily: needs system Pango libraries

    fetcher, document = _fonts_only(), None
    for html in pages:
        document = HTML(string=html, base_url=str(_HERE), url_fetcher=fetcher).render()
        if len(document.pages) <= 1:
            break
    assert document is not None
    pdf: bytes = document.write_pdf()
    return pdf


async def render_pdf(
    profile: Profile, facts: ProfileFacts, content: TailoredContent, email: str = ""
) -> bytes:
    pages = [render_html(profile, facts, content, email, fit) for fit in _FIT_CLASSES]
    # Rendering takes a moment of CPU: don't hold up other requests.
    pdf = await asyncio.to_thread(_html_to_pdf, pages)
    if len(pdf) > MAX_PDF_BYTES:
        raise RenderError("The generated PDF is larger than 2 MB.")
    return pdf
