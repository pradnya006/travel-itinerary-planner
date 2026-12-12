import json


def to_markdown(trip: dict) -> str:
    who = "1 traveler" if int(trip.get("travelers") or 1) == 1 else f"{trip.get('travelers')} travelers"
    lines = [
        f"# {trip.get('title') or trip.get('destination')}",
        "",
        trip.get("summary") or "",
        "",
        f"- Destination: {trip.get('destination')}",
        f"- Dates: {trip.get('start_date')} to {trip.get('end_date')}",
        f"- Travelers: {who}",
        f"- Style: {trip.get('travel_style')} · {trip.get('pace')} pace · {trip.get('vibe')} vibe",
        f"- Budget: {trip.get('budget')} {trip.get('currency')}",
        f"- Estimated on-the-ground cost: {trip.get('estimated_cost')} {trip.get('currency')}",
        "",
    ]
    if trip.get("notes"):
        lines.extend([f"Notes: {trip['notes']}", ""])
    for day in trip.get("days") or []:
        lines.append(f"## Day {day.get('day_number')}: {day.get('title')} ({day.get('day_date')})")
        if day.get("summary"):
            lines.append("")
            lines.append(day["summary"])
        lines.append("")
        for activity in day.get("activities") or []:
            start = activity.get("start_time") or ""
            end = activity.get("end_time") or ""
            cost = activity.get("estimated_cost") or 0
            lines.append(
                f"- **{start}–{end}** {activity.get('title')} "
                f"({activity.get('category')}) — {activity.get('location') or 'Location flexible'}"
            )
            if activity.get("description"):
                lines.append(f"  {activity['description']}")
            lines.append(f"  Est. {cost} {trip.get('currency') or ''}".rstrip())
            if activity.get("notes"):
                lines.append(f"  Note: {activity['notes']}")
        lines.append("")
    lines.append("Estimates are planning numbers scaled to the budget, not live prices. Flights are not included.")
    lines.append("")
    return "\n".join(lines)


def to_json(trip: dict) -> str:
    return json.dumps(trip, indent=2, default=str)
