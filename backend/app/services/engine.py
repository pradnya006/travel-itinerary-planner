"""Template itinerary builder used on its own and as the fallback when no model is configured."""

from datetime import timedelta

from ..schemas import Preferences, RecommendRequest
from ..util import money, short_name
from .catalog import (
    DESTINATIONS,
    HOP_COPY,
    IDEAS,
    STAY_NAME,
    VIBE_TONE,
    activity_cost,
    arrival_cost,
    hop_cost,
    meal_cost,
    nightly_cost,
)
from .optimizer import optimize

DIET_PREFIX = {
    "none": "",
    "vegetarian": "Vegetarian ",
    "vegan": "Vegan ",
    "halal": "Halal ",
    "gluten-free": "Gluten-free ",
}

CATEGORY_ALIAS = {
    "hotel": "accommodation",
    "stay": "accommodation",
    "lodging": "accommodation",
    "food": "dining",
    "restaurant": "dining",
    "meal": "dining",
    "sight": "attraction",
    "sightseeing": "attraction",
    "activity": "experience",
    "transit": "transport",
    "transfer": "transport",
}
ALLOWED_CATEGORY = {"attraction", "dining", "accommodation", "transport", "experience"}


def _role(index: int, total: int) -> str:
    if total == 1:
        return "only"
    if index == 0:
        return "first"
    if index == total - 1:
        return "last"
    return "middle"


def _blurb(prefs: Preferences, category: str, label: str) -> str:
    tone = VIBE_TONE[prefs.vibe]
    if category == "dining":
        diet = "No special diet." if prefs.dietary == "none" else f"Keep it {prefs.dietary}."
        return (
            f"Table for {prefs.travelers} in {prefs.destination}. {diet} "
            f"The day is paced to feel {tone}."
        )
    if category == "accommodation":
        return f"A {prefs.accommodation} base so the rest of the day can stay {tone}."
    if category == "transport":
        return HOP_COPY[prefs.transport]
    return f"{label} fits a {tone} {prefs.vibe} trip. Timed so the next stop stays realistic."


def _experience(prefs: Preferences, day_index: int, slot: int, variant: int) -> dict:
    interests = prefs.interests or ["sightseeing", "food"]
    interest = interests[(day_index + slot) % len(interests)]
    bank = IDEAS[interest]
    category, label, area = bank[(day_index + slot + variant) % len(bank)]
    return {
        "category": category,
        "title": label,
        "location": f"{area}, {short_name(prefs.destination)}",
        "description": _blurb(prefs, category, label),
        "estimated_cost": activity_cost(prefs.accommodation, prefs.travelers),
        "notes": "",
    }


def _meal(prefs: Preferences, meal: str) -> dict:
    label = "long meal" if meal == "long" else meal
    title = f"{DIET_PREFIX[prefs.dietary]}{label} in {short_name(prefs.destination)}"
    title = title[0].upper() + title[1:]
    return {
        "category": "dining",
        "meal": meal,
        "title": title,
        "location": f"the food streets, {short_name(prefs.destination)}",
        "description": _blurb(prefs, "dining", title),
        "estimated_cost": meal_cost(prefs.accommodation, prefs.travelers) * (1.4 if meal == "long" else 1),
        "notes": "",
    }


def _content_for(prefs: Preferences, day_index: int, variant: int) -> list[dict]:
    if prefs.pace == "relaxed":
        experiences = [_experience(prefs, day_index, slot, variant) for slot in range(2)]
        return experiences + [_meal(prefs, "long")]
    if prefs.pace == "balanced":
        first = _experience(prefs, day_index, 0, variant)
        second = _experience(prefs, day_index, 1, variant)
        return [first, _meal(prefs, "lunch"), second, _meal(prefs, "dinner")]
    experiences = [_experience(prefs, day_index, slot, variant) for slot in range(4)]
    midpoint = 2
    return experiences[:midpoint] + [_meal(prefs, "lunch")] + experiences[midpoint:] + [_meal(prefs, "dinner")]


