import uuid

from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services.mail import MemoryTransport
from tests.conftest import ORIGIN, signup_verified


async def test_reviews_empty_and_auth_guards(client: AsyncClient) -> None:
    empty = (await client.get("/api/reviews")).json()
    assert empty["total"] == 0
    assert empty["average_rating"] == 0.0
    assert empty["helpful_percent"] == 0
    assert empty["counts_by_rating"] == {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}
    assert empty["mine"] is None
    assert empty["items"] == []

    assert (
        await client.put(
            "/api/reviews/mine",
            json={"author_name": "Asha", "rating": 5, "comment": "Really helpful platform!"},
        )
    ).status_code == 401
    assert (await client.delete("/api/reviews/mine")).status_code == 401
    assert (await client.post(f"/api/reviews/{uuid.uuid4()}/helpful")).status_code == 401


async def test_review_validation_upsert_filter_and_helpful_votes(
    client: AsyncClient, outbox: MemoryTransport
) -> None:
    await signup_verified(client, outbox, "asha@example.com")
    await client.put("/api/profile", json={"full_name": "Asha Verma"})

    bad_rating = await client.put(
        "/api/reviews/mine",
        json={"rating": 6, "comment": "This has plenty of characters"},
    )
    assert bad_rating.status_code == 422

    short_comment = await client.put(
        "/api/reviews/mine",
        json={"rating": 5, "comment": "   short   "},
    )
    assert short_comment.status_code == 422

    created = await client.put(
        "/api/reviews/mine",
        json={
            "author_role": "B.Tech CS · 2026",
            "rating": 5,
            "helpful": True,
            "feature_area": "tailoring",
            "outcome_tag": "Got replies",
            "title": "Truth guard saved me",
            "comment": "Tailored my resume cleanly without inventing metrics and helped me get two replies.",
        },
    )
    assert created.status_code == 200, created.text
    first = created.json()
    assert first["author_name"] == "Asha Verma"
    assert first["is_mine"] is True
    assert first["helpful_votes"] == 0

    # Upsert updates the existing review rather than duplicating it.
    updated = await client.put(
        "/api/reviews/mine",
        json={
            "author_name": "Asha V.",
            "author_role": "B.Tech CS · 2026",
            "rating": 4,
            "helpful": True,
            "feature_area": "outreach",
            "outcome_tag": "Landed interview",
            "title": "Cold outreach templates work",
            "comment": "Cold email drafts with follow-up reminders helped me land my first startup interview.",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["id"] == first["id"]
    assert updated.json()["rating"] == 4

    # Self-vote is rejected.
    self_vote = await client.post(f"/api/reviews/{first['id']}/helpful")
    assert self_vote.status_code == 400

    # Second student leaves a review and votes the first review helpful.
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test", headers=ORIGIN
    ) as client2:
        await signup_verified(client2, outbox, "rohan@example.com")
        r2 = await client2.put(
            "/api/reviews/mine",
            json={
                "author_name": "Rohan Nair",
                "rating": 2,
                "helpful": False,
                "feature_area": "matching",
                "outcome_tag": "Still looking",
                "title": "Needs more non-tech roles",
                "comment": "Works nicely for software roles, though core mechanical postings are still sparse.",
            },
        )
        assert r2.status_code == 200

        vote_on = await client2.post(f"/api/reviews/{first['id']}/helpful")
        assert vote_on.status_code == 200
        assert vote_on.json() == {"helpful_votes": 1, "viewer_voted": True}

        summary = (await client2.get("/api/reviews")).json()
        assert summary["total"] == 2
        assert summary["average_rating"] == 3.0
        assert summary["helpful_percent"] == 50
        assert summary["counts_by_rating"] == {"5": 0, "4": 1, "3": 0, "2": 1, "1": 0}
        assert summary["mine"]["author_name"] == "Rohan Nair"
        assert summary["items"][0]["id"] == first["id"]
        assert summary["items"][0]["viewer_voted"] is True
        assert summary["items"][0]["is_mine"] is False

        helpful_only = (await client2.get("/api/reviews?helpful_only=true")).json()
        assert [item["id"] for item in helpful_only["items"]] == [first["id"]]

        by_area = (await client2.get("/api/reviews?feature_area=matching")).json()
        assert [item["author_name"] for item in by_area["items"]] == ["Rohan Nair"]
        # `total` counts every review; `matching` counts the filtered ones, for paging.
        assert (by_area["total"], by_area["matching"]) == (2, 1)

        # Only an admin can remove someone else's review.
        assert (await client2.delete(f"/api/reviews/{first['id']}")).status_code == 403

        vote_off = await client2.post(f"/api/reviews/{first['id']}/helpful")
        assert vote_off.status_code == 200
        assert vote_off.json() == {"helpful_votes": 0, "viewer_voted": False}

    # The first verified account is the admin here, and can moderate.
    removed = await client.delete(f"/api/reviews/{r2.json()['id']}")
    assert removed.status_code == 200
    assert (await client.delete(f"/api/reviews/{r2.json()['id']}")).status_code == 404
    assert (await client.get("/api/reviews")).json()["total"] == 1

    deleted = await client.delete("/api/reviews/mine")
    assert deleted.status_code == 200
    assert (await client.delete("/api/reviews/mine")).status_code == 404
