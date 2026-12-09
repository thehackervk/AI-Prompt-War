"""
Evently AI - FastAPI backend
A beginner-friendly event planning API with optional Gemini and Google Places integrations.

Important:
- Google Places results are real listings, but Places does not verify event capacity,
  event-date availability, booking status, or negotiated event pricing.
- Gemini output is advisory. The backend validates and recalculates the budget.
- Without API keys, the API uses clearly labelled demo output and does not invent venues.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from datetime import date
from pathlib import Path
from typing import Any, Literal, Optional

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

load_dotenv()
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("evently")

APP_DIR = Path(__file__).resolve().parent
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
FRONTEND_ORIGINS = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",")
    if origin.strip()
]

app = FastAPI(
    title="Evently AI API",
    description="AI-assisted event planning with transparent demo and live-data modes.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

Category = Literal[
    "Family & Personal",
    "College & Youth",
    "Business & Corporate",
    "Custom Event",
]


class EventDetails(BaseModel):
    category: Category
    event_name: str = Field(min_length=2, max_length=120)
    event_type: str = Field(min_length=2, max_length=100)
    event_date: date
    city: str = Field(min_length=2, max_length=100)
    preferred_area: Optional[str] = Field(default=None, max_length=100)
    guests: int = Field(ge=1, le=100000)
    budget: float = Field(gt=0, le=1_000_000_000)
    currency: Literal["INR"] = "INR"
    venue_type: str = Field(default="No preference", max_length=100)
    duration: str = Field(default="Half day", max_length=50)
    planning_preferences: str = Field(default="Balanced quality and budget", max_length=500)
    special_requirements: str = Field(default="", max_length=2000)

    @field_validator("event_date")
    @classmethod
    def date_not_in_past(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("Event date cannot be in the past.")
        return value

    @field_validator("city", "event_name", "event_type")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank.")
        return cleaned


class ChatRequest(BaseModel):
    event: EventDetails
    plan: Optional[dict[str, Any]] = None
    message: str = Field(min_length=1, max_length=2000)
    conversation_history: list[dict[str, str]] = Field(default_factory=list, max_length=20)

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be blank.")
        return cleaned


class BudgetItem(BaseModel):
    category: str
    percentage: float
    amount: float
    note: str


class AgentStatus(BaseModel):
    name: str
    status: Literal["implemented", "fallback", "placeholder"]
    summary: str


class VenueRecommendation(BaseModel):
    name: str
    address: Optional[str] = None
    maps_url: Optional[str] = None
    rating: Optional[float] = None
    user_ratings_total: Optional[int] = None
    source: str
    verification_note: str


def category_tone(category: str) -> str:
    return {
        "Family & Personal": "warm, friendly and welcoming",
        "College & Youth": "creative, energetic and student-friendly",
        "Business & Corporate": "professional and concise",
        "Custom Event": "adaptable to the event's audience and purpose",
    }.get(category, "clear and helpful")


def money(value: float) -> int:
    """Round to whole INR for a clean budget display."""
    return int(round(value))


def make_budget(budget: float) -> list[dict[str, Any]]:
    """Create a deterministic budget allocation that always totals the input budget."""
    categories = [
        ("Venue", 0.25, "Space rental estimate; confirm directly with the venue."),
        ("Food & catering", 0.30, "Menu and per-person pricing require vendor quotes."),
        ("Decor & theme", 0.12, "Decor scope depends on the selected theme."),
        ("Audio, visual & equipment", 0.08, "Stage, sound, lighting or projection as required."),
        ("Activities & entertainment", 0.08, "Adapt to event type and audience."),
        ("Staff & logistics", 0.07, "Coordination, transport and operational needs."),
        ("Contingency", 0.10, "Reserve for unexpected costs."),
    ]
    result = []
    allocated = 0
    for index, (name, percentage, note) in enumerate(categories):
        amount = money(budget * percentage)
        if index == len(categories) - 1:
            amount = money(budget) - allocated
        allocated += amount
        result.append({
            "category": name,
            "percentage": round(percentage * 100, 1),
            "amount": amount,
            "note": note,
        })
    return result


def fallback_plan(event: EventDetails, reason: str) -> dict[str, Any]:
    tone = category_tone(event.category)
    venue_area = f"{event.preferred_area}, {event.city}" if event.preferred_area else event.city
    return {
        "mode": "demo_fallback",
        "notice": reason,
        "event_overview": (
            f"A {event.event_type.lower()} for approximately {event.guests:,} guests "
            f"in {venue_area} on {event.event_date.isoformat()}. "
            f"The planning tone is {tone}."
        ),
        "strategy": [
            f"Prioritise a {event.venue_type.lower()} that can comfortably support the event format.",
            "Request written quotations that include taxes, service charges and inclusions.",
            "Keep the contingency allocation untouched until essential costs are confirmed.",
        ],
        "budget_breakdown": make_budget(event.budget),
        "schedule": [
            {"time": "Before event", "activity": "Vendor confirmation, guest communication and final checks."},
            {"time": "Opening", "activity": "Guest arrival, registration or welcome."},
            {"time": "Main session", "activity": "Core celebration, programme or event sessions."},
            {"time": "Break", "activity": "Food service and networking or informal activities."},
            {"time": "Closing", "activity": "Final announcements, thank-you and departure."},
        ],
        "theme_and_decor": [
            "Choose one clear visual theme and repeat its colours across the entrance, stage and tables.",
            "Use reusable signage and simple focal-point decoration to control costs.",
        ],
        "food_and_catering": [
            "Estimate food quantities from confirmed attendance, not the maximum invite list.",
            "Collect dietary requirements and request per-person quotes from at least two caterers.",
        ],
        "activities": [
            "Include one event-specific main activity and one low-cost audience participation option.",
            "Keep a backup activity ready in case the schedule changes.",
        ],
        "checklist": [
            {"task": "Confirm venue layout, accessibility and written capacity with the venue.", "done": False},
            {"task": "Collect comparable catering and vendor quotations.", "done": False},
            {"task": "Confirm suppliers, inclusions, taxes and cancellation terms.", "done": False},
            {"task": "Prepare guest list, invitations and RSVP tracking.", "done": False},
            {"task": "Assign event-day responsibilities and an emergency contact.", "done": False},
            {"task": "Reconcile final quotes against the budget before paying deposits.", "done": False},
        ],
        "planning_notes": [
            "This is a planning estimate, not a vendor quotation.",
            "No venue capacity, date availability, booking status or event price has been verified.",
        ],
        "agents": [
            {"name": "Mastermind", "status": "fallback", "summary": "Created a rule-based event brief and planning priorities."},
            {"name": "Workhorse", "status": "fallback", "summary": "Generated the schedule, checklist and deterministic budget allocation."},
            {"name": "Devil's Advocate", "status": "fallback", "summary": "Applied basic budget and verification checks; no external quotes were available."},
        ],
    }


def extract_json(text: str) -> dict[str, Any]:
    """Parse JSON returned by Gemini, including responses wrapped in code fences."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("The AI response did not contain a JSON object.")
    return json.loads(cleaned[start:end + 1])


