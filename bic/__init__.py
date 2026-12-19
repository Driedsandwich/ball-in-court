"""Ball in Court, a receipt-backed stalled-deal triage tool."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime

from .court import decide
from .ledger import build_ledger
from .llm import LLMClient, analysis_prompt, valid_analysis
from .models import REFERENCE_NOW, Item, Thread, timestamp
from .nudge import draft_nudge

__version__ = "0.1.0"


def item_dict(item: Item) -> dict:
    value = asdict(item)
    value["owner"] = item.owner
    value["due_date"] = item.due_date.isoformat() if item.due_date else None
    value["status"] = "fulfilled" if item.fulfillment else "open"
    return value


def analyze(thread: Thread, *, now: str | datetime = REFERENCE_NOW,
            client: LLMClient | None = None, polish: bool = False) -> dict:
    if isinstance(now, str):
        now = timestamp(now)
    model = client.complete(analysis_prompt(thread, now.isoformat()), valid_analysis) if client else None
    source = client.last_status if client else "rules"
    ledger, audit = build_ledger(thread, model["items"] if model else None,
                                model["fulfillments"] if model else None)
    decision = decide(thread, ledger, now, model)
    return {
        "id": thread.id, "category": decision.category, "ball_with": decision.ball_with,
        "should_abstain": decision.should_abstain, "days_silent": decision.days_silent,
        "reason": decision.reason, "source": source, "model_category": model["category"] if model else None,
        "model_confidence": model["confidence"] if model else None,
        "ledger": [item_dict(item) for item in ledger],
        "open_items": [item_dict(item) for item in ledger
                       if item.fulfillment is None and decision.category != "walk_away"],
        "verification": asdict(audit),
        "nudge": draft_nudge(thread, decision, client if polish else None),
    }
