import json
import logging
import threading
import uuid
from copy import deepcopy
from datetime import datetime, timezone

from .config import get_settings
from .principal import CurrentUser
from .services.optimizer import recompute_totals
from .util import as_date_str, db_message, money, norm_hhmm, time_block_for

logger = logging.getLogger("fieldnote.store")


class NotFound(Exception):
    pass


class Forbidden(Exception):
    pass


class BadRequest(Exception):
    pass


class DatabaseError(Exception):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _assign_ids(plan: dict) -> dict:
    for day in plan.get("days") or []:
        day["id"] = day.get("id") or str(uuid.uuid4())
        for index, activity in enumerate(day.get("activities") or []):
            activity["id"] = activity.get("id") or str(uuid.uuid4())
            activity["sort_order"] = index
            activity.pop("leg", None)
            activity.pop("meal", None)
            activity["estimated_cost"] = money(activity.get("estimated_cost"))
            activity["start_time"] = norm_hhmm(activity.get("start_time"))
            activity["end_time"] = norm_hhmm(activity.get("end_time"), "10:00")
            activity.setdefault("notes", "")
            activity.setdefault("description", "")
            activity.setdefault("location", "")
    recompute_totals(plan)
    return plan


def _check_days(plan: dict) -> None:
    if not plan.get("days"):
        raise BadRequest("Itinerary has no days")
    for day in plan["days"]:
        if not day.get("activities"):
            raise BadRequest(f"Day {day.get('day_number')} has no activities")


class FileStore:
    _lock = threading.Lock()

    def __init__(self, user: CurrentUser, path=None):
        self.user = user
        self.path = path or get_settings().data_file

    def _load(self) -> dict:
        if not self.path.exists():
            return {"users": {}}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _bucket(self, data: dict) -> dict:
        users = data.setdefault("users", {})
        bucket = users.setdefault(self.user.id, {"trips": {}, "recommendations": []})
        bucket.setdefault("trips", {})
        bucket.setdefault("recommendations", [])
        return bucket

    def list_trips(self) -> list[dict]:
        with self._lock:
            bucket = self._bucket(self._load())
            trips = list(bucket["trips"].values())
        trips.sort(key=lambda trip: trip.get("updated_at") or "", reverse=True)
        return [_summary(trip) for trip in trips]

    def get_trip(self, trip_id: str) -> dict:
        with self._lock:
            bucket = self._bucket(self._load())
            trip = bucket["trips"].get(trip_id)
        if not trip:
            raise NotFound(trip_id)
        return deepcopy(trip)

    def create_trip(self, plan: dict) -> dict:
        _check_days(plan)
        plan = _assign_ids(deepcopy(plan))
        plan["id"] = str(uuid.uuid4())
        plan["created_at"] = _now()
        plan["updated_at"] = plan["created_at"]
        plan["status"] = plan.get("status") or "saved"
        plan["invites"] = plan.get("invites") or []
        with self._lock:
            data = self._load()
            bucket = self._bucket(data)
            bucket["trips"][plan["id"]] = plan
            self._save(data)
        return deepcopy(plan)

    def replace_plan(self, trip_id: str, plan: dict) -> dict:
        _check_days(plan)
        with self._lock:
            data = self._load()
            bucket = self._bucket(data)
            existing = bucket["trips"].get(trip_id)
            if not existing:
                raise NotFound(trip_id)
            updated = _assign_ids(deepcopy(plan))
            updated["id"] = trip_id
            updated["created_at"] = existing.get("created_at")
            updated["status"] = existing.get("status") or "saved"
            updated["invites"] = existing.get("invites") or []
            updated["updated_at"] = _now()
            bucket["trips"][trip_id] = updated
            self._save(data)
        return deepcopy(updated)

    def update_activity(self, trip_id: str, activity_id: str, fields: dict) -> dict:
        with self._lock:
            data = self._load()
            bucket = self._bucket(data)
            trip = bucket["trips"].get(trip_id)
            if not trip:
                raise NotFound(trip_id)
            target = _find_activity(trip, activity_id)
            if not target:
                raise NotFound(activity_id)
            _apply_fields(target, fields)
            recompute_totals(trip)
            trip["updated_at"] = _now()
            self._save(data)
            return deepcopy(trip)

    def set_status(self, trip_id: str, status: str) -> dict:
        with self._lock:
            data = self._load()
            bucket = self._bucket(data)
            trip = bucket["trips"].get(trip_id)
            if not trip:
                raise NotFound(trip_id)
            trip["status"] = status
            trip["updated_at"] = _now()
            self._save(data)
            return deepcopy(trip)

    def delete_trip(self, trip_id: str) -> None:
        with self._lock:
            data = self._load()
            bucket = self._bucket(data)
            if trip_id not in bucket["trips"]:
                raise NotFound(trip_id)
            del bucket["trips"][trip_id]
            self._save(data)

    def invite(self, trip_id: str, email: str) -> dict:
        with self._lock:
            data = self._load()
            bucket = self._bucket(data)
            trip = bucket["trips"].get(trip_id)
            if not trip:
                raise NotFound(trip_id)
            invites = trip.setdefault("invites", [])
            if not any(item.get("email") == email for item in invites):
                invites.append({"id": str(uuid.uuid4()), "email": email, "role": "editor"})
            trip["updated_at"] = _now()
            self._save(data)
            return deepcopy(trip)

    def cache_recommendations(self, query: dict, results: list) -> None:
        with self._lock:
            data = self._load()
            bucket = self._bucket(data)
            bucket["recommendations"].append({"query": query, "results": results, "created_at": _now()})
            bucket["recommendations"] = bucket["recommendations"][-10:]
            self._save(data)


