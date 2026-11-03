from app.appliers.answers import AnswerContext, build_plan, choice_for, pick_option
from app.appliers.form_reader import FormField
from app.models import Profile
from app.schemas.preferences import PreferencesData
from tests.matching_helpers import FACTS, make_job

PROFILE = Profile(full_name="Asha Verma", phone="+91 98765 43210", location="Pune, India",
                  links={"linkedin": "https://linkedin.com/in/asha", "github": "", "portfolio": ""},
                  availability="", work_authorization="", expected_stipend=None)  # fmt: skip


def plan(*fields: FormField, saved: dict[str, str] | None = None) -> dict[str, dict]:
    ctx = AnswerContext(PROFILE, FACTS, PreferencesData(graduation_year=2026, max_duration_months=6),
                        make_job(source="lever"), "asha@example.com", "Dear team", saved or {})  # fmt: skip
    return {i.label: i.to_dict() for i in build_plan(list(fields), ctx)}


def f(
    label: str, kind: str = "text", required: bool = True, options: list[str] | None = None
) -> FormField:
    return FormField(key=label, kind=kind, label=label, required=required, options=options or [])


def test_pick_option_prefers_whole_words() -> None:
    countries = ["British Indian Ocean Territory +246", "India +91", "Indonesia +62"]
    assert pick_option(countries, "India") == "India +91"
    assert pick_option(["Yes", "No"], "yes") == "Yes"
    assert pick_option(["Bachelor's degree", "Master's degree"], "PhD") is None


def test_identity_rules_only_apply_to_short_labels() -> None:
    p = plan(f("Phone"), f("What previous experience do you have in mobile?", "textarea"),
             f("Country", "combobox", options=["Indonesia +62", "India +91"]))  # fmt: skip
    assert p["Phone"]["value"] == "+91 98765 43210"
    assert p["What previous experience do you have in mobile?"]["status"] == "needs_answer"
    assert p["Country"]["value"] == "India +91"


def test_questions_that_only_the_student_can_answer() -> None:
    p = plan(
        f("Are you able to work from our Bangalore office for the duration of the internship?",
          "combobox", options=["Yes", "No"]),
        f("Will you now or in the future require visa sponsorship?", "radio", options=["Yes", "No"]),
        f("I agree to the privacy policy", "checkbox", options=["I agree to the privacy policy"]),
        f("What is the duration of internship you are available for?", "radio",
          options=["3 Months", "6 Months"]),
    )  # fmt: skip
    assert (
        p["Are you able to work from our Bangalore office for the duration of the internship?"][
            "status"
        ]
        == "needs_answer"
    )
    assert (
        p["Will you now or in the future require visa sponsorship?"]["note"]
        == "Only you can answer this."
    )
    assert p["I agree to the privacy policy"]["status"] == "needs_answer"
    assert p["What is the duration of internship you are available for?"]["value"] == "6 Months"


def test_demographics_and_source_defaults() -> None:
    p = plan(f("Gender", "select", options=["Male", "Female", "Decline to self-identify"]),
             f("Race", "select", required=False, options=["Asian", "White"]),
             f("How did you hear about this job?", "select", options=["LinkedIn", "Company Website", "Other"]))  # fmt: skip
    assert p["Gender"]["value"] == "Decline to self-identify" and p["Gender"]["source"] == "default"
    assert (
        p["Race"]["status"] == "skipped"
    )  # no decline option and optional: left blank, never guessed
    assert p["How did you hear about this job?"]["value"] == "Company Website"


def test_education_and_saved_answers() -> None:
    p = plan(f("Degree Type", "checkbox", options=["Undergraduate/Bachelors", "Master's", "PhD"]),
             f("When do you expect to graduate?", "textarea"),
             f("Are you authorized to work in India?", "select", options=["Yes", "No"]),
             saved={"are you authorized to work in india": "yes"})  # fmt: skip
    assert p["Degree Type"]["value"] == "Undergraduate/Bachelors"
    assert p["When do you expect to graduate?"]["value"] == "2026"
    assert p["Are you authorized to work in India?"]["value"] == "Yes"
    assert p["Are you authorized to work in India?"]["source"] == "saved"


def test_choice_mapping() -> None:
    consent = ["I agree to the privacy policy"]
    assert choice_for("checkbox", consent, "yes") == consent[0]
    assert choice_for("checkbox", consent, "no") == ""
    assert choice_for("select", ["Yes", "No"], "maybe") is None
    assert choice_for("checkbox", ["iOS", "Android"], "android; ios") == "Android; iOS"
