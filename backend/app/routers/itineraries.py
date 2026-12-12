from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from app.models.itinerary import (
    DayPlan,
    ItineraryData,
    RefineDayRequest,
    SaveItineraryRequest,
    TripRequest,
)
from app.services.ai_generator import generate_itinerary, refine_day_plan
from app.services import supabase_client

router = APIRouter(prefix="/api/itineraries", tags=["itineraries"])


@router.post("/generate", response_model=ItineraryData)
async def generate_trip_itinerary(request: TripRequest):
    """Generate a personalized day-by-day travel itinerary using AI."""
    try:
        return await generate_itinerary(request)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate itinerary: {exc}") from exc


@router.post("/refine-day", response_model=DayPlan)
async def refine_trip_day(request: RefineDayRequest):
    """Refine or regenerate a specific day of an itinerary."""
    try:
        return await refine_day_plan(request)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to refine day: {exc}") from exc


@router.get("")
async def get_saved_itineraries(user_id: Optional[str] = Query(default=None)):
    """List saved itineraries, optionally filtered by user_id."""
    return {"items": supabase_client.list_itineraries(user_id=user_id)}


@router.post("")
async def save_itinerary(payload: SaveItineraryRequest):
    """Save a generated itinerary to Supabase (or in-memory fallback)."""
    return supabase_client.create_itinerary(payload)


@router.put("/{itinerary_id}")
async def update_saved_itinerary(itinerary_id: str, payload: SaveItineraryRequest):
    """Update an existing saved itinerary."""
    updated = supabase_client.update_itinerary(itinerary_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Itinerary not found")
    return updated


@router.delete("/{itinerary_id}")
async def delete_saved_itinerary(itinerary_id: str):
    """Delete a saved itinerary."""
    deleted = supabase_client.delete_itinerary(itinerary_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Itinerary not found")
    return {"status": "deleted", "id": itinerary_id}
