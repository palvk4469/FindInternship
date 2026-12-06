from httpx import AsyncClient

from app.metrics import metrics
from app.services.mail import MemoryTransport
from tests.conftest import signup_verified


async def test_metrics_endpoint_and_admin_snapshot(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    metrics.reset()
    await signup_verified(client, outbox, "admin@example.com")

    # Hit a normal route and an unknown path (unmatched should not leak unique URLs into telemetry).
    res = await client.get("/api/meta")
    assert res.status_code == 200
    await client.get("/api/definitely-does-not-exist-12345")

    admin_sys = await client.get("/api/admin/system")
    assert admin_sys.status_code == 200
    http = admin_sys.json()["http"]
    assert http["requests_total"] >= 2
    assert http["in_flight"] >= 1  # this /api/admin/system request itself is in flight
    assert http["p95_ms"] is not None
    assert http["rss_mb"] > 0
    paths = [r["path"] for r in http["top_routes"]]
    assert "/api/meta" in paths
    assert "/api/definitely-does-not-exist-12345" not in paths

    prom = await client.get("/metrics")
    assert prom.status_code == 200
    assert "findintern_up 1" in prom.text
    assert "findintern_http_in_flight_requests 0" in prom.text
    assert "findintern_http_requests_total" in prom.text
    assert "findintern_http_request_duration_seconds_bucket" in prom.text
    assert 'findintern_dependency_up{service="database"} 1' in prom.text


async def test_metrics_token_protection(client: AsyncClient, monkeypatch: object) -> None:
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "metrics_token", "secret-scrape-token")  # type: ignore[attr-defined]

    denied = await client.get("/metrics")
    assert denied.status_code == 401

    wrong = await client.get("/metrics", headers={"Authorization": "Bearer wrong"})
    assert wrong.status_code == 401

    allowed = await client.get("/metrics", headers={"Authorization": "Bearer secret-scrape-token"})
    assert allowed.status_code == 200
    assert "findintern_up 1" in allowed.text
