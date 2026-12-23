"""Score triage on eval/tickets_labeled.csv.

    python eval/run_eval.py            # keyword rules only, no network
    python eval/run_eval.py --live     # also the live model, needs TRIAGE_OPENAI_API_KEY
"""

import argparse
import csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402
from app.models import TicketCreate  # noqa: E402
from app.services.workflow import WorkflowService  # noqa: E402


def score(service: WorkflowService, rows: list[dict[str, str]], workers: int) -> dict:
    def run(row):
        ticket = service.create_ticket(
            row["id"],
            TicketCreate(
                subject=row["subject"],
                message=row["message"],
                customer_name="Sam Tester",
                customer_email="sam@example.com",
            ),
        )
        return service.analyze(ticket)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(run, rows))
    count = len(rows)
    category = sum(t.category == row["category"] for t, row in zip(results, rows))
    priority = sum(t.priority == row["priority"] for t, row in zip(results, rows))
    return {
        "tickets": count,
        "engines": dict(Counter(t.engine_mode for t in results)),
        "category_correct": category,
        "priority_correct": priority,
        "tickets_with_a_cited_policy": sum(t.knowledge_match is not None for t in results),
        "replies_passing_every_check": sum(t.quality_review.score == 100 for t in results),
        "median_ms": statistics.median(
            sum(step.duration_ms for step in t.agent_steps) for t in results
        ),
        "predictions": [
            {
                "id": row["id"],
                "category": [row["category"], t.category],
                "priority": [row["priority"], t.priority],
                "engine": t.engine_mode,
                "note": t.events[-1].detail,
                "policy": t.knowledge_match.article_id if t.knowledge_match else None,
                "reply": t.final_response,
            }
            for t, row in zip(results, rows)
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    with (ROOT / "eval/tickets_labeled.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    report = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    report["rules"] = score(
        WorkflowService(Settings(_env_file=None, triage_openai_api_key="")), rows, 1
    )
    if args.live:
        service = WorkflowService(Settings(triage_calls_per_day=len(rows)))
        if not service.ai.enabled:
            sys.exit("Set TRIAGE_OPENAI_API_KEY to run the live model.")
        report["live"] = score(service, rows, 4)

    for name in ("rules", "live"):
        if name in report:
            print(name, {k: v for k, v in report[name].items() if k != "predictions"})
    (ROOT / "eval/results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
