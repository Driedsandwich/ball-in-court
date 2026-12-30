"""Decide who can act using verified, ordered evidence."""
from __future__ import annotations

import re
from datetime import datetime

from .ledger import (
    PROMISE, REPORTED_COMMITMENT, REQUEST, TERMS, UNDELIVERED, clauses, is_answer_action,
)
from .models import Decision, Item, Thread

RECENT_DAYS = 3
GHOST_DAYS = 45
MODEL_ACTION_CONFIDENCE = 0.80
DISPUTE = re.compile(
    r"\b(?:can't|cannot|won't|will not|doesn't|do not|don't|reject\w*|too low|"
    r"too broad|nonnegotiable|non-negotiable|push back|counteroffer|our minimum|"
    r"our limit|cap is|only offer|only accept|is a dealbreaker|"
    r"(?:\d+\s+(?:days?|weeks?|months?|years?)|usage),?\s+not\s+\d+|"
    r"(?:our|a|the) counter)\b", re.I,
)
PAYMENT_DEPENDENCY = re.compile(
    r"\b(?:pay|release|process|wire)\b.*\b(?:without|until|before|unless)\b", re.I,
)
RESOLUTION = re.compile(r"\b(?:we agree|we accept|agreed|we can accept|approved|works for us)\b", re.I)
REFUSAL = re.compile(
    r"^no[.!]?$|\b(?:we(?:['’]re| are) (?:passing|skipping|going to pass)|"
    r"we decline|we won['’]t proceed)\b|\b(?:package|proposal|deal|campaign)\b.*"
    r"\b(?:outside (?:this|our|the) (?:cycle|scope|budget|window)|off the table|isn['’]t a fit|not a fit)\b|"
    r"\bwe(?:['’]re| are) (?:not able|unable) to (?:proceed|move forward)\b", re.I,
)
CLOSE_DEAL = re.compile(r"\bclose (?:this (?:deal|out)|the deal)\b", re.I)
NEGATED_CLOSE = re.compile(r"\b(?:not|never|cannot|\w+n['’]t)\s+(?:yet\s+)?$", re.I)
WALK = re.compile(
    r"\b(?:gift[- ]card|seed phrase|bank password|pay (?:an|a|the) upfront|"
    r"no payment ever|unpaid forever|sign away all rights|"
    r"we(?:'re| are) walking away|"
    r"we decline (?:the|this) deal|do not proceed with this deal|"
    r"we(?:['’]re| are) declining and will not (?:continue|proceed)|"
    r"(?:return|send|wire) (?:us |back )?(?:the )?(?:extra|excess|difference) \$?\d+|"
    r"pay\b[^.!?;]{0,60}\b(?:onboarding|activation|processing) fee\b[^.!?;]{0,30}\brefundable)\b", re.I,
)
UNRESOLVED = re.compile(
    r"\b(?:waiting|still pending|no answer|no update|still blocked|stuck|"
    r"still with|need to figure|on hold|haven't heard|haven’t heard|"
    r"nothing has moved)\b", re.I,
)
CREATOR_SIDE = re.compile(
    r"\b(?:creator|talent)['’]s\b|\b(?:with|from)\s+(?:the\s+)?(?:creator|talent)\b", re.I,
)


def category_for(item: Item) -> str:
    if item.owner == "brand":
        if item.topic in ("legal", "payment", "brief"):
            return f"waiting_on_brand_{item.topic}"
        return "waiting_on_brand_reply"
    if item.owner == "creator":
        if item.topic == "content" and not is_answer_action(item.receipt.quote):
            return "waiting_on_creator_content"
        return "waiting_on_creator_reply"
    if item.topic in ("legal", "payment", "brief"):
        return f"waiting_on_brand_{item.topic}"
    if item.topic == "content" or CREATOR_SIDE.search(item.receipt.quote):
        return "waiting_on_creator_reply"
    return "waiting_on_brand_reply"


def thread_signals(thread: Thread, now: datetime) -> tuple[bool, bool, bool]:
    walk, dispute, unresolved = False, False, False
    refusal_at = None
    latest_brand = None
    for message in thread.messages:
        if message.from_role == "brand":
            latest_brand = message.sent_at
        for quote, _, _ in clauses(message.body):
            close_deal = any(not NEGATED_CLOSE.search(quote, 0, match.start())
                             for match in CLOSE_DEAL.finditer(quote))
            if WALK.search(quote) or close_deal:
                walk = True
            if message.from_role == "brand" and REFUSAL.search(quote):
                refusal_at = message.sent_at
            if TERMS.search(quote):
                if DISPUTE.search(quote.replace("’", "'")) and not PAYMENT_DEPENDENCY.search(quote):
                    dispute = True
                elif RESOLUTION.search(quote):
                    dispute = False
            if message is thread.messages[-1] and UNRESOLVED.search(quote):
                unresolved = True
    if refusal_at is not None and latest_brand is not None:
        walk |= latest_brand <= refusal_at and (now - refusal_at).total_seconds() > GHOST_DAYS * 86400
    return walk, dispute, unresolved


