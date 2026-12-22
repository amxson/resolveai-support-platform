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

The deterministic pipeline classifies the issue, looks up a policy by shared keywords, fills a reply template, checks the reply's wording, then recommends a next action. The quality check covers wording only. It does not verify facts or policy. The operator reviews the evidence and draft before resolving or escalating the ticket.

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

## Evaluation

`eval/tickets_labeled.csv` has 60 fictional tickets across the eight categories, including sarcasm, tickets with two problems, and mixed Amharic and English. I ran the rules pipeline on it:

| Field | Correct | Accuracy |
| --- | ---: | ---: |
| Category | 55 / 60 | 91.7% |
| Priority | 30 / 60 | 50.0% |

- Priority is the weak part. The rules mark every bug as High and miss urgency that is not stated with a listed keyword, such as a payment stuck for two days.
- The category score is probably optimistic. An AI assistant wrote both the tickets and the keyword rules, so they share vocabulary that real customers may not use.
- AI also wrote and rechecked the labels, and nobody has labeled the set by hand. The second pass changed 17 priorities before any scoring. With the first labels, priority accuracy would be 58.3% and category accuracy would be the same. [eval/README.md](eval/README.md) lists the label rules and every change.
- I did not change the rules after seeing these results.

```bash
python eval/run_eval.py --rules-only
```

This prints the scores and a confusion matrix and writes `eval/results.json`. If `GEMINI_API_KEY` is set and `--rules-only` is left out, it also scores an optional Gemini classifier (`backend/app/services/llm_triage.py`). That classifier is used only by this script, not by the API, and I have not run it against the live model.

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
| `GEMINI_MODEL` | AI mode only | `gemini/gemini-3.8-flash` | Gemini model identifier (configurable via env var) |
| `CORS_ORIGINS` | Production | localhost | Comma-separated frontend origins |

To use the optional CrewAI path:

```bash
pip install -r backend/requirements-ai.txt
```

Then set `DEMO_MODE=false` and provide `GEMINI_API_KEY`. External model behavior and cost depend on the configured provider; demo mode remains the recommended portfolio setting.

The standalone demo API limits writes to 30 requests per minute per process and stores up to 500 tickets. Capacity and concurrency limits return `503`; rate limits return `429` with `Retry-After`. Set `WRITES_PER_MINUTE` and `MAX_TICKETS` to tune these limits. In-memory limits are per process: use a shared gateway limiter for a multi-instance deployment.

AI-mode writes on the standalone API require `API_TOKEN` and `Authorization: Bearer <token>`. Keep operator tokens out of frontend build variables. Use fictional tickets and policies in demo environments.

### Frontend

| Variable | Required | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | Recommended | Public base URL of the FastAPI service, without a trailing slash |

If the frontend cannot reach the API, it falls back to bundled fictional tickets. `backend/scripts/export_demo.py` writes them from the same rules pipeline.

## Deployment

### Hosted public demo and private workspace

- [Public demo](https://resolveai.amarasfaw.com/) opens directly to the support dashboard. Use fictional tickets to try the deterministic workflow without an account or API key. Vercel serves the frontend and the demo endpoint. Demo ticket changes are stored in the browser.
- [Private workspace sign-in](https://resolveai.amarasfaw.com/workspace) is for authorized operators. It connects to a separate Render API and hosted database. The free Render service may take about a minute to start after being idle.
- [Workspace API health](https://resolveai-support-api.onrender.com/health) shows whether the Render service is running. [Readiness](https://resolveai-support-api.onrender.com/ready) also checks database access.

The setup steps below deploy the standalone demo from `main`. The live hosted site at `resolveai.amarasfaw.com` currently deploys from the `codex/resolveai-production-foundation` branch, which adds a separate private workspace entry point and Vercel build setup. That branch has its own copy of the rules, so the evaluation above describes `main`, not the live site.

### Standalone demo backend on Render

The root `render.yaml` contains the service configuration.

1. Create a Render Blueprint from this repository.
2. Keep `Root Directory` as `backend`.
3. Use `pip install -r requirements.txt` for the demo deployment.
4. Use `uvicorn app.main:app --host 0.0.0.0 --port $PORT` as the start command.
5. Set `DEMO_MODE=true` and set `CORS_ORIGINS` to the final Vercel origin.
6. Confirm that `https://<render-service>/health` returns `healthy`.

For AI mode, change the build command to `pip install -r requirements-ai.txt`, set `DEMO_MODE=false`, and add the Gemini variables as secrets.

### Standalone demo frontend on Vercel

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

- The standalone demo API stores tickets in memory. The hosted public demo keeps its ticket snapshot in the browser.
- The public demo is open-access. The private workspace has a separate sign-in and database.
- AI mode requires an external provider key and an operator bearer token. Tracing, prompt evaluation, and account-level cost controls remain deployment work.
- The public demo creates and reviews suggested responses using fictional tickets. Approvals update the demo ticket only.
- Production use would require company-specific policy review, security testing, privacy controls, audit logs, accessibility testing, and human escalation procedures.

## Legacy CLI

The original four-agent CrewAI command-line prototype lives under `legacy-cli/` (`main.py`, `agents.py`, `tasks.py`, `ticket_rules.py`, `tools/`, `data/`, `knowledge/`, `output/`, `requirements.txt`, and `.env.example`). To run it:

```bash
cd legacy-cli
pip install -r requirements.txt
cp .env.example .env
python main.py --limit 2
```