class SupabaseStore:
    def __init__(self, user: CurrentUser):
        self.user = user
        self.settings = get_settings()

    def _client(self):
        from supabase import create_client

        client = create_client(self.settings.supabase_url, self.settings.supabase_anon_key)
        client.postgrest.auth(self.user.token)
        return client

    def _service(self):
        if not self.settings.supabase_service_role_key:
            return None
        from supabase import create_client

        return create_client(self.settings.supabase_url, self.settings.supabase_service_role_key)

    def _run(self, fn):
        try:
            return fn()
        except (NotFound, Forbidden, BadRequest):
            raise
        except Exception as exc:
            logger.warning("Supabase error: %s", exc)
            raise DatabaseError(
                "Supabase error: "
                + db_message(exc)
                + ". Confirm supabase/schema.sql has been run and the API keys match this project."
            ) from exc

    def _ensure_profile(self, client) -> None:
        payload = {"id": self.user.id, "email": self.user.email or None}
        if self.user.full_name:
            payload["full_name"] = self.user.full_name
        client.table("profiles").upsert(payload).execute()

    def list_trips(self) -> list[dict]:
        def fn():
            client = self._client()
            result = (
                client.table("trips")
                .select(
                    "id, title, destination, start_date, end_date, budget, currency, travelers, "
                    "travel_style, pace, vibe, status, estimated_cost, summary, updated_at"
                )
                .order("updated_at", desc=True)
                .execute()
            )
            return [_summary(row) for row in result.data or []]

        return self._run(fn)

    def get_trip(self, trip_id: str) -> dict:
        def fn():
            client = self._client()
            return self._hydrate(client, trip_id)

        return self._run(fn)

    def create_trip(self, plan: dict) -> dict:
        def fn():
            _check_days(plan)
            plan_copy = _assign_ids(deepcopy(plan))
            trip_id = str(uuid.uuid4())
            plan_copy["id"] = trip_id
            client = self._client()
            self._ensure_profile(client)
            try:
                client.table("trips").insert(_trip_row(self.user.id, plan_copy, trip_id)).execute()
                self._insert_days(client, trip_id, plan_copy)
            except Exception:
                client.table("trips").delete().eq("id", trip_id).execute()
                raise
            return self._hydrate(client, trip_id)

        return self._run(fn)

    def replace_plan(self, trip_id: str, plan: dict) -> dict:
        def fn():
            _check_days(plan)
            client = self._client()
            existing = self._owner_row(client, trip_id)
            updated = _assign_ids(deepcopy(plan))
            client.table("itinerary_days").delete().eq("trip_id", trip_id).execute()
            client.table("trips").update(
                {
                    "title": updated["title"],
                    "summary": updated.get("summary") or "",
                    "estimated_cost": money(updated.get("estimated_cost")),
                    "generation_source": updated.get("generation_source"),
                }
            ).eq("id", trip_id).execute()
            self._insert_days(client, trip_id, updated)
            _ = existing
            return self._hydrate(client, trip_id)

        return self._run(fn)

    def update_activity(self, trip_id: str, activity_id: str, fields: dict) -> dict:
        def fn():
            client = self._client()
            self._owner_row(client, trip_id)
            trip = self._hydrate(client, trip_id)
            target = _find_activity(trip, activity_id)
            if not target:
                raise NotFound(activity_id)
            _apply_fields(target, fields)
            client.table("activities").update(
                {
                    "title": target["title"],
                    "description": target.get("description") or "",
                    "location": target.get("location") or "",
                    "start_time": target["start_time"],
                    "end_time": target["end_time"],
                    "time_block": target["time_block"],
                    "estimated_cost": money(target.get("estimated_cost")),
                    "notes": target.get("notes") or "",
                    "category": target["category"],
                }
            ).eq("id", activity_id).eq("trip_id", trip_id).execute()
            recompute_totals(trip)
            self._write_totals(client, trip)
            return self._hydrate(client, trip_id)

        return self._run(fn)

    def set_status(self, trip_id: str, status: str) -> dict:
        def fn():
            client = self._client()
            self._owner_row(client, trip_id)
            client.table("trips").update({"status": status}).eq("id", trip_id).execute()
            return self._hydrate(client, trip_id)

        return self._run(fn)

    def delete_trip(self, trip_id: str) -> None:
        def fn():
            client = self._client()
            self._owner_row(client, trip_id)
            client.table("trips").delete().eq("id", trip_id).execute()

        self._run(fn)

    def invite(self, trip_id: str, email: str) -> dict:
        def fn():
            client = self._client()
            self._owner_row(client, trip_id)
            client.table("trip_invites").upsert(
                {"trip_id": trip_id, "email": email, "role": "editor"},
                on_conflict="trip_id,email",
            ).execute()
            service = self._service()
            if service:
                try:
                    found = service.table("profiles").select("id, email").ilike("email", email).limit(1).execute()
                    if found.data:
                        service.table("trip_members").upsert(
                            {"trip_id": trip_id, "user_id": found.data[0]["id"], "role": "editor"},
                            on_conflict="trip_id,user_id",
                        ).execute()
                except Exception as exc:
                    logger.warning("Invite saved but member link failed: %s", exc)
            return self._hydrate(client, trip_id)

        return self._run(fn)

    def cache_recommendations(self, query: dict, results: list) -> None:
        try:
            client = self._client()
            self._ensure_profile(client)
            client.table("recommendations").insert(
                {"user_id": self.user.id, "query": query, "results": results}
            ).execute()
        except Exception as exc:
            logger.warning("Recommendation cache skipped: %s", exc)

    def _owner_row(self, client, trip_id: str) -> dict:
        result = client.table("trips").select("id, owner_id").eq("id", trip_id).limit(1).execute()
        rows = result.data or []
        if not rows:
            raise NotFound(trip_id)
        if rows[0]["owner_id"] != self.user.id:
            raise Forbidden("Only the owner can change this trip")
        return rows[0]

    def _hydrate(self, client, trip_id: str) -> dict:
        trip_result = client.table("trips").select("*").eq("id", trip_id).limit(1).execute()
        rows = trip_result.data or []
        if not rows:
            raise NotFound(trip_id)
        days = (
            client.table("itinerary_days").select("*").eq("trip_id", trip_id).order("day_number").execute().data
            or []
        )
        activities = client.table("activities").select("*").eq("trip_id", trip_id).order("sort_order").execute().data or []
        invites = client.table("trip_invites").select("id, email, role").eq("trip_id", trip_id).execute().data or []
        by_day: dict[str, list] = {}
        for activity in activities:
            by_day.setdefault(activity["day_id"], []).append(_activity_from_row(activity))
        plan = _trip_from_row(rows[0])
        plan["days"] = []
        for day in days:
            mapped = _day_from_row(day)
            mapped["activities"] = sorted(by_day.get(day["id"], []), key=lambda item: item["sort_order"])
            plan["days"].append(mapped)
        plan["invites"] = invites
        return plan

    def _insert_days(self, client, trip_id: str, plan: dict) -> None:
        day_rows = [_day_row(trip_id, day) for day in plan["days"]]
        client.table("itinerary_days").insert(day_rows).execute()
        activity_rows = []
        for day in plan["days"]:
            for activity in day["activities"]:
                activity_rows.append(_activity_row(trip_id, day["id"], activity))
        if activity_rows:
            client.table("activities").insert(activity_rows).execute()

    def _write_totals(self, client, trip: dict) -> None:
        for day in trip["days"]:
            client.table("itinerary_days").update({"estimated_cost": money(day["estimated_cost"])}).eq("id", day["id"]).execute()
        client.table("trips").update({"estimated_cost": money(trip["estimated_cost"])}).eq("id", trip["id"]).execute()