def _transport(prefs: Preferences, kind: str) -> dict:
    short = short_name(prefs.destination)
    if kind == "arrival":
        title = f"Arrive in {short}"
        cost = arrival_cost(prefs.transport, prefs.travelers)
        location = f"station or airport transfer, {short}"
    else:
        title = f"Depart from {short}"
        cost = hop_cost(prefs.transport, prefs.travelers) * 2
        location = f"station or airport, {short}"
    origin = f" from {prefs.origin}" if prefs.origin and kind == "arrival" else ""
    return {
        "category": "transport",
        "leg": kind,
        "title": title,
        "location": location,
        "description": f"Local transfer only{origin}. {HOP_COPY[prefs.transport]} Flights are not included.",
        "estimated_cost": cost,
        "notes": "",
    }


def _stay(prefs: Preferences, checkout: bool) -> dict:
    name = STAY_NAME[prefs.accommodation]
    short = short_name(prefs.destination)
    if checkout:
        title = f"Check out of {name}"
        cost = 0
    else:
        title = f"Check in at {name}"
        cost = nightly_cost(prefs.accommodation, prefs.travelers)
    return {
        "category": "accommodation",
        "title": title,
        "location": f"your stay, {short}",
        "description": _blurb(prefs, "accommodation", title),
        "estimated_cost": cost,
        "notes": "",
    }


def _summary(prefs: Preferences) -> str:
    who = "1 traveler" if prefs.travelers == 1 else f"{prefs.travelers} travelers"
    text = (
        f"A {prefs.pace} {prefs.vibe} {prefs.travel_style} itinerary in {prefs.destination} "
        f"for {who}. Estimates cover local transit, meals, activities, and lodging. "
        f"Flights are not included."
    )
    if prefs.notes:
        text += f" Your note: {prefs.notes.strip()}"
    return text


def assemble_itinerary(prefs: Preferences, feedback: str = "", focus_day: int | None = None) -> dict:
    """Build the day structure before optimization."""
    total = prefs.day_count
    feedback_clean = feedback.strip()
    variant_shift = 1 + (sum(ord(char) for char in feedback_clean) % 5) if feedback_clean else 1
    days = []
    for index in range(total):
        day_number = index + 1
        variant = variant_shift if focus_day == day_number else 0
        role = _role(index, total)
        content = _content_for(prefs, index, variant)
        activities: list[dict] = []
        if role == "first":
            activities.append(_transport(prefs, "arrival"))
        activities.extend(content)
        if role == "last":
            activities.append(_transport(prefs, "departure"))
            activities.append(_stay(prefs, checkout=True))
        else:
            activities.append(_stay(prefs, checkout=False))
        headline = next((item["title"] for item in content if item["category"] != "dining"), content[0]["title"])
        summary = f"{headline}, then the rest of the day stays in a small area."
        if feedback_clean and focus_day == day_number:
            summary += f" Adjusted for: {feedback_clean}."
        days.append(
            {
                "day_number": day_number,
                "day_date": (prefs.start_date + timedelta(days=index)).isoformat(),
                "title": headline,
                "theme": role,
                "summary": summary,
                "estimated_cost": 0,
                "activities": activities,
            }
        )
    short = short_name(prefs.destination)
    title = f"Weekend in {short}" if total <= 3 else f"{total} days in {short}"
    plan = prefs.model_dump(mode="json")
    plan.update(
        {
            "title": title,
            "summary": _summary(prefs),
            "estimated_cost": 0,
            "status": "saved",
            "generation_source": "template",
            "days": days,
            "invites": [],
        }
    )
    return plan


def build_itinerary(prefs: Preferences, feedback: str = "", focus_day: int | None = None) -> dict:
    plan = assemble_itinerary(prefs, feedback=feedback, focus_day=focus_day)
    return optimize(plan, prefs)


def _category(value: object) -> str:
    key = str(value or "experience").strip().lower()
    key = CATEGORY_ALIAS.get(key, key)
    if key not in ALLOWED_CATEGORY:
        return "experience"
    return key


