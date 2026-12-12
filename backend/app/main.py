from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers.itineraries import router as itineraries_router

app = FastAPI(
    title="Personalized Travel Itinerary Planner API",
    description="AI-powered travel itinerary generation and management backend.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(itineraries_router)


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "gemini_configured": bool(
            settings.gemini_api_key and settings.gemini_api_key != "your_gemini_api_key_here"
        ),
        "supabase_configured": bool(
            settings.supabase_url and "your-project-id" not in settings.supabase_url
        ),
    }