def supported_model_action(thread: Thread, item: Item, suggestion: str, dispute: bool) -> bool:
    # A verbatim quote can still be a status update, a condition, or a completed handoff.
    if item.owner == "none" or (dispute and item.topic != "terms"):
        return False
    if suggestion != category_for(item) and not (dispute and suggestion == "terms_dispute"):
        return False
    quote = item.receipt.quote
    if UNDELIVERED.search(quote):
        return False
    if item.kind == "commitment":
        return bool(PROMISE.search(quote) or REPORTED_COMMITMENT.match(quote))
    message = thread.messages[item.receipt.message_index]
    return message.to_role == item.owner and bool(REQUEST.search(quote))


MODEL_CATEGORY_CONFIDENCE = 0.90


def side_of(category: str) -> str | None:
    if category.startswith("waiting_on_brand_"):
        return "brand"
    if category.startswith("waiting_on_creator_"):
        return "creator"
    if category in ("not_stalled", "walk_away"):
        return "none"
    return None


def decide(thread: Thread, ledger: list[Item], now: datetime,
           model: dict | None = None) -> Decision:
    """Rules decide first; a confident model category then wins on unseen wording.

    The hand-written rules fit the threads they were tuned on and miss new phrasing,
    while the model's category held up better on unseen threads. So a model category
    with confidence >= 0.90 replaces the rule category. The ball follows the side the
    category names (brand or creator); for a terms dispute the rule owner stays.
    Abstentions, receipts and the open-item ledger always come from the verified rules path.
    """
    ruled = decide_rules(thread, ledger, now, model)
    if not model or model.get("confidence", 0) < MODEL_CATEGORY_CONFIDENCE:
        return ruled
    suggestion = model.get("category")
    if not suggestion or suggestion == ruled.category:
        return ruled
    side = side_of(suggestion)
    if ruled.should_abstain or side is None:
        return ruled
    # Guards the model cannot cross: an explicit dispute found by the rules stays a dispute,
    # recent activity with no passed deadline stays not stalled, and the model alone never
    # closes a deal (walk_away needs a rule signal).
    if ruled.category in ("terms_dispute", "not_stalled") or suggestion == "walk_away":
        return ruled
    # On the same side, a specific rule category (legal, payment, brief, content) beats the model;
    # the rules' generic "..._reply" fallback gives way to a more specific model category.
    if side_of(ruled.category) == side and not ruled.category.endswith("_reply"):
        return ruled
    open_items = [item for item in ledger if item.fulfillment is None]
    if side == "none":
        blockers: tuple[Item, ...] = ()
    else:
        blockers = tuple(item for item in open_items if item.owner == side)
        if not blockers:
            return ruled  # the model names a side that no verified open item supports
    reason = (f"The model reads this as {suggestion} (confidence {model['confidence']:.2f}) "
              f"and a verified open item backs the {side}; rules alone said {ruled.category}."
              if side != "none" else
              f"The model reads this as {suggestion} (confidence {model['confidence']:.2f}); "
              f"rules alone said {ruled.category}.")
    return Decision(suggestion, side, False, ruled.days_silent, reason, blockers)


def decide_rules(thread: Thread, ledger: list[Item], now: datetime,
                 model: dict | None = None) -> Decision:
    days = max(0, (now - thread.messages[-1].sent_at).days)
    walk, dispute, unresolved = thread_signals(thread, now)
    if walk:
        return Decision("walk_away", "none", False, days, "The thread contains a deal-ending signal.", ())

    open_items = tuple(item for item in ledger if item.fulfillment is None)
    rule_actions = tuple(item for item in open_items if item.receipt.source == "rules")
    rule_owners = {item.owner for item in rule_actions}
    model_actions = ()
    if model and model["confidence"] >= MODEL_ACTION_CONFIDENCE:
        model_actions = tuple(
            item for item in open_items
            if item.receipt.source == "llm" and item.owner not in rule_owners
            and supported_model_action(thread, item, model["category"], dispute)
        )
    blockers = rule_actions + model_actions
    primary = blockers[0] if blockers else None
    owners = {item.owner for item in blockers}
    overdue = any(item.due_date and item.due_date <= now.date() for item in blockers)
    two_blockers = len(owners - {"none"}) > 1
    if dispute and (not two_blockers or primary.topic == "terms"):
        category = "terms_dispute"
    elif two_blockers:
        category = category_for(primary)
    elif days < RECENT_DAYS and not overdue:
        category = "not_stalled"
    elif primary:
        category = category_for(primary)
    elif unresolved:
        category = "waiting_on_brand_reply"
    else:
        category = "not_stalled"

    reasons = []
    if two_blockers:
        parties = " and ".join(sorted(owners - {"none"}))
        reasons.append(f"Two blockers point to different parties ({parties}).")
    if "none" in owners:
        reasons.append("At least one request has no identifiable recipient.")
    if not primary and (dispute or unresolved):
        reasons.append("The thread signals a blocker without a verified action to assign.")
    if reasons:
        ball = primary.owner if two_blockers else "none"
        return Decision(category, ball, True, days, " ".join(reasons), blockers)
    if category == "not_stalled":
        reason = ("Activity is recent and no extracted deadline has passed."
                  if primary else "No outstanding action has enough evidence to assign.")
        return Decision(category, "none", False, days, reason, blockers)
    if rule_actions:
        reason = f"The oldest rule-backed open {primary.kind} is assigned to the {primary.owner}."
    else:
        reason = f"A verified quote supports the model's open {primary.kind} for the {primary.owner}."
    return Decision(category, primary.owner, False, days, reason, blockers)
