"""Filling a student's details from their resume, with and without AI."""

import asyncio
from datetime import date
from types import SimpleNamespace

import httpx
import openai
import pytest
from google.genai import errors as genai_errors
from httpx import AsyncClient

from app.config import get_settings
from app.models import UserSettings
from app.schemas.preferences import PreferencesData
from app.schemas.profile import Contact, ExtractionResult, ProfileFacts
from app.security import encrypt_secret
from app.services.llm import (
    LLMBusyError,
    LLMError,
    LLMQuotaError,
    _SharedKey,
    gemini,
    get_llm,
    get_matching_llm,
)
from app.services.llm.openai_compat import OpenAICompatProvider
from app.services.resume.autofill import (
    fill_preferences,
    graduation_year,
    job_types_for,
    suggest_roles,
)
from app.services.resume.extract import heuristic_extract
from app.services.resume.pdf import lines_from_words
from tests.conftest import make_pdf
from tests.test_resumes import upload

BULLETED = """Asha Verma
Bengaluru, Karnataka | asha@example.com | +91 98765 43210
linkedin.com/in/asha | github.com/asha | https://asha.dev
SUMMARY
Final-year student who builds backend systems.
EDUCATION
National Institute of Technology Karnataka 2022 - 2026
B.Tech in Computer Science and Engineering CGPA: 8.6/10
Delhi Public School, Bengaluru 2020 - 2022
Class XII (CBSE) 94.2%
EXPERIENCE
Backend Intern | Acme Labs | Bengaluru May 2025 - Jul 2025
• Built REST APIs with FastAPI serving 2k daily users
• Cut report time by 40% by caching queries in Redis and rewriting
the slowest database joins
Web Development Intern, Blue Finch Jan 2025 - Mar 2025
• Shipped the admin dashboard
PROJECTS
Campus Connect | React, Node.js, MongoDB
• Real-time chat for 500+ students
Tech Stack: Socket.IO, Docker
Price Tracker - github.com/asha/tracker
• Scrapes prices daily and sends alerts
TECHNICAL SKILLS
Languages: Python, JavaScript, C++
Tools: Git, Docker, Kubernetes, Grafana
ACHIEVEMENTS
• Winner, Smart India Hackathon 2024
• Top 1% in JEE Main
CERTIFICATIONS
AWS Certified Cloud Practitioner
LANGUAGES
English, Hindi
"""

SPACED_HEADINGS = """RAHUL NAIR
Pune, Maharashtra    rahul@example.com
E D U C A T I O N
B.E. Mechanical Engineering, Pune Institute of Technology, 2021 - 2025, 78%
W O R K  E X P E R I E N C E
Data Analyst Intern at Orbit Analytics
June 2024 - Aug 2024
Built weekly dashboards in Power BI
Automated reports with Pandas and SQL.
"""


def test_reads_every_section() -> None:
    result = heuristic_extract(BULLETED)
    assert result.contact.full_name == "Asha Verma"
    assert result.contact.location == "Bengaluru, Karnataka"
    assert result.contact.phone == "+91 98765 43210"
    assert result.contact.links.portfolio == "https://asha.dev"

    facts = result.facts
    assert facts.summary.startswith("Final-year student")
    college, school = facts.education
    assert college.institution == "National Institute of Technology Karnataka"
    assert college.degree == "B.Tech" and college.field == "Computer Science and Engineering"
    assert (college.start, college.end) == ("2022", "2026")
    assert "8.6/10" in college.grade
    assert school.institution == "Delhi Public School, Bengaluru" and "94.2" in school.grade

    backend, web = facts.experience
    assert (backend.title, backend.company) == ("Backend Intern", "Acme Labs")
    assert backend.location == "Bengaluru"
    assert (backend.start, backend.end) == ("May 2025", "Jul 2025")
    assert len(backend.bullets) == 2
    assert backend.bullets[1].text.endswith("rewriting the slowest database joins")
    assert (web.title, web.company) == ("Web Development Intern", "Blue Finch")

    campus, tracker = facts.projects
    assert campus.name == "Campus Connect"
    assert set(campus.tech) == {"React", "Node.js", "MongoDB", "Socket.IO", "Docker"}
    assert [b.text for b in campus.bullets] == ["Real-time chat for 500+ students"]
    assert tracker.name == "Price Tracker" and tracker.link == "github.com/asha/tracker"

    assert [b.text for b in facts.achievements] == [
        "Winner, Smart India Hackathon 2024",
        "Top 1% in JEE Main",
    ]
    assert [b.text for b in facts.certifications] == ["AWS Certified Cloud Practitioner"]
    assert facts.languages == ["English", "Hindi"]
    assert {"Python", "Grafana", "Kubernetes"} <= set(facts.skills)  # Grafana isn't a known skill
    assert "Languages" not in facts.skills


