"""People with work experience: years read from the resume, jobs at their level, form answers,
emails and interview prep that speak to them, while students see what they saw before."""

from datetime import date

import pytest

from app.appliers.answers import AnswerContext, build_plan
from app.appliers.form_reader import FormField
from app.models import Profile
from app.schemas.preferences import PreferencesData
from app.schemas.profile import Bullet, Education, Experience, ExtractionResult, ProfileFacts
from app.services import career
from app.services.matching.eligibility import check_eligibility
from app.services.matching.filters import hard_filter, years_asked
from app.services.outreach.draft import template
from app.services.resume.autofill import fill_preferences, job_types_for
from app.services.search import kind_matches, read_query
from app.sources.normalize import level_of
from tests.matching_helpers import make_job

TODAY = date(2026, 12, 8)


def job(title: str, company: str = "Acme", start: str = "", end: str = "",
        bullets: tuple[str, ...] = ()) -> Experience:  # fmt: skip
    return Experience(company=company, title=title, start=start, end=end,
                      bullets=[Bullet(text=b) for b in bullets])  # fmt: skip


def facts(*experience: Experience, grad: str = "2019", summary: str = "") -> ProfileFacts:
    return ProfileFacts(
        summary=summary, skills=["Python", "Go"], experience=list(experience),
        education=[Education(institution="NIT Test", degree="B.Tech", field="CSE", end=grad)],
    )  # fmt: skip


ENGINEER = facts(job("Backend Engineer", "Razorpay", "Jul 2021", "Present"),
                 job("Software Engineer", "Zoho", "Jun 2019", "Jun 2021"))  # fmt: skip


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Jun 2025", (2025, 6)),
        ("June, 2025", (2025, 6)),
        ("06/2025", (2025, 6)),
        ("2025-06", (2025, 6)),
        ("2025", (2025, 1)),
        ("Present", (2026, 12)),
        ("till date", (2026, 12)),
        ("soon", None),
    ],
)
def test_parse_month(text: str, expected: tuple[int, int] | None) -> None:
    assert career.parse_month(text, TODAY) == expected


def test_years_of_experience() -> None:
    assert career.years_of_experience(ENGINEER, TODAY) == 7
    overlapping = facts(job("Engineer", "A", "Jan 2020", "Dec 2023"),
                        job("Consultant", "B", "Jan 2022", "Jan 2024"))  # fmt: skip
    assert career.years_of_experience(overlapping, TODAY) == 4  # counted once
    gap = facts(job("Engineer", "A", "Jan 2018", "Jan 2020"),
                job("Engineer", "B", "Jan 2022", "Present"))  # fmt: skip
    assert career.years_of_experience(gap, TODAY) == 6  # 2 + 4 years 11 months, gap left out
    interned = facts(job("Backend Intern", "A", "May 2025", "Jul 2025"),
                     job("Placement Coordinator", "", "2024", "2025"), grad="2026")  # fmt: skip
    assert career.years_of_experience(interned, TODAY) == 0
    said = facts(job("Engineer", "A", bullets=("Led 5+ years of payments work",)),
                 summary="Backend engineer with 6+ years of experience in Go")  # fmt: skip
    assert career.years_of_experience(said, TODAY) == 6
    assert career.years_of_experience(facts(job("Engineer", "A", "soon", "")), TODAY) is None
    assert career.years_of_experience(facts(grad="2027"), TODAY) == 0


def test_stage() -> None:
    assert career.stage(PreferencesData(), ENGINEER, TODAY) == "experienced"
    assert career.stage(PreferencesData(), facts(grad="2027"), TODAY) == "student"
    assert career.stage(PreferencesData(), facts(grad="2026"), TODAY) == "fresher"
    assert career.stage(PreferencesData(experience_years=0), ENGINEER, TODAY) == "fresher"


