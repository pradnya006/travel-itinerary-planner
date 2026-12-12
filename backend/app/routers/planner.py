import asyncio
import logging

from fastapi import APIRouter, Depends

from ..deps import get_current_user
from ..http import call_store
from ..principal import CurrentUser
from ..schemas import Plan, Preferences, Recommendation, RecommendRequest
from ..services.engine import recommend_destinations
from ..services.optimizer import optimize
from ..services.planner import generate_plan
from ..store import get_store

logger = logging.getLogger("fieldnote.planner")
router = APIRouter(tags=["Planner"])


@router.post("/recommendations", response_model=list[Recommendation])
async def recommendations(body: RecommendRequest, user: CurrentUser = Depends(get_current_user)):
    """Rank destinations from interests, vibe, travel style, and budget."""
    results = recommend_destinations(body)
    store = get_store(user)

    def cache():
        store.cache_recommendations(body.model_dump(mode="json"), results)

    try:
        await asyncio.to_thread(cache)
    except Exception as exc:
        logger.warning("Recommendation cache skipped: %s", exc)
    return results


@router.post("/plan/generate", response_model=Plan)
async def generate(body: Preferences, user: CurrentUser = Depends(get_current_user)):
    """Build a day-by-day itinerary from the traveler's brief."""
    _ = user
    return await generate_plan(body)


@router.post("/plan/optimize", response_model=Plan)
async def optimize_route(body: Plan, user: CurrentUser = Depends(get_current_user)):
    """Re-order a plan, insert local transit, and scale costs to the budget."""
    _ = user
    prefs = Preferences.model_validate(body.model_dump())
    return optimize(body.model_dump(mode="json"), prefs)
