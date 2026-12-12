from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .services.catalog import INTERESTS

TravelStyle = Literal["solo", "couple", "group", "family"]
Pace = Literal["relaxed", "balanced", "packed"]
Vibe = Literal["romantic", "adventure", "foodie", "culture", "luxury", "budget", "scenic", "balanced"]
Accommodation = Literal["budget", "midrange", "premium", "luxury"]
Transport = Literal["walk", "public", "rideshare", "rental", "mixed"]
Dietary = Literal["none", "vegetarian", "vegan", "halal", "gluten-free"]
Category = Literal["attraction", "dining", "accommodation", "transport", "experience"]
TimeBlock = Literal["morning", "afternoon", "evening", "night"]
TripStatus = Literal["draft", "saved", "archived"]


def _clean_interests(value: object) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        value = [part.strip() for part in value.split(",")]
    cleaned: list[str] = []
    for item in value:  # type: ignore[union-attr]
        key = str(item).strip().lower()
        if key in INTERESTS and key not in cleaned:
            cleaned.append(key)
    return cleaned


class Preferences(BaseModel):
    model_config = {"extra": "ignore"}

    destination: str = Field(min_length=2, max_length=120)
    origin: str = Field(default="", max_length=120)
    start_date: date
    end_date: date
    budget: float = Field(default=0, ge=0)
    currency: str = "USD"
    travelers: int = Field(default=1, ge=1, le=20)
    travel_style: TravelStyle = "solo"
    pace: Pace = "balanced"
    vibe: Vibe = "balanced"
    interests: list[str] = Field(default_factory=list)
    dietary: Dietary = "none"
    accommodation: Accommodation = "midrange"
    transport: Transport = "mixed"
    notes: str = Field(default="", max_length=2000)

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        code = (value or "USD").strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise ValueError("Currency must be a 3-letter code")
        return code

    @field_validator("interests", mode="before")
    @classmethod
    def interests_known(cls, value: object) -> list[str]:
        return _clean_interests(value)

    @field_validator("origin", "notes", "destination")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def date_span(self) -> "Preferences":
        if self.end_date < self.start_date:
            raise ValueError("End date must be on or after the start date")
        days = (self.end_date - self.start_date).days + 1
        if days > 14:
            raise ValueError("Trips are limited to 14 days in this version")
        return self

    @property
    def day_count(self) -> int:
        return (self.end_date - self.start_date).days + 1


class RecommendRequest(BaseModel):
    model_config = {"extra": "ignore"}

    destination: str = ""
    budget: float = Field(default=0, ge=0)
    currency: str = "USD"
    travelers: int = Field(default=1, ge=1, le=20)
    travel_style: TravelStyle = "solo"
    vibe: Vibe = "balanced"
    interests: list[str] = Field(default_factory=list)
    accommodation: Accommodation = "midrange"
    notes: str = ""

    @field_validator("interests", mode="before")
    @classmethod
    def interests_known(cls, value: object) -> list[str]:
        return _clean_interests(value)

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        code = (value or "USD").strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise ValueError("Currency must be a 3-letter code")
        return code


class Recommendation(BaseModel):
    destination: str
    reason: str
    match_score: float
    highlights: list[str]
    budget_fit: str


class Activity(BaseModel):
    model_config = {"extra": "ignore"}

    id: str | None = None
    sort_order: int = 0
    time_block: TimeBlock = "morning"
    start_time: str
    end_time: str
    title: str = Field(min_length=1, max_length=160)
    category: Category
    description: str = ""
    location: str = ""
    estimated_cost: float = Field(default=0, ge=0)
    notes: str = ""


class DayPlan(BaseModel):
    model_config = {"extra": "ignore"}

    id: str | None = None
    day_number: int = Field(ge=1)
    day_date: date
    title: str
    theme: str = ""
    summary: str = ""
    estimated_cost: float = 0
    activities: list[Activity]


class Invite(BaseModel):
    id: str | None = None
    email: str
    role: str = "editor"


class Plan(Preferences):
    id: str | None = None
    title: str = ""
    summary: str = ""
    estimated_cost: float = 0
    status: TripStatus = "saved"
    generation_source: str | None = None
    days: list[DayPlan] = Field(default_factory=list)
    invites: list[Invite] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TripSummary(BaseModel):
    id: str
    title: str
    destination: str
    start_date: date
    end_date: date
    budget: float
    currency: str
    travelers: int
    travel_style: str
    pace: str
    vibe: str
    status: str
    estimated_cost: float
    summary: str = ""
    updated_at: datetime | None = None


class Feedback(BaseModel):
    feedback: str = Field(default="", max_length=500)


class InviteRequest(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        email = value.strip().lower()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("Enter a valid email")
        return email


class StatusUpdate(BaseModel):
    status: TripStatus


class ActivityPatch(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    description: str | None = None
    location: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    estimated_cost: float | None = Field(default=None, ge=0)
    notes: str | None = None
    time_block: TimeBlock | None = None
    category: Category | None = None

    @model_validator(mode="after")
    def at_least_one(self) -> "ActivityPatch":
        if not self.model_fields_set:
            raise ValueError("Provide a field to update")
        if "title" in self.model_fields_set and not (self.title or "").strip():
            raise ValueError("Title is required")
        return self
