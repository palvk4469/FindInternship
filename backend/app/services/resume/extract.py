"""Turn resume text into structured `ProfileFacts`.

With an LLM configured this is an extraction prompt; without one, a conservative heuristic
reads the resume's sections so the app still works offline. Either way the student reviews the
result before it becomes their profile.
"""

import re

from app.schemas.profile import Contact, ExtractionResult, Links
from app.services.llm import LLMProvider
from app.services.resume.autofill import suggest_roles
from app.services.resume.merge import merge_strings
from app.services.resume.sections import (
    facts_from_text,
    header_location,
    header_portfolio,
    heading_of,
    split_sections,
)

SYSTEM_PROMPT = """You convert a resume into structured data.

Rules:
- Copy facts exactly as they appear in the resume. Do not invent, infer or embellish anything:
  no skills, employers, dates, grades or achievements that are not written in the text.
- Keep bullet text close to the original wording; fix only obvious extraction artifacts
  (broken hyphenation, stray spaces).
- Leave a field as an empty string or empty list when the resume doesn't state it.
- Leave every `id` field as an empty string.
- `skills` lists individual technologies and skills (e.g. "Python", "React", "SQL"), not
  sentences.
- `suggested_roles` is the one place you judge rather than copy: up to 5 job titles this person
  could realistically apply for, based only on the resume and at their level: "Backend
  Developer Intern" for a student, "Backend Developer" for a graduate, "Senior Backend
  Engineer" for someone with several years of work.
"""

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?<![\w/.])\+?\(?\d[\d\s()-]{8,16}\d(?![\w/])")
_URL = re.compile(r"(?:https?://)?(?:www\.)?([\w-]+\.)+[a-z]{2,}(?:/[\w./%#?=&-]*)?", re.I)

# Common skills used only by the offline fallback; the LLM path isn't limited to these.
KNOWN_SKILLS = [
    "Python",
    "Java",
    "C",
    "C++",
    "C#",
    "Go",
    "Rust",
    "JavaScript",
    "TypeScript",
    "Kotlin",
    "Swift",
    "Dart",
    "PHP",
    "Ruby",
    "R",
    "MATLAB",
    "SQL",
    "HTML",
    "CSS",
    "Bash",
    "React",
    "Next.js",
    "Angular",
    "Vue",
    "Svelte",
    "Node.js",
    "Express",
    "Django",
    "Flask",
    "FastAPI",
    "Spring Boot",
    "Flutter",
    "React Native",
    "Tailwind",
    "Redux",
    "GraphQL",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "SQLite",
    "Firebase",
    "Supabase",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Linux",
    "Git",
    "GitHub Actions",
    "CI/CD",
    "Pandas",
    "NumPy",
    "scikit-learn",
    "TensorFlow",
    "PyTorch",
    "Keras",
    "OpenCV",
    "NLP",
    "Machine Learning",
    "Deep Learning",
    "LLM",
    "Data Analysis",
    "Power BI",
    "Tableau",
    "Excel",
    "Selenium",
    "Playwright",
    "Jest",
    "Pytest",
    "Figma",
    "REST",
    "Microservices",
]


# Skill names that are also ordinary words ("go", "rest", "excel") or single letters. They
# only count when written the way the skill is written ("Go", "REST", "C").
_STRICT_CASE = {"go", "r", "c", "rest", "excel", "swift", "dart", "ruby", "express"}


def mentions_term(term: str, text: str) -> bool:
    """Whole-word, case-insensitive match, except ambiguous names which must match case."""
    pattern = rf"(?<![\w+#.]){re.escape(term)}(?![\w+#])"
    if term.lower() in _STRICT_CASE:
        canonical = next((s for s in KNOWN_SKILLS if s.lower() == term.lower()), term)
        for m in re.finditer(rf"(?<![\w+#.]){re.escape(canonical)}(?![\w+#])", text):
            before = text[: m.start()].rstrip(" \t\"'(*-•")
            # "Go deep." / "Express yourself": capitalised only because a sentence starts.
            if before and before[-1] not in ".!?\n:":
                return True
        return False
    return re.search(pattern, text, re.I) is not None


def _covered(skill: str, listed: set[str]) -> bool:
    """ "React" adds nothing when the resume lists "React.js", nor "REST" with "REST APIs"."""
    return any(item == f"{skill}.js" or item.startswith(f"{skill} ") for item in listed)


def _find_phone(text: str) -> str:
    """The first number with a phone's digit count that isn't a run of years ("2020 - 2024")."""
    for m in _PHONE.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if 10 <= len(digits) <= 13 and not re.fullmatch(r"(?:(?:19|20)\d\d)+", digits):
            return m.group(0).strip()
    return ""


def heuristic_extract(text: str) -> ExtractionResult:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    email_match = _EMAIL.search(text)
    links = Links()
    for m in _URL.finditer(text):
        url = m.group(0).rstrip(".,;)")
        low = url.lower()
        if "@" in text[max(0, m.start() - 1) : m.start()]:
            continue  # domain part of an email address
        if "linkedin.com" in low and not links.linkedin:
            links.linkedin = url
        elif "github.com" in low and not links.github:
            links.github = url
    facts, listed_skills = facts_from_text(text)
    header, _ = split_sections(text)
    links.portfolio = header_portfolio(header)
    # The resume's own list first, then known skills mentioned anywhere else. Headings are left
    # out of the search because "E D U C A T I O N" would otherwise count as the skill "C".
    body = "\n".join(line for line in text.splitlines() if not heading_of(line))
    listed = {s.lower() for s in listed_skills}
    mentioned = [
        s for s in KNOWN_SKILLS if mentions_term(s, body) and not _covered(s.lower(), listed)
    ]
    facts.skills = merge_strings(listed_skills, mentioned)[:150]
    # The first short line without digits or '@' is usually the candidate's name.
    name = next(
        (ln for ln in lines[:5] if len(ln) < 60 and "@" not in ln and not re.search(r"\d", ln)),
        "",
    )
    return ExtractionResult(
        contact=Contact(
            full_name=name.title() if name.isupper() else name,
            email=email_match.group(0) if email_match else "",
            phone=_find_phone(text),
            location=header_location(header),
            links=links,
        ),
        facts=facts,
        suggested_roles=suggest_roles(facts),
    )


async def extract_facts(text: str, llm: LLMProvider | None) -> tuple[ExtractionResult, str]:
    """Returns the extraction and the method used ("llm:<provider>" or "heuristic")."""
    if llm is None:
        return heuristic_extract(text), "heuristic"
    prompt = f"Resume text:\n<resume>\n{text[:60_000]}\n</resume>"
    result = await llm.generate_json(system=SYSTEM_PROMPT, prompt=prompt, schema=ExtractionResult)
    return result, f"llm:{llm.name}"
