"""Referral leads: parse what the student pasted, never invent, draft from confirmed facts."""

from httpx import AsyncClient
from pydantic import BaseModel
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Outreach
from app.services.outreach.draft import (
    NOTE_MAX,
    ReferralOutput,
    referral_template,
    write_referral,
)
from app.services.referrals import parse_post, people_search
from tests.matching_helpers import FACTS, make_job
from tests.test_applications import add_jobs, setup

LINKEDIN_COPY = """Priya Raman
Priya Raman
 • 2nd
Senior Software Engineer at Razorpay | Payments
3d •

My team at Razorpay is hiring Backend Engineering Interns for summer 2027!
Stack: Go, Python, PostgreSQL. Apply before 15th January 2027.
Apply here: https://jobs.lever.co/razorpay/abc-123. Drop your resume at
campus-hiring@razorpay.com and I'll refer the strongest profiles.
https://www.linkedin.com/posts/priya-raman_hiring-activity-123
"""


def test_parse_linkedin_copy() -> None:
    p = parse_post(LINKEDIN_COPY)
    assert p.company == "Razorpay"
    assert p.role == "Backend Engineering Interns"
    assert p.poster_name == "Priya Raman"
    assert p.poster_headline.startswith("Senior Software Engineer at Razorpay")
    assert p.apply_url == "https://jobs.lever.co/razorpay/abc-123"
    assert p.post_url.startswith("https://www.linkedin.com/posts/")
    assert p.contact_email == "campus-hiring@razorpay.com"
    assert p.deadline == "15th January 2027"


def test_parse_never_invents() -> None:
    p = parse_post("Hey folks, we're growing fast. DM me if interested!")
    assert (p.company, p.role, p.poster_name, p.apply_url, p.contact_email, p.deadline) == (
        "",
        "",
        "",
        "",
        "",
        "",
    )


def test_parse_variants() -> None:
    assert parse_post("Zepto is hiring SDE 1 interns in Mumbai").company == "Zepto"
    assert parse_post("Zepto is hiring SDE 1 interns in Mumbai").role.lower().startswith("sde")
    p = parse_post("Referrals for Atlassian. Role: Data Analyst Intern\nlnkd.in/x")
    assert (p.company, p.role) == ("Atlassian", "Data Analyst Intern")
    # A company we track jobs from wins over another capitalized phrase.
    p = parse_post("Hiring at Big Corp Solutions. I work at Freshworks.", {"freshworks"})
    assert p.company == "Freshworks"


def test_people_search_links_only() -> None:
    links = people_search("Razorpay", "Backend Intern")
    assert all(link["url"].startswith("https://www.linkedin.com/search/results/people/?")
               for link in links)  # fmt: skip
    assert (
        "Razorpay+Backend" in links[0]["url"]
        and links[0]["label"] == "People in Backend at Razorpay"
    )
    assert people_search("", "x") == []


def test_template_fits_the_connection_note() -> None:
    job = make_job(role="Backend Engineering Intern", company="Razorpay", skills=["Python"])
    d = referral_template(FACTS, "Razorpay", "", job, "Priya Raman")
    assert d.note.startswith("Hi Priya,") and len(d.note) <= NOTE_MAX
    assert "Backend Engineering Intern" in d.message and "referring me" in d.message
    assert any(e["kind"] == "fact" for e in d.evidence)


class FakeLLM:
    name = "fake"
    model = "fake-1"

    def __init__(self, note: str, paragraphs: list[str]) -> None:
        self.note, self.paragraphs = note, paragraphs

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        assert schema is ReferralOutput
        return schema.model_validate(
            {"note": self.note, "paragraphs": self.paragraphs, "fact_ids": ["b_1"]}
        )


