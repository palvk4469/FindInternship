"""Read a resume's sections without an LLM.

Used when the student has no AI key. Everything here is copied from the resume's own text and
nothing is inferred, so a line it can't place is left out rather than guessed at. The student
reviews the result before it becomes their profile.
"""

import re
from dataclasses import dataclass, field

from app.schemas.profile import Bullet, Education, Experience, ProfileFacts, Project

_HEADINGS = {
    "summary": {"summary", "professional summary", "career summary", "profile", "about", "about me",
                "objective", "career objective"},
    "education": {"education", "academic background", "academics", "academic details",
                  "educational qualifications", "education and training", "qualifications"},
    "experience": {"experience", "work experience", "professional experience", "employment",
                   "employment history", "internships", "internship", "internship experience",
                   "work history", "relevant experience", "leadership",
                   "positions of responsibility", "leadership experience"},
    "projects": {"projects", "personal projects", "academic projects", "key projects",
                 "selected projects", "project experience", "major projects"},
    "skills": {"skills", "technical skills", "key skills", "core skills", "technologies",
               "skills and tools", "tech stack", "programming languages", "core competencies",
               "skills and interests"},
    "achievements": {"achievements", "awards", "honors", "honours", "accomplishments",
                     "awards and achievements", "achievements and awards", "honors and awards",
                     "scholastic achievements", "key achievements"},
    "certifications": {"certifications", "certificates", "licenses and certifications",
                       "courses and certifications", "certifications and courses"},
    "languages": {"languages", "languages known", "spoken languages"},
    "other": {"hobbies", "interests", "references", "declaration", "extracurricular activities",
              "extracurriculars", "volunteering",
              "activities", "publications", "coursework", "relevant coursework"},
}  # fmt: skip
_HEADING_OF = {
    phrase.replace(" ", ""): name for name, phrases in _HEADINGS.items() for phrase in phrases
}

_BULLET = re.compile(r"^\s*[•●○◦▪▫■□‣⁃∙·*\-–—]\s+|^\s*[•●○◦▪▫■□‣⁃∙·]")
_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
    r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_POINT = rf"(?:(?:{_MONTH}\.?,?\s+|\d{{1,2}}/)?(?:19|20)\d\d)"
_DATE_RANGE = re.compile(
    rf"\(?\b{_POINT}\s*(?:-|–|—|to)\s*(?:{_POINT}|present|current|now|ongoing|till date)\b\)?",
    re.I,
)
_DATE_SINGLE = re.compile(rf"\(?\b(?:expected\s+)?{_POINT}\b\)?", re.I)
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|io|dev|org|app|in|me)/\S*", re.I)
_SPLIT = re.compile(r"\s+[|•·-]\s+|\s*[–—]\s+|\s{3,}|\s*\|\s*")

_TITLE = re.compile(
    r"\b(intern|trainee|engineer|developer|analyst|scientist|researcher|assistant|associate|"
    r"consultant|manager|lead|designer|architect|programmer|fellow|apprentice|administrator|"
    r"specialist|sde|swe|president|secretary|coordinator|head|founder|captain)\b",
    re.I,
)
_INSTITUTION = re.compile(
    r"\b(university|institute|institution|college|school|academy|polytechnic|vidyalaya|"
    r"iit|nit|iiit|iim|bits|vit|srm)\b",
    re.I,
)
_DEGREE = re.compile(
    r"(?<![\w.])(b\.?\s?tech\b\.?|m\.?\s?tech\b\.?|b\.?\s?e\.(?=\s|$)|m\.?\s?e\.(?=\s|$)|b\.?\s?sc\b\.?|"
    r"m\.?\s?sc\b\.?|bca\b|mca\b|bba\b|mba\b|b\.?\s?com\b\.?|ph\.?\s?d\b\.?|"
    r"(?:integrated\s+)?(?:bachelor|master)(?:'?s)?(?:\s+of\s+[a-z]+)?|"
    r"(?:senior\s+secondary|higher\s+secondary|secondary|class\s+(?:x|xii|10|12)(?:th)?|"
    r"(?:10|12)th|diploma|hsc|ssc|cbse|icse)\b)",
    re.I,
)
_GRADE = re.compile(
    r"\b(?:c\.?g\.?p\.?a\.?|s\.?g\.?p\.?a\.?|g\.?p\.?a\.?|cpi|percentage|score|marks)\b"
    r"\s*[:=-]?\s*\d+(?:\.\d+)?\s*%?(?:\s*/\s*\d+(?:\.\d+)?)?"
    r"|\b\d+(?:\.\d+)?\s*/\s*10\b|\b\d{2}(?:\.\d+)?\s*%",
    re.I,
)
_TECH_LINE = re.compile(
    r"^(?:tech(?:nologies|nology)?(?:\s+(?:stack|used))?|stack|tools|built with)"
    r"\s*[:\-–]\s*(.+)$",
    re.I,
)
_LINK_WORD = re.compile(
    r"^(?:live(?:\s+(?:demo|site|link))?|demo|github|source(?:\s+code)?|code|link|website)$", re.I
)
_CODING_SITE = re.compile(
    r"linkedin\.com|github\.com|mailto:|gmail\.|leetcode\.|hackerrank\.|codeforces\.|"
    r"codechef\.|geeksforgeeks\.",
    re.I,
)
_CITY = re.compile(
    r"^[A-Z][A-Za-z.]+(?:\s[A-Z][A-Za-z.]+)*,\s*[A-Z][A-Za-z.]+(?:\s[A-Z][A-Za-z.]+)*$"
)


