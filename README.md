# ResolveAI Support Platform

**Production transformation in progress:** the separate authenticated workspace
now has persistent records, organization roles, invitations, session/CSRF
protection, versioned draft approval and audit history. See
[workspace setup and limits](docs/WORKSPACE.md) and
[audit and implementation phases](docs/TRANSFORMATION.md).
The existing screenshots and demo instructions below describe the portfolio
environment. They do not establish production readiness.

The workspace also includes leased Gemini analysis jobs with validated citations,
and a Gmail OAuth/import/send path. Provider acceptance, AI quality and real
delivery still require live test-account verification. See [integration setup](docs/INTEGRATIONS.md).

![ResolveAI dashboard](screenshots/01-dashboard.png)

ResolveAI Support Platform is an **AI-powered customer support operations prototype** built to demonstrate multi-agent automation, ticket triage, response drafting, knowledge retrieval, quality review, escalation decisions, and support analytics.

> **Portfolio disclosure:** this project is not presented as software used by a real company. The customers, tickets, policies, analytics, performance figures, operator profile, and product name in the demo are fictional. They exist to make the workflow easy to evaluate without exposing real support data.

## What the prototype demonstrates

- Interactive ticket intake that creates, analyzes, and routes a custom issue in one flow
- A filterable support inbox that immediately includes newly created demo tickets
- Category, priority, urgency, and sentiment detection
- Knowledge-base retrieval with visible match evidence
- Draft response generation and a separately reviewed final response
- Escalation decisions, ticket status, and suggested next actions
- Live OpenAI triage with a checked policy quote, and keyword rules as the fallback
- Human-in-the-loop approval language throughout the interface
- Dashboard and analytics views built from clearly labeled sample metrics
- A no-key rules mode, live OpenAI triage, and an optional five-agent CrewAI path
- Responsive desktop and mobile layouts

## From CLI script to platform prototype

The original repository was a four-agent command-line workflow. It read five CSV tickets, searched one local Markdown policy file, drafted replies through Gemini, printed results, and saved them to `output/results.md`.

This version keeps that learning project intact while adding:

- `backend/` — a FastAPI service, data models, deterministic demo workflow, optional five-agent CrewAI adapter, analytics, CORS, error handling, and tests
- `frontend/` — a React + TypeScript + Vite operations dashboard with five product views and API fallback behavior
- `screenshots/` — three browser-captured portfolio images
- `render.yaml` and `frontend/vercel.json` — deployment configuration for Render and Vercel
- `.github/workflows/ci.yml` — automated API tests and a frontend production build

## How a ticket is triaged

With `TRIAGE_OPENAI_API_KEY` set, creating or re-running a ticket makes one OpenAI call:

1. **Policy lookup.** Code ranks the knowledge base by shared words and sends up to six policies.
2. **Triage and draft.** The model returns the category, priority, sentiment, the policy it used, a quote from it, and a reply.
3. **Citation check.** The quote must appear word for word in that policy. If it does not, the citation is dropped and the ticket is escalated.
4. **Reply checks.** Code looks for guarantees, claims that something was already done, requests for passwords or codes, and links that are not in the policies. A failed check escalates the ticket.
5. **Routing.** The ticket goes to review or to a specialist. A person approves every reply.

These checks cover wording and quoting. They do not prove that a reply is correct.

Without a key, or when the model fails or a limit is reached, keyword rules and reply templates run instead. The ticket says which engine handled it. The six sample tickets always use the rules, so loading the demo costs nothing.

The model receives the subject, the message, the customer's first name and the policy text. It does not receive the email address, surname or order reference fields.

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

- **Frontend:** [resolveai-support-platform.vercel.app](https://resolveai-support-platform.vercel.app)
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

The repository includes browser-tested screenshots captured from the connected public deployment at a 1440px-wide desktop viewport:

- `screenshots/01-dashboard.png` — metrics, workflow chart, issue mix, recent tickets, and agent stages
- `screenshots/02-new-ticket.png` — professional customer issue intake and the five-stage AI workflow preview
- `screenshots/03-ticket-analysis.png` — a custom delayed-order request with triage, knowledge match, reviewed response, next action, and escalation guidance

## Suggested Upwork portfolio description

> **AI-Powered Customer Support Platform Prototype**  
> I built a portfolio-grade customer support operations prototype using React, TypeScript, FastAPI, Python, and CrewAI. Clients can enter a fictional customer issue and test a complete five-stage workflow for ticket triage, sentiment and urgency detection, knowledge-base retrieval, response drafting, quality review, escalation routing, and human approval. The project includes a responsive support inbox, evidence-rich ticket analysis, analytics dashboards, a documented REST API, automated tests, deterministic no-key demo mode, and public deployment. All customers, policies, tickets, and metrics shown are fictional demonstration data; the project is not represented as a production system used by a real company.

## Current limitations and next steps

- Ticket persistence is intentionally in memory; a production implementation would add PostgreSQL and migrations.
- Demo authentication and role-based access are not included.
- AI mode requires an external provider key and an operator bearer token. Tracing, prompt evaluation, and account-level cost controls remain deployment work.
- The interface creates and reviews suggested responses; it does not send email or modify a real support system.
- Production use would require company-specific policy review, security testing, privacy controls, audit logs, accessibility testing, and human escalation procedures.

## Legacy CLI

The original root-level `main.py`, `agents.py`, `tasks.py`, `ticket_rules.py`, `data/`, and `knowledge/` files remain available as a simpler learning example. See the historical CLI flow by installing the root `requirements.txt`, configuring the root `.env`, and running `python main.py --limit 2`.

