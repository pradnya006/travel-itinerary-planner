"""Route and time optimization. Keeps a day walkable and scales costs to the budget."""

from ..schemas import Preferences
from ..util import minutes_to_hhmm, money, time_block_for
from .catalog import HOP_COPY, hop_cost

CONTENT = {"attraction", "dining", "experience"}
PACE_COUNT = {"relaxed": 3, "balanced": 4, "packed": 6}
PACE_START = {"relaxed": 9 * 60 + 30, "balanced": 8 * 60 + 30, "packed": 8 * 60}
PACE_BLOCK = {"relaxed": 110, "balanced": 90, "packed": 75}


def recompute_totals(plan: dict) -> dict:
    trip_total = 0.0
    for day in plan["days"]:
        day_total = round(sum(float(item.get("estimated_cost") or 0) for item in day["activities"]), 2)
        day["estimated_cost"] = day_total
        trip_total += day_total
    plan["estimated_cost"] = round(trip_total, 2)
    return plan


def _leg(activity: dict) -> str | None:
    if activity.get("leg"):
        return activity["leg"]
    if activity.get("category") != "transport":
        return None
    title = activity.get("title") or ""
    if title.startswith("Arrive"):
        return "arrival"
    if title.startswith("Depart"):
        return "departure"
    return "hop"


def _trim(content: list[dict], pace: str) -> list[dict]:
    limit = PACE_COUNT[pace]
    if len(content) <= limit:
        return content
    meals = [item for item in content if item.get("category") == "dining"]
    anchor = meals[-1] if meals else content[-1]
    head = [item for item in content if item is not anchor][: limit - 1]
    return head + [anchor]


def _hop(prefs: Preferences, nxt: dict) -> dict:
    return {
        "category": "transport",
        "leg": "hop",
        "title": "Move to the next stop",
        "location": nxt.get("location") or "",
        "description": HOP_COPY[prefs.transport],
        "estimated_cost": hop_cost(prefs.transport, prefs.travelers),
        "notes": "",
    }


def _insert_hops(sequence: list[dict], prefs: Preferences) -> list[dict]:
    result: list[dict] = []
    for activity in sequence:
        if result:
            previous = result[-1]
            both_content = previous.get("category") in CONTENT and activity.get("category") in CONTENT
            moved = (previous.get("location") or "") != (activity.get("location") or "")
            if both_content and moved:
                result.append(_hop(prefs, activity))
        result.append(activity)
    return result


def _duration(activity: dict, prefs: Preferences) -> int:
    category = activity.get("category")
    if _leg(activity) == "arrival" or _leg(activity) == "departure":
        return 35
    if category == "transport":
        return 20
    if category == "accommodation":
        return 40
    if category == "dining" and prefs.pace == "relaxed":
        return 120
    if category == "dining":
        return 75
    return PACE_BLOCK[prefs.pace]


def _apply_times(activities: list[dict], prefs: Preferences) -> None:
    cursor = PACE_START[prefs.pace]
    for activity in activities:
        duration = _duration(activity, prefs)
        activity["start_time"] = minutes_to_hhmm(cursor)
        activity["end_time"] = minutes_to_hhmm(cursor + duration)
        activity["time_block"] = time_block_for(activity["start_time"])
        cursor += duration + 15


def _fit_budget(plan: dict, budget: float) -> None:
    flat = [activity for day in plan["days"] for activity in day["activities"]]
    payers = [activity for activity in flat if float(activity.get("estimated_cost") or 0) > 0]
    for activity in flat:
        if activity not in payers:
            activity["estimated_cost"] = 0.0
    if budget <= 0 or not payers:
        return
    total = sum(float(activity["estimated_cost"]) for activity in payers)
    if total <= 0:
        return
    scale = budget / total
    allocated: list[float] = []
    running = 0.0
    for activity in payers[:-1]:
        cost = round(float(activity["estimated_cost"]) * scale, 2)
        allocated.append(cost)
        running += cost
    last = round(budget - running, 2)
    if last < 0:
        debt = -last
        last = 0.0
        for index in range(len(allocated) - 1, -1, -1):
            take = min(allocated[index], debt)
            allocated[index] = round(allocated[index] - take, 2)
            debt = round(debt - take, 2)
            if debt <= 0:
                break
    for activity, cost in zip(payers[:-1], allocated):
        activity["estimated_cost"] = cost
    payers[-1]["estimated_cost"] = last


def _strip_internal(activity: dict) -> None:
    activity.pop("leg", None)
    activity.pop("meal", None)
    activity["estimated_cost"] = money(activity.get("estimated_cost"))
    activity.setdefault("notes", "")
    activity.setdefault("description", "")
    activity.setdefault("location", "")


def optimize(plan: dict, prefs: Preferences) -> dict:
    """Order the day, insert local transit, and fit the group budget."""
    for day in plan["days"]:
        arrival = []
        departure = []
        stay = []
        content = []
        for activity in day["activities"]:
            leg = _leg(activity)
            if leg == "arrival":
                activity["leg"] = "arrival"
                arrival.append(activity)
            elif leg == "departure":
                activity["leg"] = "departure"
                departure.append(activity)
            elif activity.get("category") == "accommodation":
                stay.append(activity)
            elif activity.get("category") == "transport":
                continue
            else:
                content.append(activity)
        content = _trim(content, prefs.pace)
        sequence = arrival[:1] + content + departure[:1] + stay[:1]
        sequence = _insert_hops(sequence, prefs)
        _apply_times(sequence, prefs)
        for index, activity in enumerate(sequence):
            activity["sort_order"] = index
            _strip_internal(activity)
        day["activities"] = sequence
    _fit_budget(plan, float(prefs.budget or 0))
    for day in plan["days"]:
        for activity in day["activities"]:
            activity["estimated_cost"] = money(activity.get("estimated_cost"))
    return recompute_totals(plan)
