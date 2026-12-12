"""Prompt construction for itinerary generation. The model fills places; the optimizer fixes time and budget."""

from ..schemas import Preferences
from ..util import short_name

PACE_LIMIT = {"relaxed": 3, "balanced": 4, "packed": 6}


def _brief(prefs: Preferences) -> str:
    interests = ", ".join(prefs.interests) if prefs.interests else "food, sightseeing"
    who = "1 traveler" if prefs.travelers == 1 else f"{prefs.travelers} travelers"
    notes = prefs.notes.strip() or "None"
    origin = prefs.origin.strip() or "unspecified"
    return f"""Destination: {prefs.destination}
Origin: {origin}
Dates: {prefs.start_date.isoformat()} to {prefs.end_date.isoformat()} ({prefs.day_count} days)
Travelers: {who}
Style: {prefs.travel_style}
Pace: {prefs.pace} — at most {PACE_LIMIT[prefs.pace]} attractions, meals, and experiences per day, plus lodging
Vibe: {prefs.vibe}
Interests: {interests}
Dietary: {prefs.dietary}
Accommodation: {prefs.accommodation}
Local transport: {prefs.transport}
Budget: {prefs.budget:.0f} {prefs.currency} for the whole group, on the ground. This is a target, not a suggestion to ignore.
Notes: {notes}"""


_SCHEMA = """{
  "title": "short trip title",
  "summary": "two sentences",
  "days": [
    {
      "title": "day headline",
      "theme": "one phrase",
      "summary": "one sentence",
      "activities": [
        {
          "title": "specific place or activity",
          "category": "attraction | dining | accommodation | transport | experience",
          "description": "one or two practical sentences",
          "location": "neighborhood, city",
          "estimated_cost": 0
        }
      ]
    }
  ]
}"""


def plan_messages(prefs: Preferences, feedback: str = "") -> list[dict]:
    change = ""
    if feedback.strip():
        change = f"\nApply this change across the trip: {feedback.strip()}\n"
    user = f"""Plan a day-by-day itinerary.

{_brief(prefs)}
{change}
Rules:
- Return JSON only, no markdown, matching this shape:
{_SCHEMA}
- Include exactly {prefs.day_count} days, in order, covering every date from the start date through the end date.
- Use real, specific places in {short_name(prefs.destination)}, clustered so each day stays in one or two areas.
- Put activities in chronological order. Do not invent flight prices.
- Include dinner, or one long meal on a relaxed day, and one lodging stop on every night except the departure day.
- On the first day include a local arrival transfer. On the last day include checkout and a local departure transfer.
- Respect the dietary requirement on every meal.
- estimated_cost is a number for the whole group in {prefs.currency}. Lodging is per night, not per person, unless the room count requires it.
- The tone should feel {prefs.vibe}, not like a generic top-10 list.
"""
    return [
        {
            "role": "system",
            "content": (
                "You are Fieldnote, a travel planner. You write concrete itineraries with neighborhoods, "
                "meal stops, lodging, and local transit. You respond with a single JSON object and nothing else."
            ),
        },
        {"role": "user", "content": user},
    ]


def day_messages(prefs: Preferences, day_number: int, feedback: str, existing_titles: list[str]) -> list[dict]:
    existing = ", ".join(existing_titles) if existing_titles else "none"
    change = feedback.strip() or "Offer a different mix of stops while keeping the same vibe and budget level."
    user = f"""Rewrite only day {day_number} of a trip to {prefs.destination}.

{_brief(prefs)}

Current stops on this day: {existing}
Change request: {change}

Return JSON only:
{{
  "title": "day headline",
  "theme": "one phrase",
  "summary": "one sentence",
  "activities": [
    {{
      "title": "specific place",
      "category": "attraction | dining | accommodation | transport | experience",
      "description": "one or two practical sentences",
      "location": "neighborhood, city",
      "estimated_cost": 0
    }}
  ]
}}
Keep lodging on the day unless it is the departure day. Do not repeat the current stops unless the request asks you to.
"""
    return [
        {
            "role": "system",
            "content": "You are Fieldnote, a travel planner. Respond with a single JSON object and nothing else.",
        },
        {"role": "user", "content": user},
    ]
