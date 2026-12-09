# Evently AI — An AI-Powered Event Planning Assistant

Evently AI is a competition-ready prototype that helps people turn event requirements into a structured plan. Users select an event category, enter their date, location, guest count, budget and preferences, then receive planning guidance for venues, budget allocation, schedule, themes, catering, activities and checklists.

The project uses **FastAPI** for the backend, an optional **Gemini** integration for AI-generated planning, and an optional **Google Places API** integration for real place listings. It includes a transparent fallback mode so the application remains demonstrable without API credentials.

> **Important:** Evently AI does not book venues. Google Places listings do not confirm event capacity, event-date availability, booking status or event-specific pricing. Users must verify these details directly with each venue.

## Problem statement

Planning an event often requires coordinating multiple decisions at once: selecting a suitable venue, managing a fixed budget, estimating guest needs, arranging catering and activities, and keeping the schedule on track. These decisions are spread across multiple sources and can be difficult for first-time organisers.

## Proposed solution

Evently AI collects the event requirements in one place and turns them into an organised planning workspace. Its three-agent design separates strategy, detailed execution planning and critical review. The optional chat assistant uses the submitted event context so users do not need to repeat their details in every message.

## Main features

- Four event categories: Family & Personal, College & Youth, Business & Corporate, and Custom Event.
- Category-aware communication tone.
- Validated event details, including date, location, guests, budget and preferences.
- AI-assisted planning through the official `google-genai` SDK.
- Optional Google Places Text Search for real local place listings.
- Backend-calculated budget allocation that sums to the submitted budget.
- Schedule, decoration, catering, activity and checklist suggestions.
- Contextual `/api/chat` endpoint.
- Rule-based demo mode when API keys are absent or an AI call fails.
- Docker-compatible deployment.
- API documentation through Swagger UI at `/docs`.

## User journey

1. **Homepage:** Select a category that matches the event.
2. **Event details:** Enter the event name/type, date, city/area, guest count, budget, venue preference, duration, planning style and special requirements.
3. **AI planning:** Evently generates a strategy, budget allocation, schedule, theme ideas, catering suggestions, activities and checklist.
4. **Three-agent review:** Mastermind establishes the strategy, Workhorse drafts the operational plan, and Devil's Advocate checks risks and constraints.
5. **Dashboard:** Review the event overview, venue listings, budget and planning tasks.
6. **Ask Evently:** Ask contextual questions or request proposed changes using the existing event details.

## Three-agent architecture

The agents are separate responsibilities, not three independent autonomous services.

| Agent | Responsibility | Current implementation |
|---|---|---|
| **Mastermind** | Understand the event and define its overall strategy and priorities. | Implemented as a distinct Gemini call when configured; otherwise a rule-based fallback. |
| **Workhorse** | Draft the detailed schedule, theme, food, activities and checklist. | Implemented as a distinct Gemini call; budget arithmetic is calculated by backend code. |
| **Devil's Advocate** | Review risks, constraints and possible improvements. | Implemented as a distinct Gemini call; backend also independently enforces budget totals and verification warnings. |

When Gemini is not configured, all three roles run in a clearly labelled rule-based fallback mode. The project does **not** claim that placeholder agents are autonomous agents or that they perform real-world bookings.

## Technology stack

- Python 3.12
- FastAPI
- Pydantic v2
- Uvicorn
- `google-genai` (optional Gemini integration)
- Google Places API (New) via HTTPX (optional venue discovery)
- python-dotenv
- HTML, CSS and vanilla JavaScript frontend

## Project structure

```text
evently-ai/
├── app.py
├── index.html
├── requirements.txt
├── Dockerfile
├── README.md
├── .env.example
└── .gitignore
```

`index.html` is the integrated browser interface. `app.py` serves it at `/` when the file is present and exposes the API routes.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/evently-ai.git
cd evently-ai
```

### 2. Create and activate a virtual environment

**Windows PowerShell:**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env`:

