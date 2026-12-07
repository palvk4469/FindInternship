"""The tailored resume PDF: one clean page in the bundled LaTeX-style font, with a readable text layer."""

import io
from types import SimpleNamespace

import pdfplumber
import pytest

from app.schemas.profile import ProfileFacts
from app.schemas.tailoring import TailoredContent
from app.services.resume.render import _emphasize, _html_to_pdf, render_html, render_pdf, view_model

try:
    import weasyprint  # noqa: F401
except OSError:  # Pango isn't installed on this machine
    weasyprint = None


def _bullet(i: str, text: str) -> dict[str, str]:
    return {"id": i, "text": text}


FACTS = ProfileFacts.model_validate({
    "education": [{"id": "e1", "institution": "NIT Arunachal Pradesh", "degree": "B.Tech",
                   "field": "Computer Science", "start": "2024", "end": "2028", "grade": "CGPA 8.4/10"}],
    "experience": [{"id": "x1", "company": "Acme Robotics", "title": "Software Intern",
                    "location": "Lucknow", "start": "Jan 2026", "end": "Apr 2026",
                    "bullets": [_bullet("b1", "Cut page load to 100 ms for 1,000+ daily users.")]}],
    "projects": [{"id": "p1", "name": "PYQ Portal", "link": "https://www.pyq.example.org/",
                  "tech": ["Next.js", "PostgreSQL"],
                  "bullets": [_bullet("b2", "Archived 310+ papers in 2025 with Next.js 15.")]}],
    "achievements": [_bullet("a1", "LeetCode Knight, 1874 rating.")],
    "languages": ["English", "Hindi"],
})  # fmt: skip


def _content(repeat: int = 1) -> TailoredContent:
    def items(kind: list) -> list[dict]:  # type: ignore[type-arg]
        return [
            {
                "source_id": x.id,
                "bullets": [{"source_id": b.id, "text": b.text} for b in x.bullets] * repeat,
            }
            for x in kind
        ]

    return TailoredContent(
        summary="Engineer who ships.",
        skills=["Python", "TypeScript"],
        experience=items(FACTS.experience),
        projects=items(FACTS.projects),
        education_ids=["e1"],
        achievement_ids=["a1"],
    )


PROFILE = SimpleNamespace(
    full_name="Asha Rao", phone="+91-90000 00000", location="",
    links={"github": "github.com/asha", "linkedin": "https://www.linkedin.com/in/asha/"},
)  # fmt: skip


def test_contact_line_has_email_and_tidy_clickable_links() -> None:
    model = view_model(PROFILE, FACTS, _content(), "asha@example.com")  # type: ignore[arg-type]
    assert model["contact"] == [
        {"text": "+91-90000 00000", "href": ""},
        {"text": "asha@example.com", "href": "mailto:asha@example.com"},
        {"text": "linkedin.com/in/asha", "href": "https://www.linkedin.com/in/asha/"},
        {"text": "github.com/asha", "href": "https://github.com/asha"},
    ]
    assert model["projects"][0]["link"] == {
        "text": "pyq.example.org", "href": "https://www.pyq.example.org/",
    }  # fmt: skip


@pytest.mark.parametrize(
    ("text", "html"),
    [
        ("for 1,000+ daily users", "for <b>1,000+</b> daily users"),
        ("45 endpoints and 68% faster", "<b>45</b> endpoints and <b>68%</b> faster"),
        ("load time under 100 ms", "load time under <b>100 ms</b>"),
        ("in 2025, across 6 teams", "in 2025, across 6 teams"),  # years and single digits
        ("built on Next.js 15 and Python 3.12", "built on Next.js 15 and Python 3.12"),
        ("<i>12</i>", "&lt;i&gt;<b>12</b>&lt;/i&gt;"),  # the student's text is escaped first
    ],
)
def test_figures_in_bullets_are_bold(text: str, html: str) -> None:
    assert str(_emphasize(text)) == html


def test_html_keeps_facts_and_order() -> None:
    html = render_html(PROFILE, FACTS, _content(), "asha@example.com")  # type: ignore[arg-type]
    order = ["Summary", "Education", "Experience", "Projects", "Technical Skills", "Achievements"]
    positions = [html.index(f"<h2>{h}</h2>") for h in order]
    assert positions == sorted(positions)
    assert "<b>Spoken languages:</b> English, Hindi" in html


def _read(pdf: bytes) -> tuple[int, str, set[str]]:
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        text = "\n".join(page.extract_text() or "" for page in doc.pages)
        fonts = {c["fontname"].split("+")[-1] for page in doc.pages for c in page.chars}
        return len(doc.pages), text, fonts


@pytest.mark.skipif(weasyprint is None, reason="WeasyPrint needs the Pango libraries")
async def test_pdf_uses_the_bundled_font_and_reads_cleanly() -> None:
    pages, text, fonts = _read(await render_pdf(PROFILE, FACTS, _content(), "asha@example.com"))  # type: ignore[arg-type]
    assert pages == 1
    assert fonts <= {"CMU-Serif", "CMU-Serif-Bold", "CMU-Serif-Italic"}
    for line in ("Asha Rao", "asha@example.com", "Acme Robotics", "Cut page load to 100 ms"):
        assert line in text


@pytest.mark.skipif(weasyprint is None, reason="WeasyPrint needs the Pango libraries")
async def test_a_long_resume_is_tightened_to_fit_one_page() -> None:
    # Too long at normal spacing, short enough once tightened.
    tight, _, _ = _read(await render_pdf(PROFILE, FACTS, _content(repeat=22)))  # type: ignore[arg-type]
    loose = render_html(PROFILE, FACTS, _content(repeat=22))  # type: ignore[arg-type]
    assert _read(_html_to_pdf([loose]))[0] > 1
    assert tight == 1