@pytest.mark.parametrize(
    ("role", "description", "level"),
    [
        ("Software Engineer II", "", "mid"),
        ("Staff Engineer", "", "lead"),
        ("Member of Technical Staff", "", ""),  # unstated
        ("Member of Technical Staff", "4+ years of experience", "mid"),
        ("Senior Member of Technical Staff", "", "senior"),
        ("Engineering Manager", "", "senior"),
        ("Software Engineer", "3-5 years of experience", "mid"),
        ("Software Engineer", "6+ years building APIs", "senior"),
        ("Software Engineer", "10+ years of experience", "lead"),
    ],
)
def test_level_bands(role: str, description: str, level: str) -> None:
    assert level_of(role, description, "full_time") == level


def _ft(role: str, description: str = "", **kw: object) -> object:
    return make_job(role=role, description=description, job_type="full_time",
                    level=level_of(role, description, "full_time"), **kw)  # fmt: skip


@pytest.mark.parametrize(
    ("years", "shown"),
    [
        (0, {"Backend Engineer, New Grad", "Backend Engineer"}),
        (1, {"Backend Engineer, New Grad", "Backend Engineer", "Backend Engineer II"}),
        (4, {"Backend Engineer, New Grad", "Backend Engineer", "Backend Engineer II",
             "Senior Backend Engineer"}),
        (12, {"Backend Engineer, New Grad", "Backend Engineer", "Backend Engineer II",
              "Senior Backend Engineer", "Staff Backend Engineer"}),
    ],
)  # fmt: skip
def test_jobs_at_your_level(years: int, shown: set[str]) -> None:
    prefs = PreferencesData(roles=["Backend Engineer"], job_types=["full_time"],
                            experience_years=years)  # fmt: skip
    jobs = [_ft("Backend Engineer, New Grad"), _ft("Backend Engineer"), _ft("Backend Engineer II"),
            _ft("Senior Backend Engineer"), _ft("Staff Backend Engineer")]  # fmt: skip
    assert {j.role for j in jobs if hard_filter(j, prefs) is None} == shown  # type: ignore[attr-defined]


def test_a_stated_ask_beats_the_title() -> None:
    j = _ft("Backend Engineer", "Requires 5+ years of experience with Go.")
    assert years_asked(j) == 5  # type: ignore[arg-type]
    four = PreferencesData(job_types=["full_time"], experience_years=4)
    three = PreferencesData(job_types=["full_time"], experience_years=3)
    assert hard_filter(j, four) is None  # type: ignore[arg-type]
    assert hard_filter(j, three) == "experience"  # type: ignore[arg-type]


def test_eligibility_notes_speak_to_experience() -> None:
    four = PreferencesData(experience_years=4)
    close = check_eligibility("Requires 5 years of experience.", ENGINEER, four)
    assert close.status == "unknown" and "Asks for 5 years, and you have 4" in close.notes[0]
    fits = check_eligibility("3+ years of experience required.", ENGINEER, four)
    assert fits.status == "yes" and fits.notes == ["Fits your 4 years of experience"]
    fresher = check_eligibility("0-1 years of experience.", ENGINEER,
                                PreferencesData(experience_years=8))  # fmt: skip
    assert fresher.status == "unknown" and "Meant for freshers" in fresher.notes[0]
    student = check_eligibility("1 year of experience.", ENGINEER, PreferencesData())
    assert "Internships and projects can count" in student.notes[0]


def test_defaults_from_the_resume() -> None:
    assert job_types_for(2019, TODAY, experience_years=7) == ["full_time"]
    assert job_types_for(2028, TODAY, experience_years=0) == ["internship"]
    extraction = ExtractionResult.model_validate(
        {"contact": {}, "facts": ENGINEER.model_dump(),
         "suggested_roles": ["Backend Developer Intern"]}
    )  # fmt: skip
    prefs = fill_preferences({}, extraction)
    assert prefs["experience_years"] >= 7 and prefs["job_types"] == ["full_time"]
    assert prefs["roles"][:2] == ["Backend Engineer", "Software Engineer"]
    assert "Backend Developer" in prefs["roles"]  # no "Intern"
    # A number they changed stays.
    assert fill_preferences({"experience_years": 3}, extraction)["experience_years"] == 3