**Windows PowerShell:**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Edit `.env` and add your own credentials if you want live integrations. The application works without them in demo mode.

## Environment variables

| Variable | Required? | Description |
|---|---:|---|
| `GEMINI_API_KEY` | No | Gemini API key used only by the backend. |
| `GEMINI_MODEL` | No | Model name; defaults to `gemini-2.5-flash`. |
| `GOOGLE_MAPS_API_KEY` | No | Google Places API key used for place discovery. |
| `FRONTEND_ORIGINS` | No | Comma-separated allowed browser origins for CORS. |

Never commit `.env` or paste API keys into `index.html`, JavaScript, screenshots or public issues. Keep `.env.example` as placeholders only.

## Run locally

```bash
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Open:

- Application: <http://127.0.0.1:8000>
- Interactive API docs: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/health>

## Docker

Build the image:

```bash
docker build -t evently-ai .
```

Run in demo mode:

```bash
docker run --rm -p 8000:8000 evently-ai
```

Run with a local environment file:

```bash
docker run --rm -p 8000:8000 --env-file .env -e PORT=8000 evently-ai
```

Then open <http://localhost:8000>. The container listens on the configurable `PORT` value (default `8000`).

## API documentation

All request bodies are JSON. Dates use ISO format: `YYYY-MM-DD`. Currency is currently INR.

### `GET /`

Serves the integrated frontend when `index.html` is present. If the file is absent, returns API information.

### `GET /health`

Example response:

```json
{
  "status": "ok",
  "gemini_configured": false,
  "places_configured": false,
  "model": "gemini-2.5-flash"
}
```

### `POST /api/plan`

Creates an event plan.

Example request:

```json
{
  "category": "College & Youth",
  "event_name": "Campus Innovation Fest",
  "event_type": "College fest",
  "event_date": "2027-02-20",
  "city": "Pune",
  "preferred_area": "Shivajinagar",
  "guests": 300,
  "budget": 250000,
  "currency": "INR",
  "venue_type": "College / campus",
  "duration": "Full day",
  "planning_preferences": "Budget-friendly",
  "special_requirements": "Projector, stage, vegetarian food and accessible entry"
}
```

Example response shape:

```json
{
  "success": true,
  "event": {
    "category": "College & Youth",
    "event_name": "Campus Innovation Fest",
    "event_type": "College fest",
    "event_date": "2027-02-20",
    "city": "Pune",
    "preferred_area": "Shivajinagar",
    "guests": 300,
    "budget": 250000,
    "currency": "INR",
    "venue_type": "College / campus",
    "duration": "Full day",
    "planning_preferences": "Budget-friendly",
    "special_requirements": "Projector, stage, vegetarian food and accessible entry"
  },
  "plan": {
    "mode": "demo_fallback",
    "event_overview": "A college fest...",
    "budget_breakdown": [],
    "schedule": [],
    "venues": [],
    "agents": []
  }
}
```

The actual response includes populated planning arrays. In demo mode, `venues` is empty unless Places is configured. It never inserts fabricated real-world venue names.

### `POST /api/chat`

Sends a question with the event and optional current plan. The event context is required in this API version; the frontend retains it and sends it automatically.

Example request:

```json
{
  "event": {
    "category": "College & Youth",
    "event_name": "Campus Innovation Fest",
    "event_type": "College fest",
    "event_date": "2027-02-20",
    "city": "Pune",
    "preferred_area": "Shivajinagar",
    "guests": 300,
    "budget": 250000,
    "currency": "INR",
    "venue_type": "College / campus",
    "duration": "Full day",
    "planning_preferences": "Budget-friendly",
    "special_requirements": "Projector and vegetarian food"
  },
  "plan": {},
  "message": "How can I reduce the decoration budget?",
  "conversation_history": []
}
```

Example response:

```json
{
  "success": true,
  "mode": "demo_fallback",
  "reply": "I have your event details..."
}
```

### Validation and errors

Pydantic validates required fields, text lengths, guest count, positive budget and event date. Invalid requests return FastAPI's standard `422` validation response. Unexpected planning errors return a clear `500` response; provider failures are logged and fall back where possible.

## Enable Gemini

1. Create a project in Google AI Studio / Google Cloud as required by the Gemini API.
2. Create an API key for the Gemini API.
3. Put the key in `.env` as `GEMINI_API_KEY=...`.
4. Optionally set `GEMINI_MODEL=gemini-2.5-flash`.
5. Restart the server.

The backend uses the official `google-genai` Python SDK. It makes separate model calls for Mastermind, Workhorse and Devil's Advocate. If the key is absent or an AI call fails, the response clearly indicates fallback mode.

## Enable Google Places

1. Open Google Cloud Console and select your project.
2. Enable **Places API (New)** and configure billing as required by Google.
3. Create an API key and restrict it to the APIs and server environment you use.
4. Add it to `.env` as `GOOGLE_MAPS_API_KEY=...`.
5. Restart the backend.

The app uses Places Text Search to retrieve a small set of listings based on the preferred venue type and area. Returned listings can include name, address, map URL and public rating fields when provided by Google.

**What this integration does not establish:** event capacity, availability on the user's date, event-specific package prices, booking status, suitability for a particular guest count, or permission to hold the event. Contact the venue to verify these details. Google Places usage may incur charges and is subject to Google's terms and quotas.

## Demo mode

The application remains usable when no API keys are configured:

- `/health` reports which integrations are configured.
- `/api/plan` returns deterministic rule-based planning guidance and an explicitly labelled `demo_fallback` mode.
- No real venue names or prices are fabricated.
- `/api/chat` returns a context-aware demo response and explains that live Gemini responses are unavailable.
- If Gemini fails after configuration, the planning endpoint falls back and logs the provider error.

The fallback budget is an illustrative allocation of the user's total budget, not a quote or market-price estimate.

## Current limitations

- No user accounts, authentication or database persistence.
- Event plans and chat context are held by the browser during the session; the API is stateless.
- No venue booking, payments, vendor messaging or calendar integration.
- Places results are not event-venue verification and do not confirm capacity, date availability or pricing.
- Budget percentages are planning placeholders and need user/vendor confirmation.
- AI responses may be inaccurate; organisers should review all recommendations.
- Currency is currently limited to INR.
- The included frontend is a prototype and should receive accessibility, security and usability testing before production deployment.

## Future scope

- Secure user accounts and saved event workspaces.
- Persistent plans and conversation history using PostgreSQL.
- Verified venue capacity and date availability through authorised venue partners.
- Vendor quote collection and side-by-side quote comparison.
- Calendar, email and messaging integrations.
- Collaborative planning with roles and task assignments.
- Multilingual interface and regional event templates.
- More granular budget controls, tax handling and vendor payment milestones.
- Automated tests, CI/CD, monitoring, rate limiting and production security hardening.

## Contest presentation notes

Suggested live demo:

1. Introduce the problem: event details and decisions are scattered.
2. Select one of the four categories and fill in a realistic event brief.
3. Generate a plan and explain the budget allocation.
4. Walk through the three-agent architecture, showing which calls are genuinely implemented and how fallback mode works.
5. Show venue discovery only if Places is configured; clearly state that listings are not confirmed bookings or capacity checks.
6. Ask Evently a contextual follow-up question.
7. Finish with limitations and a realistic roadmap.

For an honest competition demonstration, show `/health` before presenting AI or Places functionality. Do not describe demo fallback content as live AI output, or describe a Places result as a confirmed venue recommendation.

## License

Choose a license before publishing the repository (for example, MIT if you want to permit broad reuse). Do not claim a license until the corresponding `LICENSE` file is added.
