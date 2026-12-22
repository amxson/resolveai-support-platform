"""Evaluate rules-based triage and optional Gemini LLM triage on labeled tickets."""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.services.llm_triage import (
    ALLOWED_CATEGORIES,
    DEFAULT_GEMINI_MODEL,
    LLMTriageService,
    normalize_gemini_model,
    reset_process_call_count,
)
from app.services.workflow import WorkflowService

# Gemini 3.8 Flash paid-tier price per 1M tokens from January 1, 2027. Output includes
# thinking tokens. Check https://ai.google.dev/gemini-api/docs/pricing before quoting a cost.
DEFAULT_INPUT_USD_PER_1M = float(os.getenv("LLM_INPUT_USD_PER_1M", "1.50"))
DEFAULT_OUTPUT_USD_PER_1M = float(os.getenv("LLM_OUTPUT_USD_PER_1M", "7.50"))


def load_dataset(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"No rows found in {csv_path}")
    return rows


def build_confusion_matrix(
    truths: list[str], preds: list[str], labels: tuple[str, ...]
) -> dict[str, dict[str, int]]:
    matrix = {label: {other: 0 for other in labels} for label in labels}
    for truth, pred in zip(truths, preds):
        if truth not in matrix:
            matrix[truth] = {other: 0 for other in labels}
        matrix[truth][pred] = matrix[truth].get(pred, 0) + 1
    return matrix


def format_confusion_matrix(matrix: dict[str, dict[str, int]], labels: tuple[str, ...]) -> str:
    short = {label: label[:10] for label in labels}
    corner = "True \\ Pred"
    header = f"{corner:16s} " + " ".join(f"{short[label]:>10s}" for label in labels)
    lines = [header, "-" * len(header)]
    for truth in labels:
        row = matrix.get(truth, {})
        counts = " ".join(f"{row.get(pred, 0):10d}" for pred in labels)
        lines.append(f"{truth[:16]:16s} {counts}")
    return "\n".join(lines)


def evaluate_rules(rows: list[dict[str, str]]) -> dict[str, Any]:
    truth_cats, pred_cats = [], []
    truth_pris, pred_pris = [], []
    latencies_ms: list[float] = []
    details = []

    for row in rows:
        t0 = time.perf_counter()
        message = row["message"].lower()
        pred_cat = WorkflowService._classify(message)
        pred_sent = WorkflowService._sentiment(message)
        pred_pri = WorkflowService._priority(message, pred_cat, pred_sent)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        truth_cats.append(row["category"])
        pred_cats.append(pred_cat)
        truth_pris.append(row["priority"])
        pred_pris.append(pred_pri)
        latencies_ms.append(elapsed_ms)
        details.append(
            {
                "id": row["id"],
                "true_category": row["category"],
                "pred_category": pred_cat,
                "true_priority": row["priority"],
                "pred_priority": pred_pri,
                "latency_ms": round(elapsed_ms, 4),
            }
        )

    cat_correct = sum(t == p for t, p in zip(truth_cats, pred_cats))
    pri_correct = sum(t == p for t, p in zip(truth_pris, pred_pris))
    n = len(rows)
    return {
        "mode": "rules",
        "total": n,
        "category_accuracy": round(cat_correct / n, 4),
        "priority_accuracy": round(pri_correct / n, 4),
        "category_correct": cat_correct,
        "priority_correct": pri_correct,
        "median_latency_ms": round(statistics.median(latencies_ms), 4),
        "estimated_cost_usd": 0.0,
        "estimated_cost_per_ticket_usd": 0.0,
        "confusion_matrix": build_confusion_matrix(truth_cats, pred_cats, ALLOWED_CATEGORIES),
        "predictions": details,
    }