def test_other_layouts() -> None:
    result = heuristic_extract(SPACED_HEADINGS)
    assert result.contact.full_name == "Rahul Nair"
    edu = result.facts.education[0]
    assert edu.institution == "Pune Institute of Technology"
    assert edu.degree == "B.E." and edu.field == "Mechanical Engineering"
    assert edu.end == "2025" and "78%" in edu.grade
    job = result.facts.experience[0]
    assert (job.title, job.company) == ("Data Analyst Intern", "Orbit Analytics")
    assert (job.start, job.end) == ("June 2024", "Aug 2024")
    assert [b.text for b in job.bullets][0].startswith("Built weekly dashboards")
    assert not {"C", "R"} & set(result.facts.skills)  # letters from the spaced-out headings
    assert result.contact.phone == ""  # "2021 - 2025" isn't a phone number


@pytest.mark.parametrize(
    "text",
    ["9876543210", "+91-98765-43210", "(+91) 98765 43210", "098765 43210", "+1 415 555 2671"],
)
def test_phone_formats(text: str) -> None:
    assert heuristic_extract(f"Asha\nCall {text} today").contact.phone.endswith(text[-4:])


GLUED = """Maya Rao
EDUCATION
National Institute of Technology, Goa2024 – 2028
Bachelor of Technology in Computer Science CGPA: 9.12
Class X (CBSE)– Vidya Mandir, Percentage: 95.00% 2021
EXPERIENCE
Tech Mahindra Foundation, Pune
Software Engineer Intern January 2025 – March 2025
• Built a service that handles uploads and
Retries failed jobs without losing data
PROJECTS
Quick Notes – A note-taking app for students
React | TypeScript | SQLite
• Syncs across devices
"""


def test_layouts_found_on_real_resumes() -> None:
    facts = heuristic_extract(GLUED).facts
    college, school = facts.education
    assert college.institution == "National Institute of Technology, Goa"
    assert (college.start, college.end) == ("2024", "2028")
    assert college.degree.startswith("Bachelor of Technology")
    assert college.field == "Computer Science"
    assert school.institution == "Vidya Mandir" and school.end == "2021"
    job = facts.experience[0]
    assert job.company == "Tech Mahindra Foundation, Pune"
    assert job.title == "Software Engineer Intern" and job.end == "March 2025"
    assert [b.text for b in job.bullets] == [
        "Built a service that handles uploads and Retries failed jobs without losing data"
    ]
    project = facts.projects[0]
    assert project.name == "Quick Notes"
    assert project.tech == ["React", "TypeScript", "SQLite"]
    assert [b.text for b in project.bullets] == [
        "A note-taking app for students",
        "Syncs across devices",
    ]


SECOND_BLOCK = """Vinod Rao
EXPERIENCE
OriginBots Robotics Private Limited   Lucknow, Uttar Pradesh
Software Engineering Intern   January 2026 – April 2026
• Built the product section end-to-end using React
Reusable components and REST API integration
PROJECTS
PYQ Portal – Question Paper Archive   Live Demo
TypeScript | Next.js | Fastify
• Built a question paper archive for students
Worker and one-click downloads.
TrackIt – SAP Transport Governance Platform   Live Demo
TypeScript | Redis | BullMQ
• Built a governance platform
LEADERSHIP
President, Coding Club   2026 – Present
• Lead a community of 100+ students
TECHNICAL SKILLS
Frontend:React.js, Next.js
Backend:Express.js, REST APIs
"""


