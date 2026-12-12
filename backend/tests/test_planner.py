from datetime import date

import pytest
from pydantic import ValidationError

from app.principal import CurrentUser
from app.schemas import Plan, Preferences, RecommendRequest
from app.services.engine import build_itinerary, coerce_external_plan, recommend_destinations
from app.services.exporter import to_markdown
from app.services.optimizer import optimize
from app.services.prompts import plan_messages
from app.store import FileStore, NotFound


def prefs(**kwargs) -> Preferences:
    base = dict(
        destination="Lisbon, Portugal",
        start_date=date(2026, 6, 12),
        end_date=date(2026, 6, 14),
        budget=900,
        interests=["food", "sightseeing"],
        travel_style="solo",
        pace="balanced",
        vibe="foodie",
        accommodation="midrange",
        transport="public",
        dietary="none",
    )
    base.update(kwargs)
    return Preferences(**base)


def content(day: dict) -> list[dict]:
    return [item for item in day["activities"] if item["category"] not in {"transport", "accommodation"}]


def test_three_day_shape_and_budget():
    plan = build_itinerary(prefs())
    validated = Plan.model_validate(plan)
    assert validated.day_count == 3
    assert len(plan["days"]) == 3
    assert abs(plan["estimated_cost"] - 900) < 0.05
    rolled = round(sum(day["estimated_cost"] for day in plan["days"]), 2)
    assert abs(rolled - plan["estimated_cost"]) < 0.05
    assert any(item["title"].startswith("Arrive") for item in plan["days"][0]["activities"])
    assert any(item["category"] == "accommodation" for item in plan["days"][-1]["activities"])
    assert len(content(plan["days"][1])) == 4
    assert any(item["category"] == "transport" for item in plan["days"][1]["activities"])
    times = [item["start_time"] for item in plan["days"][1]["activities"]]
    assert times == sorted(times)


def test_pace_changes_density():
    relaxed = build_itinerary(prefs(pace="relaxed"))
    packed = build_itinerary(prefs(pace="packed", budget=1400))
    assert len(content(relaxed["days"][1])) == 3
    assert len(content(packed["days"][1])) == 6


def test_dietary_and_food_interest_show_up():
    plan = build_itinerary(prefs(dietary="vegetarian", interests=["food"], vibe="foodie"))
    titles = [item["title"] for day in plan["days"] for item in day["activities"]]
    assert any(item["category"] == "dining" and "Vegetarian" in item["title"] for day in plan["days"] for item in day["activities"])
    assert any("Market" in title or "tasting" in title.lower() or "bakery" in title.lower() for title in titles)


def test_focus_day_changes_only_that_day():
    original = build_itinerary(prefs())
    updated = build_itinerary(prefs(), feedback="more museums please", focus_day=2)
    assert original["days"][0]["title"] == updated["days"][0]["title"]
    assert original["days"][1]["title"] != updated["days"][1]["title"]
    assert "Adjusted for: more museums please" in updated["days"][1]["summary"]


def test_open_budget_still_has_prices():
    plan = build_itinerary(prefs(budget=0))
    assert plan["estimated_cost"] > 0


def test_optimize_trims_extra_stops():
    trip = prefs(pace="relaxed")
    plan = build_itinerary(trip)
    extra = dict(plan["days"][1]["activities"][0])
    extra["category"] = "experience"
    extra["title"] = "Extra stop that should be cut"
    plan["days"][1]["activities"].insert(0, extra)
    plan["days"][1]["activities"].insert(0, dict(extra, title="Another extra stop"))
    optimized = optimize(plan, trip)
    assert len(content(optimized["days"][1])) == 3


def test_prompt_carries_the_brief():
    messages = plan_messages(prefs(notes="anniversary dinner"), "add a viewpoint")
    blob = "\n".join(message["content"] for message in messages)
    assert "Lisbon, Portugal" in blob
    assert "anniversary dinner" in blob
    assert "add a viewpoint" in blob
    assert "JSON" in blob


def test_rejects_backwards_dates():
    with pytest.raises(ValidationError):
        prefs(start_date=date(2026, 6, 14), end_date=date(2026, 6, 12))


def test_coerce_repairs_model_categories():
    raw = {
        "title": "Lisbon, slowly",
        "summary": "A test payload.",
        "days": [
            {"title": "One", "activities": [{"title": "Market lunch", "category": "food", "estimated_cost": 30}]},
            {"title": "Two", "activities": [{"title": "Castle", "category": "sight", "estimated_cost": 12}]},
            {"title": "Three", "activities": [{"title": "Tram", "category": "transit", "estimated_cost": 8}]},
        ],
    }
    plan = coerce_external_plan(raw, prefs())
    assert plan is not None
    assert plan["days"][0]["activities"][0]["category"] == "dining"
    assert plan["days"][1]["activities"][0]["category"] == "attraction"
    assert coerce_external_plan({"days": []}, prefs()) is None


def test_recommendations_prefer_adventure_cities():
    results = recommend_destinations(
        RecommendRequest(interests=["adventure"], vibe="adventure", travel_style="group", accommodation="budget", budget=1800)
    )
    assert results[0]["match_score"] >= results[-1]["match_score"]
    assert results[0]["destination"] in {"Queenstown, New Zealand", "Banff, Canada", "Reykjavik, Iceland"}


def test_markdown_export_includes_the_plan():
    plan = build_itinerary(prefs())
    document = to_markdown(plan)
    assert document.startswith("# ")
    assert "Lisbon, Portugal" in document
    assert "Day 1:" in document


def test_file_store_roundtrip(tmp_path):
    user = CurrentUser(id="demo-user", email="demo@fieldnote.local", demo=True)
    store = FileStore(user, tmp_path / "trips.json")
    saved = store.create_trip(build_itinerary(prefs()))
    loaded = store.get_trip(saved["id"])
    activity_id = loaded["days"][0]["activities"][0]["id"]
    edited = store.update_activity(saved["id"], activity_id, {"title": "Changed stop", "notes": "Bring cash"})
    found = next(item for day in edited["days"] for item in day["activities"] if item["id"] == activity_id)
    assert found["title"] == "Changed stop"
    assert found["notes"] == "Bring cash"
    rolled = round(sum(day["estimated_cost"] for day in edited["days"]), 2)
    assert abs(rolled - edited["estimated_cost"]) < 0.05
    shared = store.invite(saved["id"], "friend@example.com")
    assert shared["invites"][0]["email"] == "friend@example.com"
    assert len(store.list_trips()) == 1
    store.delete_trip(saved["id"])
    assert store.list_trips() == []
    with pytest.raises(NotFound):
        store.get_trip(saved["id"])
