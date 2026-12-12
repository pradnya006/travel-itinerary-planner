import json
from datetime import datetime, timedelta
from google import genai
from google.genai import types

from app.config import settings
from app.models.itinerary import (
    Activity,
    DayPlan,
    ItineraryData,
    RefineDayRequest,
    TripRequest,
)


def _calculate_days(start_date: str, end_date: str) -> list[str]:
    """Return a list of YYYY-MM-DD date strings between start_date and end_date inclusive."""
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        if end < start:
            end = start
        num_days = min((end - start).days + 1, 14)
        return [(start + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(num_days)]
    except ValueError:
        return [start_date]


def _build_fallback_itinerary(req: TripRequest) -> ItineraryData:
    """Fallback itinerary when GEMINI_API_KEY is not configured."""
    dates = _calculate_days(req.start_date, req.end_date)
    per_day_budget = round(req.budget / max(len(dates), 1), 2)
    interests_text = ", ".join(req.interests) if req.interests else "sightseeing, local food"

    days: list[DayPlan] = []
    for idx, date_str in enumerate(dates, start=1):
        activities = [
            Activity(
                time="09:00 AM",
                title=f"{req.destination} Historic & Cultural Walk",
                category="attraction",
                description=f"Explore iconic landmarks tailored to {interests_text} with minimal transit.",
                location=f"Central {req.destination}",
                estimated_cost=round(per_day_budget * 0.2, 2),
                duration="2.5 hours",
            ),
            Activity(
                time="12:30 PM",
                title=f"Local Bistro & Regional Tasting",
                category="dining",
                description=f"Authentic local lunch spot suited for a {req.travel_style} pace.",
                location=f"Old Town, {req.destination}",
                estimated_cost=round(per_day_budget * 0.2, 2),
                duration="1.5 hours",
            ),
            Activity(
                time="02:30 PM",
                title=f"Curated Afternoon Experience",
                category="attraction",
                description=f"Afternoon highlight focused on {interests_text} for {req.group_size} traveler(s).",
                location=f"Arts & Culture District, {req.destination}",
                estimated_cost=round(per_day_budget * 0.25, 2),
                duration="2.5 hours",
            ),
            Activity(
                time="06:30 PM",
                title="Evening Transit & Scenic Sunset",
                category="transportation",
                description="Short local transit to the waterfront/viewpoint for sunset.",
                location=f"Waterfront, {req.destination}",
                estimated_cost=round(per_day_budget * 0.1, 2),
                duration="1 hour",
            ),
            Activity(
                time="08:00 PM",
                title=f"Check-in & Dinner near {req.destination} Center",
                category="accommodation",
                description=f"Comfortable {req.travel_style} stay with easy access to tomorrow's route.",
                location=f"Downtown, {req.destination}",
                estimated_cost=round(per_day_budget * 0.25, 2),
                duration="Overnight",
            ),
        ]
        days.append(
            DayPlan(
                day_number=idx,
                date=date_str,
                theme=f"Day {idx}: Discovering {req.destination}",
                summary=f"A {req.travel_style} route grouping nearby highlights in {req.destination} to minimize travel time.",
                activities=activities,
                daily_estimated_cost=per_day_budget,
                tips="Book popular attractions in advance and use local transit passes.",
            )
        )

    return ItineraryData(
        title=f"{len(dates)}-Day {req.destination} {req.travel_style.title()} Escape",
        destination=req.destination,
        duration_days=len(dates),
        total_estimated_cost=round(req.budget * 0.92, 2),
        currency=req.currency,
        travel_style=req.travel_style,
        group_size=req.group_size,
        overview=(
            f"Personalized {len(dates)}-day itinerary for {req.group_size} traveler(s) in {req.destination}, "
            f"crafted around {interests_text} with a {req.travel_style} pace."
        ),
        packing_tips=[
            "Comfortable walking shoes",
            "Portable power bank",
            "Weather-appropriate layers",
            "Digital & physical copies of reservations",
        ],
        days=days,
    )


async def generate_itinerary(req: TripRequest) -> ItineraryData:
    """Generate a structured day-by-day travel itinerary using Google Gemini."""
    if not settings.gemini_api_key or settings.gemini_api_key == "your_gemini_api_key_here":
        return _build_fallback_itinerary(req)

    dates = _calculate_days(req.start_date, req.end_date)
    interests_str = ", ".join(req.interests) if req.interests else "general sightseeing, local cuisine"
    notes_str = req.special_notes or "None"

    prompt = f"""
You are an expert AI travel planner. Create a detailed, realistic, logistically optimized day-by-day travel itinerary.

Trip Details:
- Destination: {req.destination}
- Dates: {dates[0]} to {dates[-1]} ({len(dates)} days)
- Total Budget: {req.budget} {req.currency} (for {req.group_size} traveler(s))
- Travel Style: {req.travel_style}
- Interests: {interests_str}
- Special Notes: {notes_str}

Requirements:
1. Group nearby attractions on the same day to minimize transit time.
2. Include a balanced mix of attractions, dining, accommodation, and transportation.
3. Keep total_estimated_cost within or close to the {req.budget} {req.currency} budget.
4. Provide realistic time slots, neighborhoods/locations, durations, and local tips.
5. Match the exact dates: {', '.join(dates)}.
"""

    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ItineraryData,
            temperature=0.7,
        ),
    )

    data = json.loads(response.text)
    return ItineraryData.model_validate(data)


async def refine_day_plan(req: RefineDayRequest) -> DayPlan:
    """Regenerate or refine a specific day of an itinerary based on user instructions."""
    if not settings.gemini_api_key or settings.gemini_api_key == "your_gemini_api_key_here":
        updated = req.day_plan.model_copy(deep=True)
        updated.theme = f"{updated.theme} (Refined)"
        updated.summary = f"Updated per request: {req.instruction}"
        return updated

    prompt = f"""
You are an expert AI travel planner. Refine Day {req.day_plan.day_number} ({req.day_plan.date}) of a trip to {req.destination}.
Travel Style: {req.travel_style} | Group Size: {req.group_size} | Currency: {req.currency}

Current Day Plan (JSON):
{req.day_plan.model_dump_json(indent=2)}

User's Refinement Instruction:
"{req.instruction}"

Return the updated DayPlan JSON keeping the same day_number ({req.day_plan.day_number}) and date ({req.day_plan.date}), with optimized routing and realistic costs.
"""

    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=DayPlan,
            temperature=0.7,
        ),
    )

    data = json.loads(response.text)
    return DayPlan.model_validate(data)