def test_project_blocks_links_and_leadership() -> None:
    result = heuristic_extract(SECOND_BLOCK)
    facts = result.facts
    portal, trackit = facts.projects
    assert portal.name == "PYQ Portal – Question Paper Archive"
    assert portal.tech == ["TypeScript", "Next.js", "Fastify"]
    assert portal.bullets[0].text.endswith("for students Worker and one-click downloads.")
    assert trackit.name == "TrackIt – SAP Transport Governance Platform"
    assert trackit.tech == ["TypeScript", "Redis", "BullMQ"]
    intern, president = facts.experience
    assert intern.company == "OriginBots Robotics Private Limited"
    assert intern.location == "Lucknow, Uttar Pradesh"
    assert (president.title, president.company) == ("President", "Coding Club")
    assert president.end == "Present"
    assert {"React.js", "Express.js", "REST APIs"} <= set(facts.skills)
    assert not {"React", "Express", "REST"} & set(facts.skills)  # already listed
    assert intern.bullets[0].text.endswith("Reusable components and REST API integration")
    assert "President" not in result.suggested_roles  # a club role, not a job to apply for


def test_coding_profiles_are_not_a_portfolio() -> None:
    text = "Asha\nleetcode.com/u/asha | github.com/asha\nEDUCATION\nX University 2024 - 2028"
    assert heuristic_extract(text).contact.links.portfolio == ""


def test_lines_from_words_keeps_gaps_order_and_columns() -> None:
    def word(text: str, x0: float, x1: float, top: float) -> dict[str, object]:
        return {"text": text, "x0": x0, "x1": x1, "top": top}

    lines = lines_from_words(
        [
            word("serving", 10, 40, 100),
            word("users", 42, 60, 100),  # only a visual gap: bold text starts here
            word("Lucknow", 300, 340, 100),  # right-aligned column
            word("next", 10, 30, 112),
            word("left", 10, 20, 124),
            word("right", 300, 320, 40),  # stream continues in another column, higher up
        ]
    )
    assert lines == ["serving users   Lucknow", "next", "left", "right"]


async def test_gemini_retries_when_busy_then_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini, "RETRY_DELAYS", (0.0, 0.0))
    provider = gemini.GeminiProvider("key")
    calls: list[str] = []

    async def busy_then_ok(*, model: str, contents: str, config: object) -> object:
        calls.append(model)
        if len(calls) <= 3:
            raise genai_errors.ServerError(503, {"error": {"message": "high demand"}})
        return SimpleNamespace(
            text=ExtractionResult(contact=Contact(), facts=ProfileFacts()).model_dump_json()
        )

    monkeypatch.setattr(provider._client.aio.models, "generate_content", busy_then_ok)
    result = await provider.generate_json(system="s", prompt="p", schema=ExtractionResult)
    assert isinstance(result, ExtractionResult)
    assert calls == [gemini.DEFAULT_MODEL] * 3 + [gemini.FALLBACK_MODEL]


async def test_gemini_missing_model_falls_back_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = gemini.GeminiProvider("key")
    calls: list[str] = []

    async def retired_then_ok(*, model: str, contents: str, config: object) -> object:
        calls.append(model)
        if model == gemini.DEFAULT_MODEL:
            raise genai_errors.ClientError(404, {"error": {"message": "not found"}})
        return SimpleNamespace(
            text=ExtractionResult(contact=Contact(), facts=ProfileFacts()).model_dump_json()
        )

    monkeypatch.setattr(provider._client.aio.models, "generate_content", retired_then_ok)
    await provider.generate_json(system="s", prompt="p", schema=ExtractionResult)
    assert calls == [gemini.DEFAULT_MODEL, gemini.FALLBACK_MODEL]


