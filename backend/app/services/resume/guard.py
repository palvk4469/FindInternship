"""Keep tailored resumes and cover letters truthful.

The LLM may select, reorder and rephrase the student's facts. Anything it adds is caught
here and reverted to the student's own wording:
- a bullet that cites an unknown fact, or a fact from another entry, is dropped;
- a rephrased bullet that introduces a number, or a technology/skill not in the original, is
  replaced by the original text;
- skills not in the profile are removed;
- summary and cover-letter sentences with numbers or skills not found in the facts are
  removed (and the cover letter falls back to a plain template if too much is removed).
"""

import re
from dataclasses import dataclass, field

from app.schemas.profile import Bullet, ProfileFacts
from app.schemas.tailoring import GuardIssue, TailoredBullet, TailoredContent, TailoredItem
from app.services.resume.extract import KNOWN_SKILLS, mentions_term

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_LEARNING = re.compile(
    r"\b(learn|learning|explore|exploring|eager|excited to|keen to|interested in|curious|"
    r"would love to|hope to|look forward)\b",
    re.I,
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def _issue(where: str, problem: str, action: str) -> GuardIssue:
    return GuardIssue(where=where, problem=problem, action=action)


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUMBER.findall(text)}


def _term_in(term: str, text: str) -> bool:
    return mentions_term(term, text)


@dataclass
class FactIndex:
    facts: ProfileFacts
    vocabulary: set[str] = field(default_factory=set)  # every tech/skill term we can recognise
    all_text: str = ""
    allowed_skills: dict[str, str] = field(default_factory=dict)  # lower -> canonical

    @classmethod
    def build(cls, facts: ProfileFacts, job_skills: list[str]) -> "FactIndex":
        idx = cls(facts=facts)
        parts = [facts.summary, *facts.skills, *facts.languages]
        for e in facts.experience:
            parts += [e.company, e.title, e.location, *(b.text for b in e.bullets)]
        for p in facts.projects:
            parts += [p.name, *p.tech, *(b.text for b in p.bullets)]
        for ed in facts.education:
            parts += [ed.institution, ed.degree, ed.field, ed.grade, ed.start, ed.end]
        parts += [a.text for a in facts.achievements] + [c.text for c in facts.certifications]
        idx.all_text = "\n".join(p for p in parts if p)
        for s in [*facts.skills, *(t for p in facts.projects for t in p.tech)]:
            idx.allowed_skills.setdefault(s.strip().lower(), s.strip())
        idx.vocabulary = {
            t.lower() for t in [*KNOWN_SKILLS, *job_skills, *idx.allowed_skills] if len(t) > 1
        }
        return idx

    def unknown_terms(self, text: str, allowed_text: str) -> list[str]:
        return [t for t in self.vocabulary if _term_in(t, text) and not _term_in(t, allowed_text)]

    def new_numbers(self, text: str, allowed_text: str) -> set[str]:
        return _numbers(text) - _numbers(allowed_text)


def _guard_items(
    kind: str,
    items: list[TailoredItem],
    sources: dict[str, tuple[list[Bullet], str]],
    idx: FactIndex,
    issues: list[GuardIssue],
) -> list[TailoredItem]:
    out: list[TailoredItem] = []
    seen: set[str] = set()
    for item in items:
        if item.source_id not in sources or item.source_id in seen:
            issues.append(_issue(kind, f"Unknown entry {item.source_id!r}", "removed"))
            continue
        seen.add(item.source_id)
        originals, context = sources[item.source_id]
        by_id = {b.id: b for b in originals}
        bullets: list[TailoredBullet] = []
        used: set[str] = set()
        for b in item.bullets:
            original = by_id.get(b.source_id)
            if original is None or b.source_id in used:
                issues.append(_issue(kind, "Line not from your profile", "removed"))
                continue
            used.add(b.source_id)
            allowed = f"{original.text}\n{context}"
            text = " ".join(b.text.split())
            problem = ""
            if idx.new_numbers(text, original.text):
                problem = (
                    f"Added numbers ({', '.join(sorted(idx.new_numbers(text, original.text)))})"
                )
            elif terms := idx.unknown_terms(text, allowed):
                problem = f"Added {', '.join(sorted(terms)[:3])}"
            elif not (10 <= len(text) <= max(300, 2 * len(original.text))):
                problem = "Rewrite was too short or too long"
            if problem:
                issues.append(_issue(kind, problem, "kept your original wording"))
                text = original.text
            bullets.append(TailoredBullet(source_id=b.source_id, text=text))
        if not bullets:
            bullets = [TailoredBullet(source_id=o.id, text=o.text) for o in originals]
        out.append(TailoredItem(source_id=item.source_id, bullets=bullets))
    return out


