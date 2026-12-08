"""An interview prep pack, for when a company answers: built only from what we know is true.

The company's recent news (with links), what the role asks for against the student's confirmed
facts, the student's three strongest stories for this role, and likely questions with a hint for
each. No AI and nothing invented: missing skills are named so the student can be honest about them.
"""

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CompanySignal, Job
from app.schemas.profile import ProfileFacts
from app.services import career
from app.services.companies import guide_for
from app.services.matching.report import build_report
from app.services.resume.tailor import _relevance

STORIES = 3
_NUMBER = re.compile(r"\d")


@dataclass
class Story:
    title: str
    points: list[str]
    skills: list[str]
    hint: str


@dataclass
class Question:
    question: str
    hint: str


@dataclass
class PrepPack:
    company: str
    role: str = ""
    job_url: str = ""
    news: list[dict[str, Any]] = field(default_factory=list)
    open_roles: int = 0
    coverage: int | None = None
    matched: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    stories: list[Story] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    ask_them: list[str] = field(default_factory=list)
    hiring: dict[str, Any] | None = None  # how the company says it hires (content/companies.json)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def facts_text(facts: ProfileFacts) -> str:
    parts = [facts.summary, " ".join(facts.skills)]
    for p in facts.projects:
        parts += [p.name, " ".join(p.tech), *(b.text for b in p.bullets)]
    for e in facts.experience:
        parts += [e.title, e.company, *(b.text for b in e.bullets)]
    parts += [b.text for b in (*facts.achievements, *facts.certifications)]
    return "\n".join(x for x in parts if x)


def _stories(
    facts: ProfileFacts, context: str, wanted: list[str], experienced: bool = False
) -> list[Story]:
    candidates: list[tuple[int, Story]] = []
    low = context.lower()
    for p in facts.projects:
        if not p.bullets:
            continue
        text = " ".join([*p.tech, *(b.text for b in p.bullets)])
        skills = [t for t in p.tech if t.lower() in low] or [
            w for w in wanted if w.lower() in text.lower()
        ]
        story = Story(f"Project: {p.name}", [b.text for b in p.bullets[:3]], skills[:5], "")
        candidates.append((_relevance(text, context) + 3 * bool(_NUMBER.search(text)), story))
    for e in facts.experience:
        if not e.bullets:
            continue
        text = " ".join(b.text for b in e.bullets)
        skills = [w for w in wanted if w.lower() in text.lower()]
        # Jobs beat projects, and for someone experienced they're what interviewers ask about.
        bonus = 6 if experienced else 2
        candidates.append((_relevance(text, context) + 3 * bool(_NUMBER.search(text)) + bonus,
                           Story(f"{e.title} at {e.company}", [b.text for b in e.bullets[:3]],
                                 skills[:5], "")))  # fmt: skip
    candidates.sort(key=lambda c: -c[0])
    stories = [s for _, s in candidates[:STORIES]]
    for s in stories:
        has_number = any(_NUMBER.search(p) for p in s.points)
        s.hint = (
            "Tell it in four beats: the problem, what you did yourself, how (the tools), and the "
            + ("result, with the number." if has_number else "result. If you can measure it "
               "(users, speed, time saved), find the real number before the call.")
        )  # fmt: skip
    return stories


