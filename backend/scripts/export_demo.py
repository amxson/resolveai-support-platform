"""Write the frontend's offline demo data from the real rules pipeline.

Run from backend/: python scripts/export_demo.py
"""

import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.config import Settings  # noqa: E402
from app.data import DEMO_TICKETS  # noqa: E402
from app.services.workflow import WorkflowService  # noqa: E402

OUTPUT = BACKEND.parent / "frontend" / "src" / "demoTickets.json"


def main() -> None:
    tickets = WorkflowService(Settings(_env_file=None)).build_demo_tickets(DEMO_TICKETS)
    data = [ticket.model_dump(mode="json") for ticket in tickets]
    for ticket in data:
        ticket["updated_at"] = ticket["created_at"]
        for step in ticket["agent_steps"]:
            step["duration_ms"] = 0
    OUTPUT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(data)} tickets to {OUTPUT}")


if __name__ == "__main__":
    main()
