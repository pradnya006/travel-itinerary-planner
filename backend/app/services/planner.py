"""Chooses the model when an API key is set, otherwise the template engine."""

from copy import deepcopy

from ..config import get_settings
from ..schemas import Preferences
from . import prompts
from .ai import complete_json
from .engine import assemble_itinerary, build_itinerary, coerce_external_day, coerce_external_plan
from .optimizer import optimize, recompute_totals


async def generate_plan(prefs: Preferences, feedback: str = "") -> dict:
    if get_settings().openai_api_key:
        raw = await complete_json(prompts.plan_messages(prefs, feedback))
        if raw:
            coerced = coerce_external_plan(raw, prefs)
            if coerced:
                coerced["generation_source"] = "ai"
                return optimize(coerced, prefs)
    return build_itinerary(prefs, feedback=feedback, focus_day=None)


async def regenerate_day(prefs: Preferences, day_number: int, feedback: str, existing: dict) -> dict:
    """Replace a single day and leave the other days' stops as they are."""
    plan = deepcopy(existing)
    index = day_number - 1
    current = plan["days"][index]
    titles = [activity["title"] for activity in current.get("activities") or []]
    replacement = None
    source = "template"
    if get_settings().openai_api_key:
        raw = await complete_json(prompts.day_messages(prefs, day_number, feedback, titles))
        coerced = coerce_external_day(raw, prefs, day_number) if raw else None
        if coerced:
            replacement = coerced
            source = "ai"
    if replacement is None:
        fresh = assemble_itinerary(prefs, feedback=feedback, focus_day=day_number)
        replacement = fresh["days"][index]
    target = float(current.get("estimated_cost") or 0)
    if target <= 0 and prefs.budget:
        target = prefs.budget / prefs.day_count
    tuned = prefs.model_copy(update={"budget": round(target, 2)})
    optimized = optimize({"days": [deepcopy(replacement)]}, tuned)
    new_day = optimized["days"][0]
    new_day["day_number"] = day_number
    new_day["day_date"] = current.get("day_date")
    new_day["id"] = current.get("id")
    plan["days"][index] = new_day
    plan["generation_source"] = source
    return recompute_totals(plan)
