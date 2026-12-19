"""The confident-model category step that runs after the rule decision (made-up mini threads)."""
from bic.court import decide
from bic.ledger import build_ledger
from bic.models import REFERENCE_NOW, Thread, timestamp

NOW = timestamp(REFERENCE_NOW)


def thread(*messages):
    return Thread.from_dict({
        "id": "M1", "creator": "Ada Quill", "brand": "Pinecrest Kettles", "deal_value_usd": 2000,
        "messages": [
            {"from_role": role, "from_name": name, "sent_at": sent, "body": body}
            for role, name, sent, body in messages
        ],
    })


CONTRACT = thread(
    ("manager", "Rae Lin", "2026-11-20T10:00:00Z", "Hi Owen, can you send the contract this week?"),
    ("brand", "Owen Pike", "2026-11-21T09:00:00Z", "Our legal team is finishing it. We'll send the contract by Friday."),
    ("manager", "Rae Lin", "2026-12-02T10:00:00Z", "Hi Owen, any news?"),
)


def rules_only():
    ledger, _ = build_ledger(CONTRACT)
    return ledger, decide(CONTRACT, ledger, NOW)


def test_low_confidence_model_leaves_the_rule_decision():
    ledger, ruled = rules_only()
    model = {"category": "waiting_on_creator_content", "confidence": 0.85}
    assert decide(CONTRACT, ledger, NOW, model) == ruled


def test_model_cannot_move_the_ball_to_a_side_without_a_verified_open_item():
    ledger, ruled = rules_only()
    assert all(item.owner != "creator" for item in ledger if item.fulfillment is None)
    model = {"category": "waiting_on_creator_content", "confidence": 0.95}
    assert decide(CONTRACT, ledger, NOW, model) == ruled


def test_model_alone_never_closes_a_deal():
    ledger, ruled = rules_only()
    model = {"category": "walk_away", "confidence": 1.0}
    assert decide(CONTRACT, ledger, NOW, model).category == ruled.category


BUDGET = thread(
    ("manager", "Rae Lin", "2026-11-20T10:00:00Z", "Hi Owen, can you confirm the budget this week?"),
    ("brand", "Owen Pike", "2026-11-21T09:00:00Z", "We'll get back to you on the numbers by Friday."),
    ("manager", "Rae Lin", "2026-12-02T10:00:00Z", "Hi Owen, any news?"),
)


def test_confident_specific_model_category_replaces_a_generic_reply_on_the_same_side():
    ledger, _ = build_ledger(BUDGET)
    ruled = decide(BUDGET, ledger, NOW)
    assert ruled.category == "waiting_on_brand_reply" and ruled.ball_with == "brand"
    decision = decide(BUDGET, ledger, NOW, {"category": "waiting_on_brand_payment", "confidence": 0.95})
    assert decision.category == "waiting_on_brand_payment" and decision.ball_with == "brand"
    assert decision.blockers and all(item.owner == "brand" for item in decision.blockers)
    assert not decision.should_abstain


def test_a_specific_rule_category_on_the_same_side_stays():
    ledger, ruled = rules_only()
    assert ruled.category == "waiting_on_brand_legal"
    assert decide(CONTRACT, ledger, NOW, {"category": "waiting_on_brand_payment", "confidence": 0.95}) == ruled
