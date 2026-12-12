import asyncio
import re

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from ..deps import get_current_user
from ..http import call_store
from ..principal import CurrentUser
from ..schemas import ActivityPatch, Feedback, InviteRequest, Plan, Preferences, StatusUpdate, TripSummary
from ..services.exporter import to_json, to_markdown
from ..services.planner import generate_plan, regenerate_day
from ..store import get_store

router = APIRouter(prefix="/trips", tags=["Trips"])


def _filename(title: str, extension: str) -> str:
    stem = re.sub(r"[^a-z0-9]+", "-", (title or "fieldnote").lower()).strip("-") or "fieldnote"
    return f"{stem}.{extension}"


@router.get("", response_model=list[TripSummary])
async def list_trips(user: CurrentUser = Depends(get_current_user)):
    store = get_store(user)
    return await asyncio.to_thread(call_store, store.list_trips)


@router.post("", response_model=Plan)
async def create_trip(body: Plan, user: CurrentUser = Depends(get_current_user)):
    store = get_store(user)
    payload = body.model_dump(mode="json")
    return await asyncio.to_thread(call_store, lambda: store.create_trip(payload))


@router.get("/{trip_id}", response_model=Plan)
async def get_trip(trip_id: str, user: CurrentUser = Depends(get_current_user)):
    store = get_store(user)
    return await asyncio.to_thread(call_store, lambda: store.get_trip(trip_id))


@router.patch("/{trip_id}", response_model=Plan)
async def set_status(trip_id: str, body: StatusUpdate, user: CurrentUser = Depends(get_current_user)):
    store = get_store(user)
    return await asyncio.to_thread(call_store, lambda: store.set_status(trip_id, body.status))


@router.delete("/{trip_id}")
async def delete_trip(trip_id: str, user: CurrentUser = Depends(get_current_user)):
    store = get_store(user)
    await asyncio.to_thread(call_store, lambda: store.delete_trip(trip_id))
    return {"ok": True}


@router.post("/{trip_id}/invites", response_model=Plan)
async def invite(trip_id: str, body: InviteRequest, user: CurrentUser = Depends(get_current_user)):
    store = get_store(user)
    return await asyncio.to_thread(call_store, lambda: store.invite(trip_id, body.email))


@router.patch("/{trip_id}/activities/{activity_id}", response_model=Plan)
async def update_activity(
    trip_id: str,
    activity_id: str,
    body: ActivityPatch,
    user: CurrentUser = Depends(get_current_user),
):
    store = get_store(user)
    fields = body.model_dump(exclude_unset=True)
    return await asyncio.to_thread(call_store, lambda: store.update_activity(trip_id, activity_id, fields))


@router.post("/{trip_id}/regenerate", response_model=Plan)
async def regenerate_trip(trip_id: str, body: Feedback, user: CurrentUser = Depends(get_current_user)):
    store = get_store(user)
    trip = await asyncio.to_thread(call_store, lambda: store.get_trip(trip_id))
    prefs = Preferences.model_validate(trip)
    plan = await generate_plan(prefs, body.feedback)
    return await asyncio.to_thread(call_store, lambda: store.replace_plan(trip_id, plan))


@router.post("/{trip_id}/days/{day_number}/regenerate", response_model=Plan)
async def regenerate_one_day(
    trip_id: str,
    day_number: int,
    body: Feedback,
    user: CurrentUser = Depends(get_current_user),
):
    store = get_store(user)
    trip = await asyncio.to_thread(call_store, lambda: store.get_trip(trip_id))
    if day_number < 1 or day_number > len(trip.get("days") or []):
        raise HTTPException(status_code=400, detail="That day is not on this trip")
    prefs = Preferences.model_validate(trip)
    plan = await regenerate_day(prefs, day_number, body.feedback, trip)
    return await asyncio.to_thread(call_store, lambda: store.replace_plan(trip_id, plan))


@router.get("/{trip_id}/export")
async def export_trip(trip_id: str, format: str = "markdown", user: CurrentUser = Depends(get_current_user)):
    if format not in {"markdown", "json"}:
        raise HTTPException(status_code=400, detail="format must be markdown or json")
    store = get_store(user)
    trip = await asyncio.to_thread(call_store, lambda: store.get_trip(trip_id))
    if format == "json":
        content = to_json(trip)
        media = "application/json"
        name = _filename(trip.get("title"), "json")
    else:
        content = to_markdown(trip)
        media = "text/markdown; charset=utf-8"
        name = _filename(trip.get("title"), "md")
    return Response(content=content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})