async def gemini_json(prompt: str) -> dict[str, Any]:
    """Call the official google-genai SDK without blocking FastAPI's event loop."""
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured.")
    try:
        from google import genai
    except ImportError as exc:
        raise RuntimeError("google-genai is not installed.") from exc

    def _call() -> str:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "temperature": 0.4,
            },
        )
        return response.text or ""

    raw = await asyncio.to_thread(_call)
    return extract_json(raw)


async def find_places(event: EventDetails) -> tuple[list[dict[str, Any]], str]:
    """Search Google Places Text Search (New); does not verify event suitability."""
    if not GOOGLE_MAPS_API_KEY:
        return [], "Google Places is not configured; no live venue listings were retrieved."

    area = f"{event.preferred_area}, {event.city}" if event.preferred_area else event.city
    query = f"{event.venue_type} event venue in {area}" if event.venue_type != "No preference" else f"event venues in {area}"
    url = "https://places.googleapis.com/v1/places:searchText"
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": GOOGLE_MAPS_API_KEY,
        "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.rating,places.userRatingCount,places.googleMapsUri",
    }
    payload = {"textQuery": query, "maxResultCount": 5}
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        venues = []
        for place in data.get("places", []):
            venues.append({
                "name": (place.get("displayName") or {}).get("text", "Unnamed place"),
                "address": place.get("formattedAddress"),
                "maps_url": place.get("googleMapsUri"),
                "rating": place.get("rating"),
                "user_ratings_total": place.get("userRatingCount"),
                "source": "Google Places API",
                "verification_note": (
                    "Live place listing only. Event capacity, event-date availability, "
                    "booking status and event pricing are not verified."
                ),
            })
        return venues, "Venue listings were retrieved from Google Places. Confirm suitability directly."
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Google Places request failed: %s", exc)
        return [], "Google Places could not be reached; no live venue listings are shown."


