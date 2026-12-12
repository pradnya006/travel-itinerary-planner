from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4
from supabase import Client, create_client

from app.config import settings
from app.models.itinerary import SaveItineraryRequest

_memory_store: dict[str, dict[str, Any]] = {}


def _get_client() -> Optional[Client]:
    if (
        settings.supabase_url
        and settings.supabase_key
        and "your-project-id" not in settings.supabase_url
        and "your_supabase" not in settings.supabase_key
    ):
        return create_client(settings.supabase_url, settings.supabase_key)
    return None


def list_itineraries(user_id: Optional[str] = None) -> list[dict[str, Any]]:
    client = _get_client()
    if client:
        query = client.table("itineraries").select("*").order("created_at", desc=True)
        if user_id:
            query = query.eq("user_id", user_id)
        res = query.execute()
        return res.data or []

    items = list(_memory_store.values())
    if user_id:
        items = [item for item in items if item.get("user_id") == user_id]
    return sorted(items, key=lambda x: x["created_at"], reverse=True)


def create_itinerary(payload: SaveItineraryRequest) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    record = {
        "id": str(uuid4()),
        "user_id": payload.user_id,
        "title": payload.title,
        "destination": payload.destination,
        "start_date": payload.start_date,
        "end_date": payload.end_date,
        "budget": payload.budget,
        "travel_style": payload.travel_style,
        "group_size": payload.group_size,
        "itinerary_data": payload.itinerary_data.model_dump(),
        "created_at": now,
        "updated_at": now,
    }

    client = _get_client()
    if client:
        res = client.table("itineraries").insert(record).execute()
        return res.data[0] if res.data else record

    _memory_store[record["id"]] = record
    return record


def update_itinerary(itinerary_id: str, payload: SaveItineraryRequest) -> Optional[dict[str, Any]]:
    now = datetime.now(timezone.utc).isoformat()
    updates = {
        "title": payload.title,
        "destination": payload.destination,
        "start_date": payload.start_date,
        "end_date": payload.end_date,
        "budget": payload.budget,
        "travel_style": payload.travel_style,
        "group_size": payload.group_size,
        "itinerary_data": payload.itinerary_data.model_dump(),
        "updated_at": now,
    }

    client = _get_client()
    if client:
        res = client.table("itineraries").update(updates).eq("id", itinerary_id).execute()
        return res.data[0] if res.data else None

    if itinerary_id in _memory_store:
        _memory_store[itinerary_id].update(updates)
        return _memory_store[itinerary_id]
    return None


def delete_itinerary(itinerary_id: str) -> bool:
    client = _get_client()
    if client:
        res = client.table("itineraries").delete().eq("id", itinerary_id).execute()
        return bool(res.data)

    return _memory_store.pop(itinerary_id, None) is not None
