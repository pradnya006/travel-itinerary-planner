"""Copy banks and price weights. Costs are planning weights; the optimizer scales them to the budget."""

import math

INTERESTS = (
    "food",
    "sightseeing",
    "adventure",
    "culture",
    "nature",
    "shopping",
    "nightlife",
    "art",
    "wellness",
)

VIBE_TONE = {
    "romantic": "intimate and unhurried",
    "adventure": "active and outdoors",
    "foodie": "led by meals",
    "culture": "curious and local",
    "luxury": "comfortable and polished",
    "budget": "careful with money",
    "scenic": "oriented around views",
    "balanced": "evenly paced",
}

STAY_NAME = {
    "budget": "a well-reviewed guesthouse",
    "midrange": "a comfortable boutique hotel",
    "premium": "a design hotel",
    "luxury": "a landmark hotel",
}

HOP_COPY = {
    "walk": "Walk between these stops, about 15–25 minutes.",
    "public": "Take local transit between these stops.",
    "rideshare": "A short rideshare. Request it as you leave the previous stop.",
    "rental": "Drive, park once, and walk the last few minutes.",
    "mixed": "Transit or a short ride, whichever is quicker.",
}

# category, title, area
IDEAS = {
    "food": [
        ("experience", "Market breakfast graze", "the market district"),
        ("experience", "A short tasting walk", "the food streets"),
        ("attraction", "Neighborhood bakery crawl", "a residential block"),
        ("experience", "Late picnic from a deli counter", "a park edge"),
    ],
    "sightseeing": [
        ("attraction", "Historic center walk", "the old town"),
        ("attraction", "Signature viewpoint", "the high ground"),
        ("attraction", "Waterfront hour", "the waterfront"),
        ("attraction", "Landmark with a timed entry", "the monument quarter"),
    ],
    "adventure": [
        ("experience", "Early outdoor session", "the trailhead"),
        ("experience", "Guided active hour outside the center", "the edge of town"),
        ("experience", "Hill or water route", "the scenic ridge"),
        ("experience", "Rental bikes for a single neighborhood", "the river path"),
    ],
    "culture": [
        ("attraction", "Museum when it opens", "the museum quarter"),
        ("attraction", "Heritage quarter walk", "the historic district"),
        ("experience", "Small local workshop or house visit", "a side street"),
        ("attraction", "A neighborhood the guidebooks skip", "a residential block"),
    ],
    "nature": [
        ("experience", "Garden or park morning", "the main garden"),
        ("experience", "Waterfront path", "the waterfront"),
        ("attraction", "A short nature escape", "the green edge"),
        ("experience", "Sunset lookout", "the high ground"),
    ],
    "shopping": [
        ("experience", "Independent makers' street", "the design streets"),
        ("attraction", "Covered market for objects, not just snacks", "the market district"),
        ("experience", "One well-edited concept shop", "a residential block"),
        ("experience", "Vintage or craft block", "the old town"),
    ],
    "nightlife": [
        ("experience", "Listening bar or live room", "the night street"),
        ("experience", "A neighborhood evening stroll", "the old town"),
        ("attraction", "Daytime music history stop", "the culture mile"),
        ("experience", "Late sweet stop", "the food streets"),
    ],
    "art": [
        ("attraction", "Contemporary gallery", "the gallery block"),
        ("experience", "Street-art walk", "the mural district"),
        ("attraction", "Design district hour", "the design streets"),
        ("experience", "A small studio visit", "a side street"),
    ],
    "wellness": [
        ("experience", "Slow wellness start", "the quiet quarter"),
        ("experience", "Bathhouse, spa hour, or quiet garden", "the spa street"),
        ("attraction", "Long shaded walk", "the main garden"),
        ("experience", "Tea or coffee with nowhere to be", "a residential block"),
    ],
}

