# ResolveAI Support Platform

[Open the live demo](https://resolveai.amarasfaw.com/)

![ResolveAI dashboard](screenshots/overview.jpg)

ResolveAI turns a customer issue into a ticket that a support operator can review. It detects urgency, retrieves a matching policy, drafts a reply, and recommends whether to resolve or escalate the ticket. The public demo uses fictional data and runs without an account or API key.

## Try the public demo

1. Open the [live demo](https://resolveai.amarasfaw.com/) and choose **New Ticket**.
2. Use a **Quick fill** example or enter a fictional issue. Select **Create & Analyze Ticket**.
3. In the ticket detail, inspect the **Triage summary**, **Policy citation** when present, and **Customer reply & quality gate**. Review or edit the draft before choosing **Approve & Resolve**.
4. Return to **Inbox** to see the result. Use **Needs Review**, **Escalated**, or **Resolved** to filter the queue.

| Inbox | Ticket review |
| --- | --- |
| ![ResolveAI inbox with review and escalation filters](screenshots/inbox.jpg) | ![ResolveAI ticket detail with draft and policy citation](screenshots/ticket-review.jpg) |

All ticket updates in this walkthrough are part of the browser demo. Approving a reply updates the sample ticket. It does not send a real email.

## From CLI script to platform prototype

The original repository was a four-agent command-line workflow. It read five CSV tickets, searched one local Markdown policy file, drafted replies through Gemini, printed results, and saved them to `output/results.md`.

This version keeps that learning project intact while adding:

- `backend/` — a FastAPI service, data models, deterministic demo workflow, optional five-agent CrewAI adapter, analytics, CORS, error handling, and tests
- `frontend/` — a React + TypeScript + Vite operations dashboard with five product views and API fallback behavior
- `screenshots/` — four browser-captured demo images
- `render.yaml` and `frontend/vercel.json` — deployment configuration for Render and Vercel
- `.github/workflows/ci.yml` — automated API tests and a frontend production build

## How the demo processes a ticket

The deterministic pipeline classifies the issue, retrieves policy evidence, drafts and checks a response, then recommends a next action. The operator reviews the evidence and draft before resolving or escalating the ticket.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Runtime and demo/AI mode status |
| `GET` | `/tickets` | List tickets; filter by status, priority, or category |
| `POST` | `/tickets` | Create a new ticket and run the complete analysis workflow |
| `GET` | `/tickets/{id}` | Retrieve one ticket and its workflow evidence |
| `POST` | `/tickets/{id}/analyze` | Run triage, retrieval, drafting, review, and routing |
| `POST` | `/tickets/{id}/generate-response` | Generate or return the reviewed response |
| `GET` | `/knowledge-base` | List fictional demo articles |
| `GET` | `/analytics` | Return aggregate demonstration metrics |

Interactive API documentation is available at `/docs` while the backend is running.

## Tech stack

- **AI orchestration:** CrewAI with an optional Gemini LLM adapter
- **Backend:** Python 3.11, FastAPI, Pydantic, Uvicorn
- **Frontend:** React 18, TypeScript, Vite 6, Recharts, Lucide icons, custom responsive CSS
- **Testing:** Pytest, FastAPI TestClient, TypeScript compiler, Vite production build, browser QA
- **Deployment targets:** Vercel for the frontend and Render for the Python API

## Run locally

### 1. Backend

From the repository root:

```bash
python -m venv .venv
```

Activate the environment:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate
```

Install the lightweight demo API and start it:

```bash
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --port 8000
```

The API is available at `http://localhost:8000`; demo mode is on by default.

### 2. Frontend

In a second terminal:

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

On Windows PowerShell, replace the copy command with:

```powershell
Copy-Item .env.example .env.local
```

Open `http://localhost:5173`.

### 3. Tests and production build

```bash
# Backend, from backend/
python -m pytest -q

# Frontend, from frontend/
npm run build
```

## Environment variables

### Backend

Copy `backend/.env.example` to `backend/.env`.

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `DEMO_MODE` | No | `true` | Uses the deterministic no-key workflow |
| `FALLBACK_ON_AI_ERROR` | No | `true` | Falls back to demo analysis if the external AI workflow fails |
| `GEMINI_API_KEY` | AI mode only | empty | Gemini credential; never expose it in the frontend |
| `GEMINI_MODEL` | AI mode only | `gemini/gemini-2.0-flash` | CrewAI model identifier |
| `CORS_ORIGINS` | Production | localhost | Comma-separated frontend origins |

To use the optional CrewAI path:

```bash
pip install -r backend/requirements-ai.txt
```

Then set `DEMO_MODE=false` and provide `GEMINI_API_KEY`. External model behavior and cost depend on the configured provider; demo mode remains the recommended portfolio setting.

Public demo writes are limited to 30 requests per minute per process and 500 stored tickets. Capacity and concurrency limits return `503`; rate limits return `429` with `Retry-After`. Set `WRITES_PER_MINUTE` and `MAX_TICKETS` to tune these limits. In-memory limits are per process: use a shared gateway limiter for a multi-instance deployment.

AI-mode writes require `API_TOKEN` and `Authorization: Bearer <token>`. The public browser demo intentionally uses no paid key; never expose an operator token in frontend build variables. All tickets remain public fictional demo data.

### Frontend

| Variable | Required | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | Recommended | Public base URL of the FastAPI service, without a trailing slash |

If the frontend cannot reach the API, it intentionally falls back to its bundled fictional dataset so the portfolio UI remains reviewable.

## Deployment

### Live portfolio deployment

- **Frontend:** [resolveai.amarasfaw.com](https://resolveai.amarasfaw.com/)
- **Backend API:** [resolveai-support-api.onrender.com](https://resolveai-support-api.onrender.com)
- **Health check:** [resolveai-support-api.onrender.com/health](https://resolveai-support-api.onrender.com/health)
- **API documentation:** [resolveai-support-api.onrender.com/docs](https://resolveai-support-api.onrender.com/docs)

The public frontend uses the deterministic demo API and does not require authentication or an external AI key. Select **Try AI triage**, enter a fictional customer issue, and the app will open the completed analysis before adding the ticket to the inbox. The free Render service may take up to roughly 50 seconds to wake after a period of inactivity.

### Backend on Render

The root `render.yaml` contains the service configuration.

1. Create a Render Blueprint from this repository.
2. Keep `Root Directory` as `backend`.
3. Use `pip install -r requirements.txt` for the demo deployment.
4. Use `uvicorn app.main:app --host 0.0.0.0 --port $PORT` as the start command.
5. Set `DEMO_MODE=true` and set `CORS_ORIGINS` to the final Vercel origin.
6. Confirm that `https://<render-service>/health` returns `healthy`.

For AI mode, change the build command to `pip install -r requirements-ai.txt`, set `DEMO_MODE=false`, and add the Gemini variables as secrets.

### Frontend on Vercel

1. Import the repository and set the project root to `frontend`.
2. Framework preset: `Vite`.
3. Build command: `npm run build`.
4. Output directory: `dist`.
5. Set `VITE_API_BASE_URL` to the Render API URL.
6. Redeploy after updating the backend `CORS_ORIGINS` value with the Vercel URL.

The frontend uses hash-based navigation, so portfolio routes remain stable on static hosting.

## Portfolio screenshots

These desktop captures show the public demo with fictional data.

- [Overview](screenshots/overview.jpg) shows queue counts, ticket volume, issue distribution, and runtime status.
- [Inbox](screenshots/inbox.jpg) shows the Needs Review, Escalated, and Resolved filters.
- [New Ticket](screenshots/new-ticket.jpg) shows quick-fill examples and the five processing stages.
- [Ticket review](screenshots/ticket-review.jpg) shows a draft reply, escalation, and the cited policy.


## Current limitations and next steps

- Ticket persistence is intentionally in memory; a production implementation would add PostgreSQL and migrations.
- Demo authentication and role-based access are not included.
- AI mode requires an external provider key and an operator bearer token. Tracing, prompt evaluation, and account-level cost controls remain deployment work.
- The interface creates and reviews suggested responses; it does not send email or modify a real support system.
- Production use would require company-specific policy review, security testing, privacy controls, audit logs, accessibility testing, and human escalation procedures.

## Legacy CLI

The original root-level `main.py`, `agents.py`, `tasks.py`, `ticket_rules.py`, `data/`, and `knowledge/` files remain available as a simpler learning example. See the historical CLI flow by installing the root `requirements.txt`, configuring the root `.env`, and running `python main.py --limit 2`.

