from typing import Literal, Optional
from pydantic import BaseModel, Field


class TripRequest(BaseModel):
    destination: str = Field(..., min_length=2, description="Target travel destination")
    start_date: str = Field(..., description="Trip start date (YYYY-MM-DD)")
    end_date: str = Field(..., description="Trip end date (YYYY-MM-DD)")
    budget: float = Field(..., gt=0, description="Total estimated budget")
    currency: str = Field(default="USD", description="Currency code (e.g., USD, EUR, INR)")
    interests: list[str] = Field(default_factory=list, description="List of traveler interests")
    travel_style: Literal["budget", "balanced", "luxury", "adventure", "relaxed", "romantic"] = Field(
        default="balanced", description="Preferred travel pacing and style"
    )
    group_size: int = Field(default=1, ge=1, le=50, description="Number of travelers")
    special_notes: Optional[str] = Field(default=None, description="Additional preferences or constraints")


class Activity(BaseModel):
    time: str = Field(..., description="Time slot, e.g. '09:00 AM'")
    title: str = Field(..., description="Name of the activity, restaurant, or hotel")
    category: Literal["attraction", "dining", "accommodation", "transportation"] = Field(
        ..., description="Activity category"
    )
    description: str = Field(..., description="Short description and why it fits the user")
    location: str = Field(..., description="Neighborhood or address")
    estimated_cost: float = Field(default=0.0, ge=0, description="Estimated cost in trip currency")
    duration: str = Field(default="1-2 hours", description="Estimated duration")


class DayPlan(BaseModel):
    day_number: int = Field(..., ge=1)
    date: str = Field(..., description="Date for this day (YYYY-MM-DD)")
    theme: str = Field(..., description="Short theme for the day")
    summary: str = Field(..., description="Brief overview of the day's flow and logistics")
    activities: list[Activity] = Field(default_factory=list)
    daily_estimated_cost: float = Field(default=0.0, ge=0)
    tips: Optional[str] = Field(default=None, description="Local transit or timing tip")


class ItineraryData(BaseModel):
    title: str
    destination: str
    duration_days: int
    total_estimated_cost: float
    currency: str = "USD"
    travel_style: str
    group_size: int
    overview: str
    packing_tips: list[str] = Field(default_factory=list)
    days: list[DayPlan] = Field(default_factory=list)


class RefineDayRequest(BaseModel):
    destination: str
    day_plan: DayPlan
    instruction: str = Field(..., min_length=3, description="How the user wants to modify this day")
    travel_style: str = "balanced"
    currency: str = "USD"
    group_size: int = 1


class SaveItineraryRequest(BaseModel):
    title: str
    destination: str
    start_date: str
    end_date: str
    budget: float
    travel_style: str
    group_size: int
    itinerary_data: ItineraryData
    user_id: Optional[str] = None
