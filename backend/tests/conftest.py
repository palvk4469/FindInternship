import os
import re
import tempfile
from collections.abc import AsyncIterator

# Configure before importing the app: settings and the engine are created at import time.
os.environ["ENV"] = "test"
os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://findintern:findintern@localhost:5432/findintern_test"
)
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="findintern-test-")
os.environ["SECRET_KEY"] = "test-secret-key-test-secret-key-0123456789"
os.environ["APP_URL"] = "http://localhost:3000"
os.environ["FORM_HOSTS_EXTRA"] = '["127.0.0.1"]'  # the local mock job board
for key in ("GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GROQ_API_KEY"):
    os.environ[key] = ""

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import models  # noqa: E402, F401
from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import mail  # noqa: E402

ORIGIN = {"Origin": "http://localhost:3000"}


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _schema() -> AsyncIterator[None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest_asyncio.fixture(autouse=True)
async def _clean_tables() -> AsyncIterator[None]:
    yield
    tables = ", ".join(t.name for t in reversed(Base.metadata.sorted_tables))
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))


@pytest.fixture(autouse=True)
def _fresh_rate_limits() -> None:
    from app import ratelimit
    from app.services.llm import quota

    ratelimit.reset_for_tests()
    quota.reset_for_tests()


@pytest.fixture(autouse=True)
def outbox() -> mail.MemoryTransport:
    transport = mail.MemoryTransport()
    mail.set_transport(transport)
    return transport


@pytest.fixture(autouse=True)
def enqueued(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, tuple[object, ...]]]:
    """Background jobs are recorded instead of sent to Redis."""
    calls: list[tuple[str, tuple[object, ...]]] = []

    async def fake_enqueue(function: str, *args: object, retry: int = 0) -> None:
        calls.append((function, args))
        if function == "prepare_application":  # quick and local: run it as the worker would
            from app.workers.main import prepare_application

            await prepare_application({}, *args)

    import app.api.applications
    import app.api.coding
    import app.api.matches
    import app.api.profile
    import app.api.resumes
    import app.api.sources
    import app.api.suggestions
    import app.services.applying.auto
    import app.services.applying.dispatch

    for module in (
        app.api.sources, app.api.matches, app.api.profile, app.api.resumes, app.api.applications,
        app.api.suggestions, app.api.coding, app.services.applying.auto,
        app.services.applying.dispatch,
    ):  # fmt: skip
        monkeypatch.setattr(module, "enqueue", fake_enqueue)
    return calls


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test", headers=ORIGIN
    ) as c:
        yield c


def last_code(outbox: mail.MemoryTransport, to: str) -> str:
    for msg in reversed(outbox.outbox):
        if msg["To"] == to:
            body = msg.get_body(preferencelist=("plain",))
            assert body is not None
            match = re.search(r"\b(\d{6})\b", body.get_content())
            if match:
                return match.group(1)
    raise AssertionError(f"no code emailed to {to}")


PASSWORD = "correct horse battery"


async def signup_verified(
    client: AsyncClient, outbox: mail.MemoryTransport, email: str = "student@example.com"
) -> str:
    resp = await client.post("/api/auth/signup", json={"email": email, "password": PASSWORD})
    assert resp.status_code == 202
    resp = await client.post(
        "/api/auth/verify", json={"email": email, "code": last_code(outbox, email)}
    )
    assert resp.status_code == 200, resp.text
    return email


@pytest.fixture
async def user_client(client: AsyncClient, outbox: mail.MemoryTransport) -> AsyncClient:
    await signup_verified(client, outbox)
    return client


def make_pdf(lines: list[str]) -> bytes:
    """Minimal single-page PDF with real (extractable) text."""

    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    ops = ["BT", "/F1 11 Tf", "14 TL", "50 800 Td"]
    for line in lines:
        ops.append(f"({esc(line)}) Tj T*")
    ops.append("ET")
    stream = "\n".join(ops).encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )
    return bytes(out)


RESUME_LINES = [
    "Asha Verma",
    "asha.verma@example.com | +91 98765 43210 | github.com/ashaverma | linkedin.com/in/ashaverma",
    "Education: B.Tech Computer Science, Example Institute of Technology, 2022 - 2026, CGPA 8.6",
    "Experience: Backend Intern, Acme Labs, May 2025 - Jul 2025",
    "- Built REST APIs with FastAPI and PostgreSQL serving 2k daily users",
    "Projects: Campus Connect - React, Node.js, MongoDB",
    "- Real-time chat for 500+ students using WebSockets",
    "Skills: Python, JavaScript, React, Node.js, Docker, Git, SQL, Machine Learning",
]
