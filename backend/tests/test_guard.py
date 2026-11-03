from app.schemas.tailoring import TailoredBullet, TailoredContent, TailoredItem
from app.services.resume.guard import guard_content, guard_cover_letter
from tests.matching_helpers import FACTS


def item(source_id: str, *bullets: tuple[str, str]) -> TailoredItem:
    return TailoredItem(
        source_id=source_id, bullets=[TailoredBullet(source_id=b, text=t) for b, t in bullets]
    )


def test_guard_reverts_invented_details() -> None:
    content = TailoredContent(
        summary="Backend developer with 3 years of Kubernetes experience.",
        skills=["Python", "Kubernetes", "fastapi"],
        experience=[
            item(
                "exp_1",
                ("b_1", "Designed FastAPI and PostgreSQL REST APIs used by 2k daily users"),  # ok
                ("b_2", "Wrote unit tests that cut production bugs by 40%"),  # new number
                ("b_9", "Led a team of five engineers"),  # not a real bullet
            ),
            item("exp_404", ("b_1", "Fake job")),  # not a real entry
        ],
        projects=[
            item("prj_1", ("b_3", "Real-time chat for 500+ students using Kafka"))
        ],  # new tech
    )
    clean, issues = guard_content(content, FACTS, ["Kubernetes", "Kafka"])
    assert clean.summary == FACTS.summary
    assert "Kubernetes" not in clean.skills and clean.skills[:2] == ["Python", "FastAPI"]
    assert "React" in clean.skills  # real skills are never dropped
    exp = clean.experience
    assert len(exp) == 1 and [b.source_id for b in exp[0].bullets] == ["b_1", "b_2"]
    assert exp[0].bullets[0].text.startswith("Designed")  # an honest rephrase survives
    assert exp[0].bullets[1].text == "Wrote unit tests that cut production bugs"
    assert clean.projects[0].bullets[0].text == "Real-time chat for 500+ students using WebSockets"
    problems = " ".join(i.problem for i in issues)
    assert "40" in problems and "kafka" in problems.lower() and "exp_404" in problems
    assert clean.education_ids == ["edu_1"]  # defaults to all education


def test_cover_letter_guard() -> None:
    paragraphs = [
        "I'm excited to apply for the Backend Intern role at Acme Labs.",
        "I built REST APIs with FastAPI and PostgreSQL. I have 3 years of Kubernetes experience. "
        "I'm eager to learn Kubernetes on the job.",
    ]
    out, issues, removed = guard_cover_letter(
        paragraphs, FACTS, "Backend Intern Acme", ["Kubernetes"]
    )
    joined = " ".join(out)
    assert "3 years" not in joined and "eager to learn Kubernetes" in joined
    assert len(issues) == 1 and 0 < removed < 0.4


def test_plain_english_is_not_a_skill_claim() -> None:
    out, issues, _ = guard_cover_letter(
        ["I'd love to go further with backend work and give it a rest-free effort."],
        FACTS, "Backend Intern", [],
    )  # fmt: skip
    assert issues == [] and out
