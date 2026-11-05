"""A public tool: paste an offer or message and see its red flags. No login, nothing stored."""

from fastapi import APIRouter, Depends

from app.ratelimit import limit
from app.schemas.check import CheckOut, CheckRequest, FindingOut
from app.services.offercheck import check_offer

router = APIRouter(tags=["check"])


@router.post("/check", dependencies=[Depends(limit("offer_check", per_ip=(30, 3600)))])
async def check(body: CheckRequest) -> CheckOut:
    result = check_offer(body.text)
    return CheckOut(
        verdict=result.verdict,
        headline=result.headline,
        findings=[FindingOut(**f.__dict__) for f in result.findings],
        next_steps=result.next_steps,
    )