def _questions(company: str, role: str, matched: list[str], missing: list[str],
               stories: list[Story], news: list[dict[str, Any]],
               experienced: bool = False) -> list[Question]:  # fmt: skip
    first = stories[0].title.removeprefix("Project: ") if stories else ""
    if experienced:
        qs = [Question("Tell me about yourself.",
                       "Ninety seconds: what you do now, the result you're proudest of"
                       + (f" ({first})" if first else "") + ", and why this move.")]  # fmt: skip
    else:
        built = f" ({first})" if first else ""
        qs = [Question("Tell me about yourself.",
                       f"Ninety seconds: what you study, the one thing you built that fits this "
                       f"role{built}, and why this role.")]  # fmt: skip
    why = f"Why {company}?"
    if news:
        qs.append(
            Question(
                why,
                f'Mention what you read: "{news[0]["title"]}". Say what you\'d '
                "like to work on there, not just that they're growing.",
            )
        )
    else:
        qs.append(Question(why, "Read their site and product first. Name one thing they make "
                                "and why it interests you."))  # fmt: skip
    for skill in matched[:3]:
        story = next((s for s in stories if skill in s.skills), None)
        qs.append(Question(f"How have you used {skill}? Walk me through an example.",
                           f"Use {story.title.removeprefix('Project: ')}." if story else
                           "Pick a real example and be specific about your part."))  # fmt: skip
    if first:
        qs.append(Question(f"What was the hardest part of {first}, and how did you solve it?",
                           "One real problem, what you tried, what worked, what you'd do "
                           "differently."))  # fmt: skip
    for skill in missing[:2]:
        qs.append(Question(f"Have you worked with {skill}?",
                           "Be honest. Say what's closest that you have used, and how you'd "
                           "learn it in the first weeks."))  # fmt: skip
    if experienced:
        qs.append(
            Question(
                "Why are you looking to move, and why this role?",
                "Keep it forward-looking: what you want to do more of here, not what you "
                "dislike now.",
            )
        )
        return qs
    qs.append(
        Question(
            f"Why this {role or 'role'}, and what do you want to learn?",
            "Tie it to what you've built and the skill you want to grow next.",
        )
    )
    return qs


async def build(
    session: AsyncSession, facts: ProfileFacts, company: str, company_norm: str,
    job: Job | None, now: datetime,
) -> PrepPack:  # fmt: skip
    signals = await session.scalars(
        select(CompanySignal).where(CompanySignal.company_norm == company_norm,
                                    CompanySignal.published_at > now - timedelta(days=365))
        .order_by(CompanySignal.published_at.desc()).limit(3)
    )  # fmt: skip
    news = [{"title": s.title, "url": s.url, "kind": s.kind, "source": s.source,
             "published_at": s.published_at.isoformat()} for s in signals]  # fmt: skip
    open_roles = await session.scalar(
        select(func.count()).where(Job.company_norm == company_norm, Job.status == "open",
                                   Job.duplicate_of.is_(None))
    )  # fmt: skip
    job_parts = [job.role, " ".join(job.skills), job.description] if job else []
    context = "\n".join([company, *job_parts])
    pack = PrepPack(company=company, role=job.role if job else "", job_url=job.url if job else "",
                    news=news, open_roles=open_roles or 0)  # fmt: skip
    wanted: list[str] = []
    if job:
        report = build_report(f"{job.role}\n{' '.join(job.skills)}\n{job.description}",
                              facts_text(facts))  # fmt: skip
        wanted = report.job_terms
        pack.coverage, pack.matched, pack.missing = report.coverage, report.matched, report.missing
    experienced = career.stage_of(facts) == "experienced"
    pack.stories = _stories(facts, context, wanted, experienced)
    pack.questions = _questions(company, pack.role, pack.matched, pack.missing, pack.stories,
                                news, experienced)  # fmt: skip
    if experienced:
        pack.ask_them = [
            "What would success look like in this role after six months?",
            "How is the team structured, and who would I work with most?",
            "What's the biggest challenge the team is working on this year?",
        ]
    else:
        newcomers = "interns" if not job or job.job_type == "internship" else "new graduates"
        pack.ask_them = [
            "What would I work on in the first month, and who would I work with?",
            f"What do the best {newcomers} here do differently?",
            f"How do {newcomers} get feedback, and how often?",
        ]
    if guide := guide_for(company_norm, now.date()):
        pack.hiring = guide.model_dump(mode="json")
    if news and news[0]["kind"] == "funding":
        pack.ask_them.insert(0, "What changes for the team after the new funding?")
    return pack
