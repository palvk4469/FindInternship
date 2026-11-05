"""Eligibility from a listing's own words: a clear answer, and "not stated" stays honest."""

import pytest

from app.schemas.preferences import PreferencesData
from app.schemas.profile import Education, ProfileFacts
from app.services.matching.eligibility import (
    check_eligibility,
    required_branches,
    required_cgpa,
    required_percent,
    student_branches,
    student_cgpa,
)

PREFS = PreferencesData(graduation_year=2026)


def student(grade: str = "CGPA: 8.38 / 10", field: str = "Computer Science and Engineering",
            degree: str = "Bachelor of Technology") -> ProfileFacts:  # fmt: skip
    return ProfileFacts(
        education=[
            Education(institution="NIT", degree=degree, field=field, end="2028", grade=grade),
            Education(
                institution="School", degree="Class XII", field="CBSE", grade="Percentage: 83.6%"
            ),
        ]
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Minimum CGPA of 7.5 required.", 7.5),
        ("Candidates with 8 CGPA and above can apply.", 8.0),
        ("CGPA >= 6.5 throughout", 6.5),
        ("A CPI of 7.0+ is needed", 7.0),
        ("GPA: 3.5 on a 4 point scale", None),  # outside 4-10 isn't a 10-point cut-off
        ("No academic cut-off.", None),
    ],
)
def test_reads_a_cgpa_cutoff(text: str, expected: float | None) -> None:
    assert required_cgpa(text) == expected


def test_pronouns_and_words_are_not_branches() -> None:
    assert required_branches("Pursuing a degree? It helps if you can show me your work.") == set()
    assert required_branches("B.Tech students who like production systems, etc.") == set()
    assert required_branches("B.Tech students from CSE or IT.") == {"computer science or IT"}


def test_a_related_field_is_not_a_restriction() -> None:
    assert required_branches("A degree in computer science or a related field.") == set()
    assert (
        required_branches("A bachelor's in computer science or a related engineering field.")
        == set()
    )
    assert required_branches("Pursuing a degree in CS, math or other quantitative fields.") == set()
    assert (
        required_branches("Pursuing a Bachelor's in CS, math or an equivalent discipline.") == set()
    )
    assert required_branches("Only B.Tech CSE and IT students may apply.") == {
        "computer science or IT"
    }  # fmt: skip


def test_ai_is_a_topic_not_a_branch() -> None:
    assert required_branches("Pursuing a degree? You will test AI technologies with us.") == set()


def test_reads_percentages() -> None:
    assert required_percent("60% and above in B.Tech") == 60
    assert required_percent("Minimum 70% aggregate required") == 70
    assert required_percent("We grew 300% last year") is None


def test_student_values() -> None:
    assert student_cgpa(student()) == 8.38  # the degree, not the class XII percentage
    assert student_cgpa(student("CGPA 3.4/4")) == pytest.approx(8.5)
    assert student_cgpa(student("Percentage: 80%")) is None
    assert student_branches(student()) == {"computer science or IT"}
    assert student_branches(student(field="Mechanical Engineering")) == {"mechanical"}
    assert student_branches(student(field="")) == set()


def test_branch_rules() -> None:
    assert required_branches("B.Tech in CSE, IT or ECE.") == {
        "computer science or IT", "electronics"
    }  # fmt: skip
    assert required_branches("Open to any branch of engineering.") == set()
    assert required_branches("Work with React. The team loves music.") == set()


@pytest.mark.parametrize(
    ("description", "status", "needle"),
    [
        ("Open to the 2026 batch. Minimum CGPA 7.5. B.Tech CSE or IT.", "yes", "meets"),
        ("Minimum CGPA 9.0 required.", "no", "yours is 8.38"),
        ("B.Tech in Mechanical or Civil engineering.", "no", "looks different"),
        ("2024 and 2025 batch passouts only.", "no", "2024, 2025"),
        ("Minimum 70% aggregate required.", "unknown", "70%"),
        ("Build REST APIs with Python. Great mentoring.", "unknown", "doesn't say"),
    ],
)
def test_the_three_answers(description: str, status: str, needle: str) -> None:
    result = check_eligibility(description, student(), PREFS)
    assert result.status == status, result
    assert any(needle in n for n in result.notes), result.notes


def test_unknown_is_never_reported_as_qualifying() -> None:
    no_grade = ProfileFacts(education=[Education(institution="X", degree="B.Tech", field="CSE")])
    result = check_eligibility("Minimum CGPA 7.0.", no_grade, PREFS)
    assert result.status == "unknown" and "Add yours" in result.notes[0]
    assert check_eligibility("", student(), PREFS).status == "unknown"


def test_any_branch_does_not_block_a_mechanical_student() -> None:
    result = check_eligibility(
        "Any branch of B.Tech can apply. CGPA 7.0+.", student(field="Mechanical Engineering"), PREFS
    )
    assert result.status == "yes"