async def test_gemini_that_hangs_moves_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini, "REQUEST_TIMEOUT", 0.01)
    provider = gemini.GeminiProvider("key")
    calls: list[str] = []

    async def hangs_then_ok(*, model: str, contents: str, config: object) -> object:
        calls.append(model)
        if model == gemini.DEFAULT_MODEL:
            await asyncio.sleep(1)
        return SimpleNamespace(
            text=ExtractionResult(contact=Contact(), facts=ProfileFacts()).model_dump_json()
        )

    monkeypatch.setattr(provider._client.aio.models, "generate_content", hangs_then_ok)
    await provider.generate_json(system="s", prompt="p", schema=ExtractionResult)
    assert calls == [gemini.DEFAULT_MODEL, gemini.FALLBACK_MODEL]  # no retries of a hung model

    # A chosen model with no lite fallback fails, so the next shared provider can answer.
    custom = gemini.GeminiProvider("key", "gemini-3.8-flash")

    async def always_hangs(*, model: str, contents: str, config: object) -> object:
        await asyncio.sleep(1)

    monkeypatch.setattr(custom._client.aio.models, "generate_content", always_hangs)
    with pytest.raises(LLMError, match="in time"):
        await custom.generate_json(system="s", prompt="p", schema=ExtractionResult)


async def test_gemini_spent_quota_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = gemini.GeminiProvider("key")
    calls: list[str] = []

    async def spent(*, model: str, contents: str, config: object) -> object:
        calls.append(model)
        raise genai_errors.ClientError(429, {"error": {"message": "quota"}})

    monkeypatch.setattr(provider._client.aio.models, "generate_content", spent)
    with pytest.raises(LLMQuotaError):
        await provider.generate_json(system="s", prompt="p", schema=ExtractionResult)
    assert len(calls) == 1


def test_invents_nothing_from_text_without_sections() -> None:
    result = heuristic_extract("Asha Verma\nI like Python and long walks on the beach.\n" * 3)
    facts = result.facts
    assert not (facts.education or facts.experience or facts.projects or facts.achievements)
    assert facts.skills == ["Python"]


def test_role_suggestions_come_from_the_resume() -> None:
    facts = heuristic_extract(BULLETED).facts
    roles = suggest_roles(facts)
    assert roles[0] == "Backend Intern"
    assert "Full Stack Developer Intern" in roles and len(roles) <= 5
    assert suggest_roles(ProfileFacts()) == []
    assert suggest_roles(ProfileFacts(skills=["Python"])) == ["Software Engineer Intern"]


def test_graduation_year_skips_school() -> None:
    assert graduation_year(heuristic_extract(BULLETED).facts) == 2026
    assert graduation_year(ProfileFacts()) is None


def _extraction(end: str) -> ExtractionResult:
    return ExtractionResult.model_validate(
        {
            "contact": {},
            "facts": {
                "skills": ["Python"] * 1 + [f"S{i}" for i in range(20)],
                "education": [{"institution": "X", "end": end}],
            },
            "suggested_roles": ["Data Analyst Intern"],
        }
    )


def test_preferences_only_fill_blanks() -> None:
    later = date.today().year + 3  # still studying: internships only
    filled = PreferencesData.model_validate(fill_preferences({}, _extraction(str(later))))
    assert filled.roles == ["Data Analyst Intern"] and filled.graduation_year == later
    assert filled.job_types == ["internship"]
    assert len(filled.keywords) == 10
    assert filled.mode == "review" and filled.locations == []

    mine = {"roles": ["My Role"], "keywords": ["mine"], "graduation_year": 2030,
            "job_types": ["full_time"]}  # fmt: skip
    kept = PreferencesData.model_validate(fill_preferences(mine, _extraction(str(later))))
    assert kept.roles == ["My Role"] and kept.keywords == ["mine"] and kept.graduation_year == 2030
    assert kept.job_types == ["full_time"]  # chosen before: never changed


def test_final_years_also_get_fresher_jobs() -> None:
    now = date.today().year
    filled = PreferencesData.model_validate(fill_preferences({}, _extraction(str(now))))
    assert filled.job_types == ["internship", "full_time"]
    assert filled.roles == ["Data Analyst"]  # matches internships and jobs alike
    assert job_types_for(2027, date(2026, 12, 8)) == ["internship", "full_time"]
    assert job_types_for(2028, date(2026, 12, 8)) == ["internship"]
    assert job_types_for(2024, date(2026, 12, 8)) == ["internship", "full_time"]
    assert job_types_for(None) == ["internship"]


PDF_LINES = [line for line in BULLETED.replace("•", "-").splitlines() if line]