def get_store(user: CurrentUser):
    if user.demo or not get_settings().supabase_enabled:
        return FileStore(user)
    return SupabaseStore(user)


def _summary(trip: dict) -> dict:
    return {
        "id": trip["id"],
        "title": trip.get("title") or trip.get("destination"),
        "destination": trip.get("destination"),
        "start_date": as_date_str(trip.get("start_date")),
        "end_date": as_date_str(trip.get("end_date")),
        "budget": money(trip.get("budget")),
        "currency": trip.get("currency") or "USD",
        "travelers": int(trip.get("travelers") or 1),
        "travel_style": trip.get("travel_style"),
        "pace": trip.get("pace"),
        "vibe": trip.get("vibe"),
        "status": trip.get("status") or "saved",
        "estimated_cost": money(trip.get("estimated_cost")),
        "summary": trip.get("summary") or "",
        "updated_at": trip.get("updated_at"),
    }


def _find_activity(trip: dict, activity_id: str) -> dict | None:
    for day in trip.get("days") or []:
        for activity in day.get("activities") or []:
            if activity.get("id") == activity_id:
                return activity
    return None


def _apply_fields(activity: dict, fields: dict) -> None:
    for key, value in fields.items():
        if value is None:
            continue
        if key in {"start_time", "end_time"}:
            activity[key] = norm_hhmm(value, activity.get(key) or "09:00")
        else:
            activity[key] = value
    if "start_time" in fields and fields.get("start_time"):
        activity["time_block"] = time_block_for(activity["start_time"])
    if "time_block" in fields and fields.get("time_block"):
        activity["time_block"] = fields["time_block"]