def test_experienced_kind() -> None:
    assert kind_matches(_ft("Senior Backend Engineer"), "experienced")  # type: ignore[arg-type]
    assert kind_matches(_ft("Backend Engineer"), "experienced")  # type: ignore[arg-type]
    assert not kind_matches(_ft("Backend Engineer, New Grad"), "experienced")  # type: ignore[arg-type]
    assert not kind_matches(make_job(), "experienced")
    assert read_query("experienced golang").kind == "experienced"
    assert read_query("fresher or experienced").kind == "full_time"


def _answers(f: ProfileFacts, profile: Profile, *labels: str, years: int | None = None
             ) -> dict[str, str]:  # fmt: skip
    ctx = AnswerContext(profile, f, PreferencesData(experience_years=years),
                        make_job(source="lever", job_type="full_time"), "a@example.com", "")  # fmt: skip
    fields = [FormField(key=x, kind="text", label=x, required=True) for x in labels]
    return {i.label: i.value for i in build_plan(fields, ctx)}


def test_form_answers_for_experienced_people() -> None:
    profile = Profile(full_name="Ravi Kumar", phone="", location="", links={}, availability="",
                      work_authorization="", expected_stipend=None, current_ctc=1_800_000,
                      expected_ctc=2_400_000, notice_period_days=60)  # fmt: skip
    a = _answers(ENGINEER, profile, "Current CTC", "Expected CTC", "Notice period",
                 "Total years of experience", "Current company")  # fmt: skip
    assert a == {"Current CTC": "₹18.0 LPA", "Expected CTC": "₹24.0 LPA",
                 "Notice period": "60 days", "Total years of experience": "7",
                 "Current company": "Razorpay"}  # fmt: skip
    between = facts(job("Backend Engineer", "Zoho", "Jun 2019", "Jun 2025"))
    blank = Profile(full_name="", phone="", location="", links={}, availability="",
                    work_authorization="", expected_stipend=None)  # fmt: skip
    a = _answers(between, blank, "Notice period", "Current company")
    assert a == {"Notice period": "Immediately", "Current company": ""}  # not "(student)"
    student = _answers(facts(grad="2027"), blank, "Current company")
    assert student["Current company"] == "NIT Test (student)"


def test_emails_and_prep_speak_to_their_level() -> None:
    draft = template(ENGINEER, "Stripe", None, None)
    assert "I'm a Backend Engineer at Razorpay, with 7 years of experience." in draft.body
    assert "interning" not in draft.body and draft.subject.startswith("Roles at Stripe")
    student = template(facts(grad="2027"), "Stripe", None, None)
    assert "I'm a B.Tech CSE student at NIT Test." in student.body
    assert student.subject.startswith("Internship at Stripe")


def test_unpaid_roles_are_not_jobs() -> None:
    """Volunteering and open source count for a resume, not as years of work or as a role to
    look for (seen in production: "UI/UX Design Volunteer" made a student "experienced")."""
    volunteer = facts(job("UI/UX Design Volunteer", "Design Club", "Jan 2023", "Present"),
                      job("Open Source Contributor", "GitHub", "2022", "Present"),
                      grad="2027")  # fmt: skip
    assert career.years_of_experience(volunteer, TODAY) == 0
    assert career.stage(PreferencesData(), volunteer, TODAY) == "student"
    extraction = ExtractionResult.model_validate(
        {"contact": {}, "facts": volunteer.model_dump(),
         "suggested_roles": ["Equal-Contribution Co-Author", "UI/UX Designer Intern"]}
    )  # fmt: skip
    roles = fill_preferences({}, extraction)["roles"]
    assert roles == ["UI/UX Designer"]  # graduating in 2027: fresher jobs too, so no "Intern"
