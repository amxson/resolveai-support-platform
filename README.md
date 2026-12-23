# ResolveAI Support Platform

[Open the live demo](https://resolveai.amarasfaw.com/)

![ResolveAI dashboard](screenshots/overview.jpg)

ResolveAI turns a customer issue into a ticket that a support operator can review. It detects urgency, retrieves a matching policy, drafts a reply, and recommends whether to resolve or escalate the ticket. The public demo uses fictional policies and needs no account. New tickets are triaged by an OpenAI model, and a person approves every reply.

## Try the public demo

1. Open the [live demo](https://resolveai.amarasfaw.com/) and choose **New Ticket**.
2. Use a **Quick fill** example or enter a fictional issue. The subject, message and first name go to OpenAI, so do not enter real customer details. Select **Create & Analyze Ticket**.
3. In the ticket detail, inspect the **Triage summary**, **Policy citation** when present, and **Customer reply & quality gate**. Review or edit the draft before choosing **Approve & Resolve**.
4. Return to **Inbox** to see the result. Use **Needs Review**, **Escalated**, or **Resolved** to filter the queue.

| Inbox | Ticket review |
| --- | --- |
| ![ResolveAI inbox with review and escalation filters](screenshots/inbox.jpg) | ![ResolveAI ticket detail with draft and policy citation](screenshots/ticket-review.jpg) |

All ticket updates in this walkthrough are part of the browser demo. Approving a reply updates the sample ticket. It does not send a real email.

## From CLI script to platform prototype

The original repository was a four-agent command-line workflow. It read five CSV tickets, searched one local Markdown policy file, drafted replies through Gemini, printed results, and saved them to `output/results.md`.

This version keeps that learning project intact while adding:

- `backend/` — a FastAPI service, live OpenAI triage with keyword rules as the fallback, an optional five-agent CrewAI adapter, the private workspace, and tests
- `frontend/` — a React + TypeScript + Vite operations dashboard and the workspace app
- `eval/` — 60 labeled tickets and a script that scores the rules and the live model
- `screenshots/` — four browser-captured demo images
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

## Evaluation

`eval/tickets_labeled.csv` has 60 fictional tickets. An AI assistant wrote the tickets and labels and nobody has labeled them by hand, so these scores are a regression check, not accuracy on real mail.

| Engine | Category | Priority |
| --- | ---: | ---: |
| Keyword rules | 51 / 60 | 29 / 60 |
| `gpt-6-luna` (live) | 57 / 60 | 44 / 60 |

The prompt contains the priority rules used for labeling and the keyword rules do not, which gives the model an advantage on priority. It also rates some refund requests too high. [eval/README.md](eval/README.md) has the details.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service status and which triage engine is active |
| `GET` | `/tickets` | List tickets; filter by status, priority, or category |
| `POST` | `/tickets` | Create a new ticket and run the complete analysis workflow |
| `GET` | `/tickets/{id}` | Retrieve one ticket and its workflow evidence |
| `POST` | `/tickets/{id}/analyze` | Run triage, retrieval, drafting, review, and routing |
| `POST` | `/tickets/{id}/generate-response` | Generate or return the reviewed response |
| `GET` | `/knowledge-base` | List fictional demo articles |
| `GET` | `/analytics` | Return aggregate demonstration metrics |

Interactive API documentation is available at `/docs` while the backend is running.

## Tech stack

- **AI:** OpenAI Responses API with structured output (`gpt-6-luna`), and an optional CrewAI path that uses Gemini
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
| `TRIAGE_OPENAI_API_KEY` | Live triage | empty | Turns live triage on; never expose it in the frontend |
| `TRIAGE_MODEL` | No | `gpt-6-luna` | OpenAI model |
| `TRIAGE_CALLS_PER_CLIENT_HOUR` | No | `10` | Model calls per visitor, per server process |
| `TRIAGE_CALLS_PER_DAY` | No | `200` | Model calls in total, per server process |
| `DEMO_MODE` | No | `true` | Set to `false` only for the CrewAI path |
| `FALLBACK_ON_AI_ERROR` | No | `true` | Uses keyword rules when the model fails |
| `GEMINI_API_KEY` | CrewAI only | empty | Gemini credential; never expose it in the frontend |
| `GEMINI_MODEL` | CrewAI only | `gemini/gemini-2.0-flash` | CrewAI model identifier |
| `CORS_ORIGINS` | Production | localhost | Comma-separated frontend origins |

To use the optional CrewAI path:

```bash
pip install -r backend/requirements-ai.txt
```

Then set `DEMO_MODE=false` and provide `GEMINI_API_KEY`. External model behavior and cost depend on the configured provider.

The standalone demo API limits writes to 30 requests per minute per process and stores up to 500 tickets. Capacity and concurrency limits return `503`; rate limits return `429` with `Retry-After`. Set `WRITES_PER_MINUTE` and `MAX_TICKETS` to tune these limits. In-memory limits are per process: use a shared gateway limiter for a multi-instance deployment.

CrewAI-mode writes require `API_TOKEN` and `Authorization: Bearer <token>`. Keep operator tokens out of frontend build variables. Use fictional tickets and policies in demo environments.

### Frontend

| Variable | Required | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | Recommended | Public base URL of the FastAPI service, without a trailing slash |

If the frontend cannot reach the API, it intentionally falls back to its bundled fictional dataset so the portfolio UI remains reviewable.

## Deployment

### Hosted public demo and private workspace

- [Public demo](https://resolveai.amarasfaw.com/) opens directly to the support dashboard. Try it with fictional tickets, no account needed. Vercel serves the frontend and the demo endpoint. Demo ticket changes are stored in the browser.
- [Private workspace sign-in](https://resolveai.amarasfaw.com/workspace) is for authorized operators. It connects to a separate Render API and hosted database. The free Render service may take about a minute to start after being idle.
- [Workspace API health](https://resolveai-support-api.onrender.com/health) shows whether the Render service is running. [Readiness](https://resolveai-support-api.onrender.com/ready) also checks database access.

The two parts deploy separately:

- **Public demo on Vercel:** follow the [demo release steps](docs/PUBLIC-DEMO-RELEASE.md). They also cover the OpenAI key and spending limits.
- **Private workspace on Render:** `render.yaml` holds the service settings. See the [hosted release notes](docs/HOSTED-RELEASE.md) and [workspace setup](docs/WORKSPACE.md).

## Portfolio screenshots

These desktop captures show the public demo with fictional data.

- [Overview](screenshots/overview.jpg) shows queue counts, ticket volume, issue distribution, and runtime status.
- [Inbox](screenshots/inbox.jpg) shows the Needs Review, Escalated, and Resolved filters.
- [New Ticket](screenshots/new-ticket.jpg) shows quick-fill examples and the five processing stages.
- [Ticket review](screenshots/ticket-review.jpg) shows a draft reply, escalation, and the cited policy.


## Current limitations and next steps

- A local API stores tickets in SQLite. The hosted public demo keeps its ticket snapshot in the browser.
- The public demo is open-access. The private workspace has a separate sign-in and database.
- Call limits are counted per server process, so prepaid OpenAI credit is the real spending cap. The checks on a reply cover its wording and its policy quote, not whether it is correct.
- The private workspace has its own Gemini drafting path, which still needs live acceptance testing.
- The public demo creates and reviews suggested responses using fictional tickets. Approvals update the demo ticket only.
- Production use would require company-specific policy review, security testing, privacy controls, audit logs, accessibility testing, and human escalation procedures.

## Legacy CLI

The original root-level `main.py`, `agents.py`, `tasks.py`, `ticket_rules.py`, `data/`, and `knowledge/` files remain available as a simpler learning example. See the historical CLI flow by installing the root `requirements.txt`, configuring the root `.env`, and running `python main.py --limit 2`.