def _trip_row(user_id: str, plan: dict, trip_id: str) -> dict:
    return {
        "id": trip_id,
        "owner_id": user_id,
        "title": plan["title"],
        "destination": plan["destination"],
        "origin": plan.get("origin") or None,
        "start_date": as_date_str(plan["start_date"]),
        "end_date": as_date_str(plan["end_date"]),
        "budget": money(plan.get("budget")),
        "currency": plan.get("currency") or "USD",
        "travelers": int(plan.get("travelers") or 1),
        "travel_style": plan["travel_style"],
        "pace": plan["pace"],
        "vibe": plan["vibe"],
        "interests": plan.get("interests") or [],
        "dietary": plan.get("dietary") or "none",
        "accommodation": plan["accommodation"],
        "transport": plan["transport"],
        "notes": plan.get("notes") or None,
        "status": plan.get("status") or "saved",
        "estimated_cost": money(plan.get("estimated_cost")),
        "summary": plan.get("summary") or None,
        "generation_source": plan.get("generation_source"),
    }


def _day_row(trip_id: str, day: dict) -> dict:
    return {
        "id": day["id"],
        "trip_id": trip_id,
        "day_number": day["day_number"],
        "day_date": as_date_str(day["day_date"]),
        "title": day["title"],
        "theme": day.get("theme") or None,
        "summary": day.get("summary") or None,
        "estimated_cost": money(day.get("estimated_cost")),
    }


def _activity_row(trip_id: str, day_id: str, activity: dict) -> dict:
    return {
        "id": activity["id"],
        "day_id": day_id,
        "trip_id": trip_id,
        "sort_order": activity.get("sort_order") or 0,
        "time_block": activity.get("time_block") or "morning",
        "start_time": norm_hhmm(activity.get("start_time")),
        "end_time": norm_hhmm(activity.get("end_time"), "10:00"),
        "title": activity["title"],
        "category": activity["category"],
        "description": activity.get("description") or None,
        "location": activity.get("location") or None,
        "estimated_cost": money(activity.get("estimated_cost")),
        "notes": activity.get("notes") or None,
    }


def _trip_from_row(row: dict) -> dict:
    return {
        "id": row["id"],
        "destination": row["destination"],
        "origin": row.get("origin") or "",
        "start_date": as_date_str(row["start_date"]),
        "end_date": as_date_str(row["end_date"]),
        "budget": money(row.get("budget")),
        "currency": row.get("currency") or "USD",
        "travelers": int(row.get("travelers") or 1),
        "travel_style": row["travel_style"],
        "pace": row["pace"],
        "vibe": row["vibe"],
        "interests": row.get("interests") or [],
        "dietary": row.get("dietary") or "none",
        "accommodation": row["accommodation"],
        "transport": row["transport"],
        "notes": row.get("notes") or "",
        "title": row.get("title") or "",
        "summary": row.get("summary") or "",
        "estimated_cost": money(row.get("estimated_cost")),
        "status": row.get("status") or "saved",
        "generation_source": row.get("generation_source"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _day_from_row(row: dict) -> dict:
    return {
        "id": row["id"],
        "day_number": row["day_number"],
        "day_date": as_date_str(row["day_date"]),
        "title": row.get("title") or "",
        "theme": row.get("theme") or "",
        "summary": row.get("summary") or "",
        "estimated_cost": money(row.get("estimated_cost")),
        "activities": [],
    }


def _activity_from_row(row: dict) -> dict:
    return {
        "id": row["id"],
        "sort_order": row.get("sort_order") or 0,
        "time_block": row.get("time_block") or "morning",
        "start_time": norm_hhmm(row.get("start_time")),
        "end_time": norm_hhmm(row.get("end_time")),
        "title": row.get("title") or "",
        "category": row.get("category") or "experience",
        "description": row.get("description") or "",
        "location": row.get("location") or "",
        "estimated_cost": money(row.get("estimated_cost")),
        "notes": row.get("notes") or "",
    }