def guard_content(
    content: TailoredContent, facts: ProfileFacts, job_skills: list[str]
) -> tuple[TailoredContent, list[GuardIssue]]:
    idx = FactIndex.build(facts, job_skills)
    issues: list[GuardIssue] = []

    skills: list[str] = []
    for s in content.skills:
        canonical = idx.allowed_skills.get(s.strip().lower())
        if canonical is None:
            issues.append(_issue("skills", f"{s!r} isn't in your profile", "removed"))
        elif canonical not in skills:
            skills.append(canonical)
    for s in idx.allowed_skills.values():  # never drop a real skill entirely
        if s not in skills:
            skills.append(s)

    experience = _guard_items(
        "experience",
        content.experience,
        {e.id: (e.bullets, f"{e.title} {e.company}") for e in facts.experience},
        idx,
        issues,
    )
    if not experience and facts.experience:
        experience = [
            TailoredItem(
                source_id=e.id,
                bullets=[TailoredBullet(source_id=b.id, text=b.text) for b in e.bullets],
            )
            for e in facts.experience
        ]
    projects = _guard_items(
        "projects",
        content.projects,
        {p.id: (p.bullets, f"{p.name} {' '.join(p.tech)}") for p in facts.projects},
        idx,
        issues,
    )

    summary = " ".join(content.summary.split())
    if summary:
        bad_numbers = idx.new_numbers(summary, idx.all_text)
        bad_terms = idx.unknown_terms(summary, idx.all_text)
        if bad_numbers or bad_terms or len(summary) > 600:
            issues.append(
                _issue("summary", "Mentioned things not in your profile", "used your own summary")
            )
            summary = facts.summary

    def known(ids: list[str], pool: set[str]) -> list[str]:
        return list(dict.fromkeys(i for i in ids if i in pool))

    education = known(content.education_ids, {e.id for e in facts.education}) or [
        e.id for e in facts.education
    ]
    return (
        TailoredContent(
            summary=summary,
            skills=skills,
            experience=experience,
            projects=projects,
            education_ids=education,
            achievement_ids=known(content.achievement_ids, {a.id for a in facts.achievements}),
            certification_ids=known(
                content.certification_ids, {c.id for c in facts.certifications}
            ),
        ),
        issues,
    )


def guard_cover_letter(
    paragraphs: list[str], facts: ProfileFacts, job_text: str, job_skills: list[str]
) -> tuple[list[str], list[GuardIssue], float]:
    """Drop sentences that claim unsupported numbers or skills. Returns the cleaned paragraphs,
    issues, and the fraction of sentences removed."""
    idx = FactIndex.build(facts, job_skills)
    allowed = f"{idx.all_text}\n{job_text}"
    issues: list[GuardIssue] = []
    total = removed = 0
    out: list[str] = []
    for para in paragraphs:
        kept = []
        for sentence in _SENTENCE.split(" ".join(para.split())):
            if not sentence:
                continue
            total += 1
            terms = idx.unknown_terms(sentence, idx.all_text)
            # Mentioning a skill you *want to learn* is fine; claiming one isn't.
            claims_skill = bool(terms) and not _LEARNING.search(sentence)
            if idx.new_numbers(sentence, allowed) or claims_skill:
                removed += 1
                issues.append(
                    _issue("cover letter", f"Unsupported claim: {sentence[:80]}", "removed")
                )
                continue
            kept.append(sentence)
        if kept:
            out.append(" ".join(kept))
    return out, issues, (removed / total if total else 1.0)