def heading_of(line: str) -> str | None:
    text = line.strip()
    if not text or len(text) > 45:
        return None
    # Spaces are ignored so that "E D U C A T I O N" counts as a heading.
    key = re.sub(r"[^a-z]+", "", text.lower().replace("&", "and"))
    return _HEADING_OF.get(key)


def split_sections(text: str) -> tuple[list[str], dict[str, list[str]]]:
    """Returns the lines before the first heading, and each section's lines."""
    header: list[str] = []
    sections: dict[str, list[str]] = {}
    current = header
    for raw in text.splitlines():
        # PDFs often lose the gap before a right-aligned date: "Institute of Technology2022".
        line = re.sub(r"(?<=[a-z])((?:19|20)\d\d)\b", r" \1", raw.strip())
        if not line:
            continue
        name = heading_of(line)
        if name:
            current = sections.setdefault(name, [])
        else:
            current.append(line)
    return header, sections


def _is_bullet(line: str) -> bool:
    return bool(_BULLET.match(line))


def _clean(line: str) -> str:
    return " ".join(_BULLET.sub("", line, count=1).split())


def _dates(line: str) -> tuple[str, str, str]:
    """Pull a date range out of a line. Returns (line without it, start, end)."""
    m = _DATE_RANGE.search(line)
    if m:
        found = m.group(0).strip("() ")
        start, end = re.split(r"\s*(?:-|–|—|\bto\b)\s*", found, maxsplit=1, flags=re.I)
        return line[: m.start()] + "   " + line[m.end() :], start, end
    m = _DATE_SINGLE.search(line)
    if m:
        return line[: m.start()] + "   " + line[m.end() :], "", m.group(0).strip("() ")
    return line, "", ""


def _parts(line: str) -> list[str]:
    return [p.strip(" ,;:|") for p in _SPLIT.split(line) if p.strip(" ,;:|")]


def _lines_to_items(lines: list[str]) -> list[str]:
    """One string per bullet or line, with wrapped lines rejoined."""
    bulleted = any(_is_bullet(line) for line in lines)
    items: list[str] = []
    for line in lines:
        wrapped = not _is_bullet(line) and (bulleted or re.match(r"[a-z(]", line.strip()))
        if items and wrapped:
            items[-1] += " " + line.strip()
        else:
            items.append(_clean(line))
    return [i for i in items if i]


@dataclass
class _Entry:
    header: list[str] = field(default_factory=list)
    body: list[str] = field(default_factory=list)


def _looks_like_sentence(line: str) -> bool:
    return len(line) > 90 or line.rstrip().endswith(".")


def _entries(lines: list[str]) -> list[_Entry]:
    """Group a section into entries: header lines followed by bullet points."""
    entries: list[_Entry] = []
    for i, line in enumerate(lines):
        following = lines[i + 1] if i + 1 < len(lines) else ""
        if _is_bullet(line):
            if not entries:
                entries.append(_Entry())
            entries[-1].body.append(line)
            continue
        current = entries[-1] if entries else None
        dated = bool(_DATE_RANGE.search(line) or _DATE_SINGLE.search(line))
        if current and current.body:
            wrapped = bool(re.match(r"[a-z(]", line))
            starts_entry = not wrapped and not _looks_like_sentence(line) and (
                dated or _is_bullet(following) or _piped_list(following)
                or bool(_LINK_WORD.match(_parts(line)[-1]))
                or (_title_and_date_only(following) and bool(_SPLIT.search(line)))
            )  # fmt: skip
            if starts_entry:
                entries.append(_Entry(header=[line]))
            else:
                current.body.append(line)
        elif current and len(current.header) < 2 and not _looks_like_sentence(line):
            current.header.append(line)
        elif current:
            current.body.append(line)
        else:
            entries.append(_Entry(header=[line]))
    return entries