DESTINATIONS = [
    {
        "destination": "Lisbon, Portugal",
        "tags": ["food", "sightseeing", "culture", "nightlife"],
        "vibes": ["foodie", "scenic", "budget", "balanced"],
        "budget_band": "low",
        "styles": ["solo", "couple", "group"],
        "highlights": ["Alfama", "miradouros", "tiled bakeries"],
        "reason": "Walkable hills, strong inexpensive food, and viewpoints that work on a short weekend.",
    },
    {
        "destination": "Kyoto, Japan",
        "tags": ["culture", "sightseeing", "food", "wellness"],
        "vibes": ["romantic", "scenic", "culture", "balanced"],
        "budget_band": "mid",
        "styles": ["couple", "solo", "family"],
        "highlights": ["temple hours", "kaiseki", "evening lanes"],
        "reason": "A city that rewards a slower pace, scenic walks, and meals planned in advance.",
    },
    {
        "destination": "Mexico City, Mexico",
        "tags": ["food", "culture", "art", "nightlife"],
        "vibes": ["foodie", "culture", "balanced"],
        "budget_band": "low",
        "styles": ["solo", "couple", "group"],
        "highlights": ["markets", "museums", "neighborhood dinners"],
        "reason": "Food and culture sit in the same neighborhoods, which keeps transit time down.",
    },
    {
        "destination": "Queenstown, New Zealand",
        "tags": ["adventure", "nature", "sightseeing"],
        "vibes": ["adventure", "scenic"],
        "budget_band": "high",
        "styles": ["couple", "group", "solo"],
        "highlights": ["lake trails", "day trips", "early starts"],
        "reason": "Built for active days, with the town compact enough to share one base.",
    },
    {
        "destination": "Paris, France",
        "tags": ["food", "art", "sightseeing", "shopping"],
        "vibes": ["romantic", "luxury", "culture", "foodie"],
        "budget_band": "high",
        "styles": ["couple", "solo", "family"],
        "highlights": ["long dinners", "galleries", "river walks"],
        "reason": "Fits a premium, scenic couple trip when the days stay in one or two arrondissements.",
    },
    {
        "destination": "Ubud, Bali",
        "tags": ["wellness", "nature", "culture", "food"],
        "vibes": ["relaxed", "scenic", "wellness", "romantic"],
        "budget_band": "mid",
        "styles": ["couple", "solo"],
        "highlights": ["rice-field walks", "slow mornings", "courtyard stays"],
        "reason": "A relaxed scenic base with wellness and culture close enough to skip a packed schedule.",
    },
    {
        "destination": "Reykjavik, Iceland",
        "tags": ["adventure", "nature", "sightseeing"],
        "vibes": ["adventure", "scenic"],
        "budget_band": "high",
        "styles": ["couple", "group", "solo"],
        "highlights": ["daylight drives", "pools", "coastal stops"],
        "reason": "Nature is the itinerary. The town is the evening base, not the whole day.",
    },
    {
        "destination": "New Orleans, USA",
        "tags": ["food", "nightlife", "culture", "music"],
        "vibes": ["foodie", "culture", "balanced"],
        "budget_band": "mid",
        "styles": ["group", "couple", "solo"],
        "highlights": ["neighborhood plates", "music", "walkable grids"],
        "reason": "Meals and music are the plan, and the core is small enough for a group to share.",
    },
    {
        "destination": "Marrakech, Morocco",
        "tags": ["culture", "shopping", "food", "sightseeing"],
        "vibes": ["culture", "scenic", "adventure"],
        "budget_band": "low",
        "styles": ["couple", "group", "solo"],
        "highlights": ["medina walks", "riads", "courtyard dinners"],
        "reason": "Culture, food, and wandering sit inside one walkable medina.",
    },
    {
        "destination": "Barcelona, Spain",
        "tags": ["food", "sightseeing", "culture", "nightlife", "adventure"],
        "vibes": ["balanced", "foodie", "scenic", "budget"],
        "budget_band": "mid",
        "styles": ["group", "couple", "solo"],
        "highlights": ["neighborhood feasts", "sea path", "Gothic Quarter"],
        "reason": "A practical group city: shared interests, a clear budget range, and short hops.",
    },
    {
        "destination": "Banff, Canada",
        "tags": ["adventure", "nature", "sightseeing"],
        "vibes": ["adventure", "scenic"],
        "budget_band": "high",
        "styles": ["group", "couple", "family"],
        "highlights": ["lakes", "short hikes", "one scenic base"],
        "reason": "Adventure and scenery with a single base so a group is not changing hotels daily.",
    },
    {
        "destination": "Rome, Italy",
        "tags": ["culture", "food", "sightseeing", "art"],
        "vibes": ["romantic", "culture", "foodie", "balanced"],
        "budget_band": "mid",
        "styles": ["couple", "family", "solo", "group"],
        "highlights": ["quarters not checklists", "long lunches", "evening piazzas"],
        "reason": "Neighborhood-by-neighborhood days beat a greatest-hits rush, especially for food and culture.",
    },
    {
        "destination": "Jaipur, India",
        "tags": ["culture", "food", "shopping", "sightseeing"],
        "vibes": ["culture", "scenic", "budget", "balanced"],
        "budget_band": "low",
        "styles": ["family", "group", "couple", "solo"],
        "highlights": ["old city", "courtyard meals", "textile bazaars"],
        "reason": "Palaces, food, and markets cluster in the old city, which keeps a multi-day plan coherent.",
    },
]


def rooms_for(travelers: int) -> int:
    return max(1, math.ceil(travelers / 2))


def nightly_cost(accommodation: str, travelers: int) -> float:
    base = {"budget": 85, "midrange": 160, "premium": 290, "luxury": 540}[accommodation]
    return float(base * rooms_for(travelers))


def meal_cost(accommodation: str, travelers: int) -> float:
    base = {"budget": 22, "midrange": 42, "premium": 78, "luxury": 130}[accommodation]
    return float(base * travelers)


def activity_cost(accommodation: str, travelers: int) -> float:
    base = {"budget": 18, "midrange": 32, "premium": 50, "luxury": 80}[accommodation]
    return float(base * max(1, travelers))


def hop_cost(transport: str, travelers: int) -> float:
    if transport == "walk":
        return 0.0
    if transport == "public":
        return float(6 * travelers)
    if transport == "rideshare":
        return 18.0
    if transport == "rental":
        return 8.0
    return 10.0


def arrival_cost(transport: str, travelers: int) -> float:
    extra = 25.0 if transport == "rental" else 0.0
    return hop_cost(transport, travelers) * 2 + extra