def evaluate_llm(rows: list[dict[str, str]], settings: Settings) -> dict[str, Any]:
    reset_process_call_count()
    service = LLMTriageService(settings, max_calls=len(rows) + 5)
    truth_cats, pred_cats = [], []
    truth_pris, pred_pris = [], []
    latencies_ms: list[float] = []
    sources: Counter[str] = Counter()
    total_in = 0
    total_out = 0
    details = []

    for row in rows:
        result = service.triage(row["subject"], row["message"])
        truth_cats.append(row["category"])
        pred_cats.append(result.category)
        truth_pris.append(row["priority"])
        pred_pris.append(result.priority)
        latencies_ms.append(result.latency_ms)
        sources[result.source] += 1
        total_in += result.input_tokens
        total_out += result.output_tokens
        details.append(
            {
                "id": row["id"],
                "true_category": row["category"],
                "pred_category": result.category,
                "true_priority": row["priority"],
                "pred_priority": result.priority,
                "source": result.source,
                "fallback_reason": result.fallback_reason,
                "latency_ms": result.latency_ms,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
            }
        )

    cat_correct = sum(t == p for t, p in zip(truth_cats, pred_cats))
    pri_correct = sum(t == p for t, p in zip(truth_pris, pred_pris))
    n = len(rows)
    total_cost = (
        (total_in / 1_000_000.0) * DEFAULT_INPUT_USD_PER_1M
        + (total_out / 1_000_000.0) * DEFAULT_OUTPUT_USD_PER_1M
    )
    return {
        "mode": "llm",
        "model": normalize_gemini_model(settings.gemini_model or DEFAULT_GEMINI_MODEL),
        "total": n,
        "category_accuracy": round(cat_correct / n, 4),
        "priority_accuracy": round(pri_correct / n, 4),
        "category_correct": cat_correct,
        "priority_correct": pri_correct,
        "median_latency_ms": round(statistics.median(latencies_ms), 2),
        "total_input_tokens": total_in,
        "total_output_tokens": total_out,
        "estimated_cost_usd": round(total_cost, 6),
        "estimated_cost_per_ticket_usd": round(total_cost / n, 6),
        "sources": dict(sources),
        "confusion_matrix": build_confusion_matrix(truth_cats, pred_cats, ALLOWED_CATEGORIES),
        "predictions": details,
    }


def print_report(summary: dict[str, Any]) -> None:
    label = summary["mode"].upper()
    if summary.get("model"):
        label = f"{label} ({summary['model']})"
    print(f"\n=== {label} ({summary['total']} tickets) ===")
    print(
        f"Category accuracy: {summary['category_accuracy'] * 100:.1f}% "
        f"({summary['category_correct']}/{summary['total']})"
    )
    print(
        f"Priority accuracy: {summary['priority_accuracy'] * 100:.1f}% "
        f"({summary['priority_correct']}/{summary['total']})"
    )
    print(f"Median latency:    {summary['median_latency_ms']} ms")
    print(
        f"Estimated cost:    ${summary['estimated_cost_usd']:.6f} total "
        f"(${summary['estimated_cost_per_ticket_usd']:.6f}/ticket)"
    )
    print("\nCategory confusion matrix:")
    print(format_confusion_matrix(summary["confusion_matrix"], ALLOWED_CATEGORIES))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=REPO_ROOT / "eval" / "tickets_labeled.csv",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "eval" / "results.json",
    )
    parser.add_argument("--rules-only", action="store_true", help="Skip LLM mode even if GEMINI_API_KEY is set")
    args = parser.parse_args()

    rows = load_dataset(args.dataset)
    settings = Settings()
    rules_result = evaluate_rules(rows)
    print_report(rules_result)

    llm_result = None
    api_key = (settings.gemini_api_key or os.getenv("GEMINI_API_KEY", "")).strip()
    if api_key and not args.rules_only:
        llm_result = evaluate_llm(rows, settings)
        print_report(llm_result)
    else:
        print("\nGEMINI_API_KEY not set (or --rules-only specified); skipped LLM evaluation.")

    output_payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.dataset.relative_to(REPO_ROOT)) if args.dataset.is_relative_to(REPO_ROOT) else str(args.dataset),
        "ticket_count": len(rows),
        "rules": rules_result,
        "llm": llm_result,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output_payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved results to {args.output}")


if __name__ == "__main__":
    main()