def _piped_list(line: str) -> bool:
    return "|" in line and not _is_bullet(line) and _is_tech_list(line)


def _title_and_date_only(line: str) -> bool:
    """A line like "Backend Intern   Jan 2025 - Mar 2025", whose company is on the line above.
    "President, Coding Club  2026 - Present" names its own, so the line above isn't part of it."""
    if _is_bullet(line) or not _DATE_RANGE.search(line):
        return False
    return "," not in _dates(line)[0]


def _bullets(lines: list[str]) -> list[Bullet]:
    return [Bullet(text=t[:600]) for t in _lines_to_items(lines)][:20]


def parse_experience(lines: list[str]) -> list[Experience]:
    out: list[Experience] = []
    for entry in _entries(lines):
        start = end = ""
        parts: list[str] = []
        for line in entry.header:
            rest, s, e = _dates(line)
            start, end = start or s, end or e
            parts += _parts(rest)
        at = next((re.split(r"\s+at\s+|\s+@\s+", p, maxsplit=1) for p in parts
                   if re.search(r"\s(?:at|@)\s", p)), None)  # fmt: skip
        if at and len(at) == 2 and _TITLE.search(at[0]):
            title, company, others = at[0], at[1], [p for p in parts if " at " not in p]
        else:
            title = next((p for p in parts if _TITLE.search(p)), "")
            others = [p for p in parts if p != title]
            company = others[0] if others else ""
            others = others[1:]
            if title and not company and "," in title:
                head, tail = [x.strip() for x in title.split(",", 1)]
                title, company = (head, tail) if _TITLE.search(head) else (tail, head)
        if not (title or company):
            continue
        out.append(
            Experience(
                company=company[:200],
                title=title[:200],
                location=(others[0] if others else "")[:200],
                start=start,
                end=end,
                bullets=_bullets(entry.body),
            )
        )
    return out[:30]


def _split_tech(text: str) -> list[str]:
    items = [t.strip(" .()") for t in re.split(r"[,;/|]", text)]
    return [t for t in items if t and len(t) <= 40][:30]


def _is_tech_list(text: str) -> bool:
    """ "React | Node.js | SQL" or "React, Node.js, SQL", rather than a sentence."""
    items = re.split(r"[,;|]", text)
    return len(items) >= 2 and all(0 < len(i.split()) <= 3 for i in items)


def parse_projects(lines: list[str]) -> list[Project]:
    out: list[Project] = []
    for entry in _entries(lines):
        if not entry.header:
            continue
        rest, _, _ = _dates(entry.header[0])
        link = ""
        if url := _URL.search(rest):
            link, rest = url.group(0).rstrip(".,;)"), rest.replace(url.group(0), " ")
        parts = _parts(rest)
        if not parts:
            continue
        name = parts[0]
        tech: list[str] = []
        body: list[str] = []
        # After the name comes either the tech list or a short description of the project.
        tail = [p for p in parts[1:] if not _LINK_WORD.match(p)]
        while tail and len(tail[0].split()) <= 6 and all(w[0].isupper() for w in tail[0].split()):
            if _is_tech_list(tail[0]) or len(tail) > 1:
                break
            name, tail = f"{name} – {tail[0]}", tail[1:]
        if len(tail) > 1 and all(len(p.split()) <= 3 for p in tail):
            tech += tail
        else:
            for part in tail:
                if _is_tech_list(part):
                    tech += _split_tech(part)
                else:
                    body.append(part)
        if m := re.match(r"^(.+?)\s*\((.+)\)$", name):
            name, tech = m.group(1), _split_tech(m.group(2)) + tech
        elif m := re.match(r"^(.{2,60}?):\s+(.+)$", name):
            name = m.group(1)
            if _is_tech_list(m.group(2)):
                tech = _split_tech(m.group(2)) + tech
            else:
                body.append(m.group(2))
        for line in entry.header[1:] + entry.body:
            cleaned = _clean(line)
            if m := _TECH_LINE.match(cleaned):
                tech += _split_tech(m.group(1))
            elif not _is_bullet(line) and _is_tech_list(cleaned) and "|" in cleaned:
                tech += _split_tech(cleaned)
            elif not link and (url := _URL.fullmatch(cleaned)):
                link = url.group(0)
            else:
                body.append(line)
        seen: dict[str, str] = {t.lower(): t for t in tech}
        out.append(
            Project(
                name=name[:200], link=link, tech=list(seen.values())[:30], bullets=_bullets(body)
            )
        )
    return out[:40]