async def test_upload_fills_profile_and_preferences(user_client: AsyncClient) -> None:
    resume = (await upload(user_client, make_pdf(PDF_LINES))).json()
    await user_client.post(f"/api/resumes/{resume['id']}/extract")
    profile = (await user_client.post(f"/api/resumes/{resume['id']}/merge")).json()

    assert profile["full_name"] == "Asha Verma" and profile["location"] == "Bengaluru, Karnataka"
    assert profile["links"]["portfolio"] == "https://asha.dev"
    assert profile["links"]["github"] == "https://github.com/asha"  # written without a scheme
    assert profile["facts"]["education"][0]["degree"] == "B.Tech"
    assert len(profile["facts"]["experience"]) == 2
    assert profile["facts_confirmed_at"] is None  # the student still confirms

    prefs = (await user_client.get("/api/preferences")).json()
    assert prefs["roles"] and prefs["graduation_year"] == 2026 and prefs["mode"] == "review"
    me = (await user_client.get("/api/auth/me")).json()
    assert me["onboarding"]["profile"] and me["onboarding"]["preferences"]
    assert not me["onboarding"]["facts_confirmed"]
    listed = (await user_client.get("/api/resumes")).json()
    assert listed[0]["extraction_method"] == "heuristic"


@pytest.fixture
def fake_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeLLM:
        name = "fake"

        async def generate_json(self, *, system: str, prompt: str, schema: type) -> object:
            return ExtractionResult.model_validate(
                {
                    "contact": {"full_name": "Asha Verma"},
                    "facts": {
                        "experience": [{"company": "Acme Labs Pvt", "title": "Backend Intern"}],
                    },
                }
            )

    monkeypatch.setattr("app.api.resumes.get_llm", lambda _settings: FakeLLM())


async def _read_basic(client: AsyncClient) -> str:
    resume = (await upload(client, make_pdf(PDF_LINES))).json()
    await client.post(f"/api/resumes/{resume['id']}/extract", params={"method": "basic"})
    await client.post(f"/api/resumes/{resume['id']}/merge")
    return resume["id"]


async def _read_ai(client: AsyncClient, resume_id: str) -> dict:
    await client.post(f"/api/resumes/{resume_id}/extract")
    return (await client.post(f"/api/resumes/{resume_id}/merge")).json()


async def test_ai_reread_replaces_the_basic_read(user_client: AsyncClient, fake_ai: None) -> None:
    resume_id = await _read_basic(user_client)
    profile = await _read_ai(user_client, resume_id)
    assert [e["company"] for e in profile["facts"]["experience"]] == ["Acme Labs Pvt"]
    listed = (await user_client.get("/api/resumes")).json()
    assert listed[0]["extraction_method"] == "llm:fake"


async def test_ai_reread_keeps_hand_edits(user_client: AsyncClient, fake_ai: None) -> None:
    resume_id = await _read_basic(user_client)
    facts = (await user_client.get("/api/profile")).json()["facts"]
    facts["skills"].append("Typed By Hand")
    await user_client.put("/api/profile/facts", json={"facts": facts})
    profile = await _read_ai(user_client, resume_id)
    assert "Typed By Hand" in profile["facts"]["skills"]
    assert "Blue Finch" in {e["company"] for e in profile["facts"]["experience"]}


async def test_ai_reread_keeps_confirmed_facts(user_client: AsyncClient, fake_ai: None) -> None:
    resume_id = await _read_basic(user_client)
    facts = (await user_client.get("/api/profile")).json()["facts"]
    await user_client.put("/api/profile/facts", json={"facts": facts, "confirm": True})
    profile = await _read_ai(user_client, resume_id)
    assert "Blue Finch" in {e["company"] for e in profile["facts"]["experience"]}