def _activity_from_external(raw: dict, prefs: Preferences) -> dict | None:
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()
    if not title:
        return None
    category = _category(raw.get("category"))
    cost = raw.get("estimated_cost", raw.get("cost", 0)) or 0
    try:
        cost_value = float(cost)
    except (TypeError, ValueError):
        cost_value = 0
    if cost_value <= 0:
        if category == "accommodation":
            cost_value = nightly_cost(prefs.accommodation, prefs.travelers)
        elif category == "dining":
            cost_value = meal_cost(prefs.accommodation, prefs.travelers)
        elif category == "transport":
            cost_value = hop_cost(prefs.transport, prefs.travelers)
        else:
            cost_value = activity_cost(prefs.accommodation, prefs.travelers)
    return {
        "title": title[:160],
        "category": category,
        "description": str(raw.get("description") or "").strip(),
        "location": str(raw.get("location") or prefs.destination).strip(),
        "estimated_cost": money(cost_value),
        "notes": "",
        "start_time": "09:00",
        "end_time": "10:00",
        "time_block": "morning",
        "sort_order": 0,
    }


def _day_from_external(raw: dict, prefs: Preferences, day_number: int) -> dict | None:
    if not isinstance(raw, dict):
        return None
    source = raw.get("activities") or raw.get("items") or []
    if not isinstance(source, list):
        return None
    activities = [item for item in (_activity_from_external(entry, prefs) for entry in source) if item]
    if not activities:
        return None
    headline = str(raw.get("title") or activities[0]["title"]).strip()
    return {
        "day_number": day_number,
        "day_date": (prefs.start_date + timedelta(days=day_number - 1)).isoformat(),
        "title": headline[:160],
        "theme": str(raw.get("theme") or "").strip(),
        "summary": str(raw.get("summary") or "").strip(),
        "estimated_cost": 0,
        "activities": activities,
    }


def coerce_external_plan(raw: dict, prefs: Preferences) -> dict | None:
    """Accept a model JSON payload only when it has one entry per travel day."""
    if not isinstance(raw, dict):
        return None
    source_days = raw.get("days")
    if not isinstance(source_days, list) or len(source_days) != prefs.day_count:
        return None
    days = []
    for index, source in enumerate(source_days, start=1):
        day = _day_from_external(source, prefs, index)
        if not day:
            return None
        days.append(day)
    plan = prefs.model_dump(mode="json")
    title = str(raw.get("title") or "").strip()
    summary = str(raw.get("summary") or "").strip() or _summary(prefs)
    short = short_name(prefs.destination)
    plan.update(
        {
            "title": title[:160] or (f"Weekend in {short}" if prefs.day_count <= 3 else f"{prefs.day_count} days in {short}"),
            "summary": summary,
            "estimated_cost": 0,
            "status": "saved",
            "generation_source": "ai",
            "days": days,
            "invites": [],
        }
    )
    return plan


def coerce_external_day(raw: dict, prefs: Preferences, day_number: int) -> dict | None:
    if not isinstance(raw, dict):
        return None
    source = raw.get("day") if isinstance(raw.get("day"), dict) else raw
    return _day_from_external(source, prefs, day_number)


def recommend_destinations(request: RecommendRequest) -> list[dict]:
    """Rank catalog destinations from interests, vibe, style, and budget band."""
    band = {"budget": "low", "midrange": "mid", "premium": "high", "luxury": "high"}[request.accommodation]
    ranked = []
    for dest in DESTINATIONS:
        score = 8.0
        overlap = [tag for tag in request.interests if tag in dest["tags"]]
        score += 18 * len(overlap)
        if request.vibe in dest["vibes"]:
            score += 16
        elif request.vibe == "balanced":
            score += 6
        if dest["budget_band"] == band:
            score += 12
        elif request.budget and request.budget < 1000 and dest["budget_band"] == "low":
            score += 8
        if request.travel_style in dest["styles"]:
            score += 8
        if overlap:
            reason = f"Matches {', '.join(overlap)}. {dest['reason']}"
        else:
            reason = dest["reason"]
        if request.destination and request.destination.lower() in dest["destination"].lower():
            score += 4
            reason = f"Close to what you typed. {reason}"
        fit = {"low": "Easier on a modest budget", "mid": "A mid-range budget fits", "high": "Works better with a higher budget"}[
            dest["budget_band"]
        ]
        ranked.append(
            {
                "destination": dest["destination"],
                "reason": reason,
                "match_score": min(100.0, round(score, 1)),
                "highlights": dest["highlights"],
                "budget_fit": fit,
            }
        )
    ranked.sort(key=lambda item: item["match_score"], reverse=True)
    return ranked[:4]