async def test_ai_draft_is_guarded() -> None:
    honest = FakeLLM(
        "Saw your post about backend interns. I built REST APIs with FastAPI. Open to referring me?",
        ["I saw your post about the backend intern role at Razorpay.",
         "I built REST APIs with FastAPI and PostgreSQL serving 2k daily users.",
         "Would you be comfortable referring me?"],
    )  # fmt: skip
    d = await write_referral(FACTS, "Razorpay", "Backend Intern", None, honest, poster_name="Priya")
    assert d.method == "llm:fake" and d.note.startswith("Hi Priya,")
    assert "2k daily users" in d.message

    # A note claiming what the facts don't support falls back to the template note.
    liar = FakeLLM(
        "I have 5 years of Kubernetes experience at Google, refer me?", honest.paragraphs
    )
    d = await write_referral(FACTS, "Razorpay", "Backend Intern", None, liar, poster_name="Priya")
    assert "Kubernetes" not in d.note and len(d.note) <= NOTE_MAX


async def test_referral_flow(user_client: AsyncClient) -> None:
    client = user_client
    parsed = (await client.post("/api/referrals/parse", json={"text": LINKEDIN_COPY})).json()
    assert parsed["company"] == "Razorpay"

    created = await client.post("/api/referrals", json={"post_text": LINKEDIN_COPY})
    assert created.status_code == 201, created.text
    lead = created.json()
    assert lead["status"] == "new" and lead["poster_name"] == "Priya Raman"
    assert lead["people_search"] and lead["note"] == ""

    # Drafting needs confirmed facts, like every outreach.
    resp = await client.post(f"/api/referrals/{lead['id']}/draft")
    assert resp.status_code == 400 and "Confirm your profile facts" in resp.text

    await setup(client)
    resp = await client.post(f"/api/referrals/{lead['id']}/draft")
    assert resp.status_code == 200, resp.text
    drafted = resp.json()
    assert drafted["note"].startswith("Hi Priya,") and len(drafted["note"]) <= NOTE_MAX
    assert drafted["message"].startswith("Hi Priya,") and "Asha Verma" in drafted["message"]
    assert "Backend Engineering Intern role" in drafted["message"]  # one role, not "Interns role"

    resp = await client.patch(f"/api/referrals/{lead['id']}",
                              json={"status": "asked", "notes": "Sent on LinkedIn"})  # fmt: skip
    assert resp.json()["status"] == "asked"
    assert len((await client.get("/api/referrals?status=asked")).json()) == 1
    assert (await client.get("/api/referrals?status=new")).json() == []

    # The post had an email: hand it to outreach, with all its checks.
    resp = await client.post(f"/api/referrals/{lead['id']}/email")
    assert resp.status_code == 201, resp.text
    async with SessionLocal() as s:
        o = await s.scalar(select(Outreach))
        assert o and o.to_address == "campus-hiring@razorpay.com" and o.to_name == "Priya Raman"

    assert (await client.delete(f"/api/referrals/{lead['id']}")).status_code == 204
    assert (await client.get("/api/referrals")).json() == []


async def test_lead_from_job_and_auto_link(user_client: AsyncClient) -> None:
    client = user_client
    job = make_job(company="Razorpay", role="Backend Engineering Intern",
                   apply_url="https://jobs.lever.co/razorpay/abc-123")  # fmt: skip
    manager = make_job(company="Razorpay", role="Engineering Manager")
    await add_jobs(job, manager)
    resp = await client.post("/api/referrals", json={"job_id": str(job.id)})
    assert resp.status_code == 201
    assert resp.json()["company"] == "Razorpay" and resp.json()["job_role"] == job.role
    again = await client.post("/api/referrals", json={"job_id": str(job.id)})
    assert again.json()["id"] == resp.json()["id"]

    # A pasted post with the same apply link is linked to the tracked job.
    lead = (await client.post("/api/referrals", json={"post_text": LINKEDIN_COPY})).json()
    assert lead["job_id"] == str(job.id)

    # Linked by role, not apply link: the intern role, never the manager one.
    by_role = (await client.post("/api/referrals", json={
        "company": "Razorpay", "role": "Backend Engineering Interns"})).json()  # fmt: skip
    assert by_role["job_id"] == str(job.id)
    other = (await client.post("/api/referrals", json={
        "company": "Razorpay", "role": "Data Science Intern"})).json()  # fmt: skip
    assert other["job_id"] is None

    assert (await client.post("/api/referrals", json={"post_text": "DM me!"})).status_code == 400