def validate_and_merge_plan(ai_data: dict[str, Any], event: EventDetails, venues: list[dict[str, Any]]) -> dict[str, Any]:
    """Keep model-generated ideas, but use backend-calculated budget and trusted venue results."""
    fallback = fallback_plan(event, "Gemini returned an incomplete plan; safe planning defaults were used.")
    allowed_list_fields = [
        "strategy", "schedule", "theme_and_decor", "food_and_catering",
        "activities", "checklist", "planning_notes",
    ]
    merged = dict(fallback)
    for field in allowed_list_fields:
        value = ai_data.get(field)
        if isinstance(value, list) and value:
            merged[field] = value
    overview = ai_data.get("event_overview")
    if isinstance(overview, str) and overview.strip():
        merged["event_overview"] = overview.strip()[:1200]

    # Always calculate the budget server-side, rather than trusting model arithmetic.
    merged["budget_breakdown"] = make_budget(event.budget)
    merged["venues"] = venues
    merged["mode"] = "live_ai" if GEMINI_API_KEY else "demo_fallback"
    merged["notice"] = (
        "AI-assisted planning suggestions. Budget allocation is calculated by the backend. "
        "Venue details, availability, capacity and prices require direct confirmation."
    )
    merged["agents"] = [
        {"name": "Mastermind", "status": "implemented", "summary": "Gemini generated the event strategy and audience-specific planning brief."},
        {"name": "Workhorse", "status": "implemented", "summary": "Gemini drafted detailed schedule, themes, food ideas, activities and checklist; budget was calculated by the backend."},
        {"name": "Devil's Advocate", "status": "implemented", "summary": "Gemini reviewed risks and constraints; the backend independently enforces the budget total and venue-verification notice."},
    ]
    return merged


async def create_ai_plan(event: EventDetails) -> dict[str, Any]:
    venues, places_notice = await find_places(event)
    if not GEMINI_API_KEY:
        plan = fallback_plan(event, "Gemini API key is missing. This is transparent demo output, not a live AI-generated plan.")
        plan["venues"] = venues
        plan["notice"] += " " + places_notice
        plan["places_mode"] = "live" if venues else "demo_unavailable"
        return plan

    event_json = event.model_dump(mode="json")
    try:
        # Three distinct agent roles are executed as separate model calls.
        mastermind = await gemini_json(
            "You are Evently's Mastermind agent. Create an event strategy and concise event overview. "
            "Return JSON with keys event_overview (string), strategy (array of strings). "
            f"Use this event data: {json.dumps(event_json, ensure_ascii=False)}. "
            f"Use a {category_tone(event.category)} communication style. Do not invent venues, prices or availability."
        )
        workhorse = await gemini_json(
            "You are Evently's Workhorse agent. Produce practical planning details. "
            "Return JSON keys schedule (array of objects with time and activity), theme_and_decor (array), "
            "food_and_catering (array), activities (array), checklist (array of objects with task and done=false), "
            "planning_notes (array). Be realistic for the supplied budget and guest count. "
            "Do not name specific vendors or venues or invent quotes. "
            f"Event: {json.dumps(event_json, ensure_ascii=False)}"
        )
        advocate = await gemini_json(
            "You are Evently's Devil's Advocate agent. Review the event constraints and identify risks. "
            "Return JSON with keys risks (array of strings), improvements (array of strings), "
            "budget_warning (string). Do not invent market prices or venue facts. "
            f"Event: {json.dumps(event_json, ensure_ascii=False)}"
        )
        combined = {**mastermind, **workhorse}
        risks = advocate.get("risks", [])
        improvements = advocate.get("improvements", [])
        if isinstance(risks, list):
            combined["planning_notes"] = list(combined.get("planning_notes", [])) + [f"Risk review: {item}" for item in risks[:5]]
        if isinstance(improvements, list):
            combined["planning_notes"] = list(combined.get("planning_notes", [])) + [f"Suggested improvement: {item}" for item in improvements[:5]]
        if advocate.get("budget_warning"):
            combined["planning_notes"] = list(combined.get("planning_notes", [])) + [str(advocate["budget_warning"])[:400]]
        result = validate_and_merge_plan(combined, event, venues)
        result["places_mode"] = "live" if venues else "demo_unavailable"
        result["notice"] += " " + places_notice
        return result
    except Exception as exc:
        logger.exception("Gemini planning failed")
        plan = fallback_plan(
            event,
            "Gemini was configured but the request failed. Rule-based demo output is shown instead. "
            "Check server logs and API configuration.",
        )
        plan["venues"] = venues
        plan["places_mode"] = "live" if venues else "demo_unavailable"
        plan["error_detail"] = str(exc)[:300]
        return plan