def parse_education(lines: list[str]) -> list[Education]:
    out: list[Education] = []
    current: Education | None = None
    for raw in lines:
        line = _clean(raw)
        grade_match = _GRADE.search(line)
        rest = line
        grade = ""
        if grade_match:
            grade = grade_match.group(0).strip()
            rest = rest[: grade_match.start()] + "   " + rest[grade_match.end() :]
        rest, start, end = _dates(rest)
        degree_match = _DEGREE.search(rest)
        parts = _parts(rest)
        institution = next((p for p in parts if _INSTITUTION.search(p)), "")
        if not institution and len(parts) > 0 and "," in rest:
            comma = [x.strip() for x in rest.split(",")]
            institution = next((c for c in comma if _INSTITUTION.search(c)), "")
        degree, field_name = "", ""
        if degree_match:
            holder = next((p for p in parts if degree_match.group(0) in p and p != institution), "")
            if not holder and institution and degree_match.group(0) in institution:
                pieces = [x.strip() for x in institution.split(",")]
                holder = next((x for x in pieces if degree_match.group(0) in x), "")
                institution = ", ".join(x for x in pieces if x != holder)
            degree = degree_match.group(0).strip()
            tail = holder[holder.find(degree_match.group(0)) + len(degree_match.group(0)) :]
            field_name = re.sub(r"^[\s,:(.-]*(?:in\s+)?", "", tail).strip(" ,:()-")
        if degree and not institution:
            others = [p for p in parts if degree_match and degree_match.group(0) not in p]
            institution = others[0] if others else ""
        new_entry = current is None or (institution and current.institution) or (
            degree and current.degree
        )  # fmt: skip
        if new_entry:
            if not (institution or degree):
                continue
            current = Education(institution="")
            out.append(current)
        assert current is not None
        if institution and not current.institution:
            current.institution = institution[:200]
        if degree and not current.degree:
            current.degree, current.field = degree, field_name[:200]
        current.start = current.start or start
        current.end = current.end or end
        current.grade = current.grade or grade
    return [e for e in out if e.institution or e.degree][:10]


def parse_skill_lines(lines: list[str]) -> list[str]:
    """Skills listed under the resume's own skills heading, such as "Tools: Git, Docker"."""
    skills: list[str] = []
    for raw in lines:
        line = _clean(raw)
        line = re.sub(r"^[^:]{1,40}:\s*", "", line)
        for item in re.split(r"[,;|•·]|\s/\s", line):
            item = item.strip(" .()")
            if item and len(item) <= 40 and len(item.split()) <= 4 and not item.endswith(":"):
                skills.append(item)
    return skills[:150]


def header_location(header: list[str]) -> str:
    """A "City, State" part of the contact lines at the top of the resume."""
    for line in header[:6]:
        for part in re.split(r"[|•·]|\s{2,}|\s[-–—]\s", line):
            part = part.strip()
            if "@" not in part and not re.search(r"\d", part) and _CITY.match(part):
                return part
    return ""


def header_portfolio(header: list[str]) -> str:
    for line in header[:6]:
        for m in _URL.finditer(line):
            url = m.group(0).rstrip(".,;)")
            if not _CODING_SITE.search(url):
                return url
    return ""


def facts_from_text(text: str) -> tuple[ProfileFacts, list[str]]:
    """The resume's facts, and the skills listed under its skills heading."""
    _, sections = split_sections(text)
    facts = ProfileFacts(
        summary=" ".join(_clean(ln) for ln in sections.get("summary", []))[:1500],
        experience=parse_experience(sections.get("experience", [])),
        projects=parse_projects(sections.get("projects", [])),
        education=parse_education(sections.get("education", [])),
        achievements=[
            Bullet(text=t[:600]) for t in _lines_to_items(sections.get("achievements", []))
        ][:40],  # noqa: E501
        certifications=[
            Bullet(text=t[:600]) for t in _lines_to_items(sections.get("certifications", []))
        ][:40],  # noqa: E501
        languages=[x for ln in sections.get("languages", []) for x in _split_tech(_clean(ln))][:20],
    )
    return facts, parse_skill_lines(sections.get("skills", []))
