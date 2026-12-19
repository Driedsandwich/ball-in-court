"""Create a draft anchored to the selected ledger receipt."""
from __future__ import annotations

import re

from .llm import LLMClient
from .models import Decision, Item, Thread

ACTIONS = {
    "waiting_on_brand_legal": "Could you send the legal update or share when we should expect it?",
    "waiting_on_brand_payment": "Could you confirm the payment or purchase order status and the next date?",
    "waiting_on_brand_brief": "Could you share the outstanding brief materials or confirm their delivery date?",
    "waiting_on_brand_reply": "Could you reply to that item so we can agree on the next step?",
    "waiting_on_creator_content": "Could you share the content or confirm when it will be ready?",
    "waiting_on_creator_reply": "Could you confirm your decision so we can move this forward?",
    "terms_dispute": "Could you confirm what you can agree to on that point?",
}


def quoted_item(thread: Thread, item: Item, limit: int = 72) -> str:
    quote = item.receipt.quote
    words = list(re.finditer(r"\S+", quote))
    excerpt = quote if len(words) <= limit else quote[:words[limit - 1].end()]
    suffix = "" if excerpt == quote else " …"
    date = thread.messages[item.receipt.message_index].sent_at.date()
    due = f" (due {item.due_date.isoformat()})" if item.due_date else ""
    end = "" if not suffix and excerpt.rstrip()[-1:] in ".?!" else "."
    return f'On {date.isoformat()}{due}, the open item was “{excerpt}”{suffix}{end}'


def draft_nudge(thread: Thread, decision: Decision, client: LLMClient | None = None) -> dict:
    if decision.should_abstain:
        owners = set()
        examples = []
        for item in decision.blockers:
            if item.owner not in owners and len(examples) < 2:
                owners.add(item.owner)
                examples.append(quoted_item(thread, item, limit=30))
        text = "\n".join(["Please review who should act before contacting either party.", *examples])
        return {"recipient": "manager", "text": text, "kind": "internal"}
    if decision.category == "walk_away":
        return {"recipient": "manager", "text": "Please record the reason this deal is closing and confirm closure in the tracker.",
                "kind": "internal"}
    if decision.category == "not_stalled":
        return {"recipient": "none", "text": "", "kind": "none"}

    item = decision.blockers[0]
    evidence = quoted_item(thread, item)
    if decision.ball_with == "manager":
        return {"recipient": "manager", "text": f"{evidence}\nPlease complete the open item or record its next date.",
                "kind": "internal"}
    action = ACTIONS[decision.category]
    if client is not None:
        response = client.complete(
            [{"role": "system", "content": "Polish the action sentence as a friendly follow-up. "
              "Keep the same ask and add no facts, promises, quotes, or dates. Return a JSON object with action."},
             {"role": "user", "content": action}],
            lambda value: isinstance(value.get("action"), str)
            and 3 <= len(value["action"].split()) <= 18 and value["action"].endswith("?")
            and "\n" not in value["action"],
        )
        if response:
            action = response["action"]
    fallback = thread.brand if decision.ball_with == "brand" else thread.creator
    name = next((message.from_name for message in reversed(thread.messages)
                 if message.from_role == decision.ball_with), fallback)
    greeting = " ".join(name.split()[:5]) or "there"
    return {"recipient": decision.ball_with, "text": f"Hi {greeting},\n\n{evidence}\n{action}",
            "kind": "follow_up"}