@app.get("/", tags=["General"])
async def homepage():
    """Serve the supplied frontend when present; otherwise show API information."""
    frontend = APP_DIR / "index.html"
    if frontend.exists():
        return FileResponse(frontend)
    return {
        "name": "Evently AI",
        "message": "AI-powered event planning assistant API",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["General"])
async def health():
    return {
        "status": "ok",
        "gemini_configured": bool(GEMINI_API_KEY),
        "places_configured": bool(GOOGLE_MAPS_API_KEY),
        "model": GEMINI_MODEL,
    }


@app.post("/api/plan", tags=["Planning"])
async def plan_event(event: EventDetails):
    try:
        plan = await create_ai_plan(event)
        return {
            "success": True,
            "event": event.model_dump(mode="json"),
            "plan": plan,
        }
    except Exception as exc:
        logger.exception("Unexpected planning error")
        raise HTTPException(status_code=500, detail="Unable to create the event plan. Please try again.") from exc


@app.post("/api/chat", tags=["Assistant"])
async def chat(request: ChatRequest):
    """Answer using the supplied event and plan context; callers need not repeat event details."""
    tone = category_tone(request.event.category)
    if not GEMINI_API_KEY:
        return {
            "success": True,
            "mode": "demo_fallback",
            "reply": (
                f"I have your {request.event.event_name} details: {request.event.guests:,} guests, "
                f"{request.event.city}, and a budget of ₹{money(request.event.budget):,}. "
                f"You asked: “{request.message}”. The demo assistant can provide general guidance, "
                "but live AI responses require GEMINI_API_KEY. For venue changes, compare verified "
                "Google Places listings and confirm capacity, date availability and pricing directly."
            ),
        }

    context = {
        "event": request.event.model_dump(mode="json"),
        "current_plan": request.plan or {},
        "recent_conversation": request.conversation_history[-10:],
        "user_message": request.message,
    }
    prompt = (
        "You are Ask Evently, a helpful event-planning assistant. Use the supplied event details and "
        f"current plan as context. Communicate in a {tone} style. Do not ask the user to repeat known details. "
        "Do not invent venues, prices, booking availability, venue capacity, ratings or verified facts. "
        "If the user requests cheaper options or venue comparisons, explain what can be compared from "
        "provided listings and what must be confirmed directly. If asked to change a plan, provide a clear "
        "proposed change in the reply; do not claim persistent storage or bookings. "
        f"Context: {json.dumps(context, ensure_ascii=False, default=str)}"
    )
    try:
        if not GEMINI_API_KEY:
            raise RuntimeError("Gemini unavailable")
        from google import genai

        def _call_chat() -> str:
            client = genai.Client(api_key=GEMINI_API_KEY)
            response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
            return response.text or "I could not generate a response just now."

        reply = await asyncio.to_thread(_call_chat)
        return {"success": True, "mode": "live_ai", "reply": reply}
    except Exception:
        logger.exception("Gemini chat failed")
        return {
            "success": True,
            "mode": "demo_fallback",
            "reply": (
                f"I can see the context for {request.event.event_name}. The live assistant is temporarily "
                "unavailable, so I can't safely make that change automatically. Please try again later. "
                "For now, I recommend checking the budget and confirming all vendor details directly."
            ),
        }