async def test_shared_quota_message_on_resume_read(
    user_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class SpentKey:
        name = "gemini"
        model = "m"

        async def generate_json(self, *, system: str, prompt: str, schema: type) -> object:
            raise LLMQuotaError("provider says 429")

    monkeypatch.setattr("app.api.resumes.get_llm", lambda _settings: _SharedKey(SpentKey()))
    resume = (await upload(user_client, make_pdf(PDF_LINES))).json()
    resp = await user_client.post(f"/api/resumes/{resume['id']}/extract")
    assert resp.status_code == 503
    assert "quota is exhausted" in resp.json()["detail"] and "own" in resp.json()["detail"]
    # The student isn't stuck: the read without AI still works.
    resp = await user_client.post(
        f"/api/resumes/{resume['id']}/extract", params={"method": "basic"}
    )
    assert resp.status_code == 200


def test_only_the_servers_key_is_treated_as_shared(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.llm._server_key", lambda _provider: "server-key")
    assert isinstance(get_llm(None), _SharedKey)
    own = UserSettings(
        llm_provider="gemini", llm_model="", llm_api_key_enc=encrypt_secret("my-own-key")
    )
    assert not isinstance(get_llm(own), _SharedKey)


def _openrouter_error(status: int, message: str) -> openai.APIStatusError:
    request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
    response = httpx.Response(status, request=request)
    return openai.APIStatusError(message, response=response, body={"message": message})


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Rate limit exceeded: free-models-per-day", LLMQuotaError),
        ("Rate limit exceeded: free-models-per-min", LLMBusyError),
        ("Provider is temporarily rate-limited upstream", LLMBusyError),
    ],
)
async def test_openrouter_only_reports_quota_when_the_key_is_spent(
    monkeypatch: pytest.MonkeyPatch, message: str, expected: type[LLMError]
) -> None:
    provider = OpenAICompatProvider("openrouter", "key", "some/model:free")

    async def fail(**_kwargs: object) -> object:
        raise _openrouter_error(429, message)

    monkeypatch.setattr(provider._client.chat.completions, "create", fail)
    with pytest.raises(expected) as caught:
        await provider.generate_json(system="s", prompt="p", schema=ExtractionResult)
    assert caught.type is expected


async def test_openrouter_never_uses_hosts_that_keep_data(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = OpenAICompatProvider("openrouter", "key", "some/model:free")
    sent: dict[str, object] = {}

    async def capture(**kwargs: object) -> object:
        sent.update(kwargs)
        body = ExtractionResult(contact=Contact(), facts=ProfileFacts()).model_dump_json()
        message = SimpleNamespace(content=body, refusal=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")])

    monkeypatch.setattr(provider._client.chat.completions, "create", capture)
    await provider.generate_json(system="s", prompt="p", schema=ExtractionResult)
    assert sent["extra_body"] == {
        "provider": {"data_collection": "deny"},
        "models": ["some/model:free", "openrouter/free"],
    }


def test_shared_key_can_be_kept_out_of_matching(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.llm._server_key", lambda _provider: "server-key")
    settings = get_settings()
    monkeypatch.setattr(settings, "shared_ai_matching", False)
    assert get_matching_llm(None) is None
    own = UserSettings(
        llm_provider="gemini", llm_model="", llm_api_key_enc=encrypt_secret("my-own-key")
    )
    assert get_matching_llm(own) is not None  # a student's own key still scores matches
    monkeypatch.setattr(settings, "shared_ai_matching", True)
    assert isinstance(get_matching_llm(None), _SharedKey)


@pytest.mark.parametrize(("replies", "calls"), [(1, 2), (2, 2)])
async def test_unusable_ai_reply_is_tried_once_more(
    monkeypatch: pytest.MonkeyPatch, replies: int, calls: int
) -> None:
    """Free models sometimes send back the schema instead of the data."""
    provider = OpenAICompatProvider("openrouter", "key", "some/model:free")
    good = ExtractionResult(contact=Contact(), facts=ProfileFacts()).model_dump_json()
    seen: list[int] = []

    async def create(**_kwargs: object) -> object:
        seen.append(1)
        content = '{"$defs": {}, "type": "object"}' if len(seen) <= replies else good
        message = SimpleNamespace(content=content, refusal=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")])

    monkeypatch.setattr(provider._client.chat.completions, "create", create)
    if replies == 1:
        assert isinstance(
            await provider.generate_json(system="s", prompt="p", schema=ExtractionResult),
            ExtractionResult,
        )
    else:
        with pytest.raises(LLMError):
            await provider.generate_json(system="s", prompt="p", schema=ExtractionResult)
    assert len(seen) == calls
