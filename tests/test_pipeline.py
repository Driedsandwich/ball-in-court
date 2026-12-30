from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from bic import analyze
from bic.arena import load_gold, load_threads
from bic.court import decide
from bic.ledger import build_ledger, due_date
from bic.llm import LLMClient
from bic.models import CATEGORIES, REFERENCE_NOW, Receipt, Thread, Verification, timestamp
from bic.verify import verify_receipt

DATA = Path(__file__).resolve().parents[1] / "data"


def thread_with(*messages):
    return Thread.from_dict({"messages": [
        {"from_role": role, "sent_at": f"2026-12-{index + 1:02}T13:00:00Z", "body": text,
         **({"to_role": recipient[0]} if recipient else {})}
        for index, (role, text, *recipient) in enumerate(messages)
    ]})


def test_gold_spans_and_category_coverage():
    threads = load_threads(DATA / "threads.jsonl")
    gold = load_gold(DATA / "gold.jsonl", threads)
    counts = Counter(row["category"] for row in gold.values())
    assert len(threads) == 40
    assert all(3 <= len(thread.messages) <= 9 for thread in threads)
    assert all(counts[category] >= 3 for category in CATEGORIES)
    assert any(len(row["open_items"]) > 1 and row["should_abstain"] for row in gold.values())


def test_sample_labels_and_replay(tmp_path):
    threads = load_threads(DATA / "sample_threads.jsonl")
    gold = load_gold(DATA / "sample_gold.jsonl", threads)
    client = LLMClient(offline=True, cache_dir=tmp_path)
    first = None
    for thread in threads:
        result = analyze(thread, client=client)
        first = first or result
        for key in ("category", "should_abstain"):
            assert result[key] == gold[thread.id][key], thread.id
        if result["should_abstain"]:
            assert result["ball_with"] == result["open_items"][0]["owner"]
        else:
            assert result["ball_with"] == gold[thread.id]["ball_with"], thread.id
        for quote in gold[thread.id]["open_items"]:
            assert any(quote in item["receipt"]["quote"] for item in result["open_items"])
    assert len(threads) == 8
    assert first["source"] == "fixture"
    assert first["verification"]["repaired"] == 1
    healthy = next(thread for thread in threads if thread.id == "S007")
    assert analyze(healthy, now="2026-12-24T00:00:00Z")["category"] == "waiting_on_brand_reply"


def test_forward_filter_unicode_offsets_and_fulfillment():
    thread = thread_with(
        ("manager", "The invoice is in the folder."),
        ("brand", "📌 Finance moved this to our queue.\nWe will issue the PO by Friday.\n-------- Forwarded message --------\nIssued the PO."),
        ("brand", "> Issued the PO.\nThe invoice was received."),
        ("brand", "Issued the PO."),
    )
    (item,), audit = build_ledger(thread)
    body = thread.messages[1].body
    assert item.receipt.start == len("📌 Finance moved this to our queue.\n")
    assert body[item.receipt.start:item.receipt.end] == item.receipt.quote
    assert item.due_date == date(2026, 12, 4)
    assert item.fulfillment.message_index == 3
    assert item.fulfillment.quote == "Issued the PO."
    assert audit.checked == audit.accepted


def test_request_not_closed_by_unrelated_delivery():
    thread = thread_with(
        ("manager", "Can you confirm the launch date?", "brand"),
        ("brand", "Attached is a spreadsheet."),
    )
    (item,), _ = build_ledger(thread)
    assert item.fulfillment is None
    later = thread_with(
        ("manager", "Can you confirm the launch date?", "brand"),
        ("brand", "Yes, the launch is Tuesday."),
    )
    (item,), _ = build_ledger(later)
    assert item.fulfillment.quote == "Yes, the launch is Tuesday."


def test_signature_and_invoice_are_distinct_from_approval_and_purchase_order():
    thread = thread_with(
        ("manager", "Could you send the signed contract? Also, the invoice is ready."),
        ("brand", "Approved the contract. Received the invoice."),
        ("brand", "We will issue the PO by Friday."),
        ("brand", "Issued the invoice."),
    )
    ledger, _ = build_ledger(thread)
    assert len(ledger) == 2
    assert all(not item.fulfillment for item in ledger)


def test_duplicate_quote_needs_disambiguating_offsets():
    thread = thread_with(("manager", "Please confirm. Please confirm."))
    audit = Verification()
    quote = Receipt(0, "Please confirm.", -1, -1, "llm")
    assert verify_receipt(thread, quote, audit) is None
    assert "repeats" in audit.dropped[0]["reason"]
    exact = Receipt(0, "Please confirm.", 16, 31, "llm")
    assert verify_receipt(thread, exact, audit) == exact


def test_verifies_before_model_items_affect_ownership():
    thread = thread_with(
        ("manager", "Could you confirm the shoot date?", "creator"),
        ("brand", "Received a calendar placeholder.\n> I will send the contract."),
        ("creator", "Everyone is travelling."),
    )
    ledger, audit = build_ledger(thread, [{
        "kind": "commitment", "message_index": 1, "quote": "I will send the contract.", "start": 0, "end": 40,
        "fulfillment": {"message_index": 2, "quote": "Imaginary fulfillment"},
    }])
    assert [item.owner for item in ledger] == ["creator"]
    assert audit.checked - audit.accepted == 2
    assert len(audit.dropped) == 2


def test_oldest_verified_item_wins_and_nudge_keeps_receipt():
    thread = thread_with(
        ("manager", "Could you confirm the launch slot by Friday?", "brand"),
        ("manager", "Could you share the brief by Monday?", "brand"),
        ("brand", "The docket is reserved."),
    )
    answer = analyze(thread)
    assert answer["category"] == "waiting_on_brand_reply"
    assert answer["ball_with"] == "brand"
    assert answer["nudge"]["recipient"] == "brand"
    assert "Could you confirm the launch slot by Friday?" in answer["nudge"]["text"]
    assert "2026-12-01" in answer["nudge"]["text"] and "2026-12-04" in answer["nudge"]["text"]
    assert len(answer["nudge"]["text"].split()) <= 110


def test_two_owners_route_to_review_with_both_receipts():
    thread = thread_with(
        ("manager", "Please send the contract.", "brand"),
        ("manager", "Please send the draft.", "creator"),
        ("brand", "Still in discussion."),
    )
    answer = analyze(thread)
    assert answer["ball_with"] == "brand" and answer["should_abstain"]
    assert "Two blockers" in answer["reason"]
    assert answer["nudge"]["kind"] == "internal"
    assert all(item["receipt"]["quote"] in answer["nudge"]["text"] for item in answer["open_items"])


@pytest.mark.parametrize(("role", "quote", "category"), [
    ("creator", "Could you approve the storyboard?", "waiting_on_creator_reply"),
    ("creator", "Please provide the signed release form.", "waiting_on_creator_reply"),
    ("creator", "Please upload the script outline.", "waiting_on_creator_content"),
    ("brand", "Could you send the promo code and shot list?", "waiting_on_brand_brief"),
])
def test_action_and_artifact_determine_category(role, quote, category):
    answer = analyze(thread_with(("manager", quote, role)))
    assert answer["category"] == category and answer["ball_with"] == role


def test_numbered_partial_delivery_and_reschedule_preserve_original_priority():
    video = "I'll upload both by Monday."
    messages = (
        ("creator", "I'll upload videos 1, 2 and 3 by Friday.", "brand"),
        ("brand", "We'll share the shot list tomorrow.", "creator"),
        ("creator", "Video 1 attached.", "brand"),
        ("brand", "We're missing videos 2 and 3.", "creator"),
        ("creator", video, "brand"),
        ("creator", "Video 2 uploaded.", "brand"),
    )
    answer = analyze(thread_with(*messages))
    first, second = answer["open_items"]
    assert first["receipt"]["quote"] == video
    assert first["due_date"] == "2026-12-07" and second["owner"] == "brand"
    assert answer["ball_with"] == "creator" and answer["should_abstain"]
    assert answer["nudge"]["kind"] == "internal"

    answer = analyze(thread_with(*messages, ("creator", "Video 3 uploaded.", "brand")))
    assert [item["owner"] for item in answer["open_items"]] == ["brand"]
    assert answer["ball_with"] == "brand" and not answer["should_abstain"]


def test_chasers_and_vague_promises_have_different_effects():
    thread = thread_with(
        ("manager", "Would you share the quarterly budget?", "brand"),
        ("brand", "We're comparing proposals and will get back to you.", "manager"),
        ("manager", "Any word on the quarterly budget?", "brand"),
    )
    ask, interim = analyze(thread)["open_items"]
    assert ask["receipt"]["quote"] == "Would you share the quarterly budget?"
    assert interim["kind"] == "commitment"
    assert "will get back to you" in interim["receipt"]["quote"]


def test_finance_follow_up_does_not_replace_payment_commitment():
    answer = analyze(thread_with(
        ("brand", "We'll release the deposit on Friday.", "creator"),
        ("creator", "The deposit hasn't arrived. Can you confirm when it will arrive?", "brand"),
        ("brand", "Let me verify with accounting and get back to you.", "creator"),
    ))
    definite, interim = answer["open_items"]
    assert definite["due_date"] == "2026-12-04"
    assert interim["topic"] == "payment"
    assert answer["category"] == "waiting_on_brand_payment"


def test_attachment_and_imperative_are_separate_evidence():
    thread = thread_with(
        ("manager", "Would you send the agreement?", "brand"),
        ("brand", "Agreement attached, please sign and return.", "manager"),
        ("manager", "Signed and attached.", "brand"),
    )
    first, second = analyze(thread)["ledger"]
    assert first["fulfillment"]["quote"] == "Agreement attached"
    assert second["receipt"]["quote"] == "please sign and return."
    assert second["fulfillment"]["quote"] == "Signed and attached."


def test_tracking_awaits_shipment_and_reactivates_after_shipping():
    messages = (
        ("brand", "We'll ship the product kit by Friday.", "creator"),
        ("creator", "Please send the tracking number once the kit ships.", "brand"),
    )
    (shipping,) = analyze(thread_with(*messages))["open_items"]
    assert "ship the product kit" in shipping["receipt"]["quote"]
    (tracking,) = analyze(thread_with(*messages, ("brand", "The product kit shipped today.", "creator")))["open_items"]
    assert "tracking number" in tracking["receipt"]["quote"]


def test_delivering_one_parcel_leaves_other_work_open():
    answer = analyze(thread_with(
        ("brand", "We'll ship the camera kit tomorrow.", "creator"),
        ("brand", "We'll ship the fabric swatches by Friday.", "creator"),
        ("brand", "The camera kit shipped today.", "creator"),
        ("creator", "Please send the tracking number once the camera kit ships.", "brand"),
    ))
    assert [item["receipt"]["quote"] for item in answer["open_items"]] == [
        "We'll ship the fabric swatches by Friday.",
        "Please send the tracking number once the camera kit ships.",
    ]


def test_partial_request_is_not_replaced_by_promise_covering_only_one_artifact():
    answer = analyze(thread_with(
        ("brand", "Could you send the shipping address and your tax form?", "creator"),
        ("creator", "I'll provide the shipping address on Monday.", "brand"),
    ))
    assert len(answer["open_items"]) == 2
    answer = analyze(thread_with(
        ("brand", "Could you send the shipping address and your tax form?", "creator"),
        ("creator", "Shipping address is in the profile.", "brand"),
    ))
    assert len(answer["open_items"]) == 1


def test_payment_prerequisite_is_distinct_from_a_terms_counter():
    payment = analyze(thread_with(
        ("brand", "Please provide your tax form.", "creator"),
        ("brand", "We cannot process the fee until we receive that form.", "creator"),
    ))
    assert payment["category"] == "waiting_on_creator_reply"
    negotiation = analyze(thread_with(
        ("brand", "We require paid media for 8 weeks, not 2. Can you confirm the creator accepts?", "manager"),
        ("manager", "Not yet. I'll discuss it internally and send our counter on paid media next week.", "brand"),
    ))
    assert negotiation["category"] == "terms_dispute" and negotiation["ball_with"] == "manager"
    (counter,) = negotiation["open_items"]
    assert "send our counter" in counter["receipt"]["quote"]


@pytest.mark.parametrize(("intro", "sender", "opened"), [
    ("Forwarding finance's update.", "Billing Desk (Finance)", True),
    ("Forwarding finance's update.", "Outside Counsel", False),
    ("Old thread for reference.", "Billing Desk (Finance)", False),
])
def test_forwarded_promise_needs_attribution_and_uses_internal_date(intro, sender, opened):
    quote = "We'll issue the remittance early next week."
    thread = Thread.from_dict({"messages": [
        {"from_role": "manager", "sent_at": "2026-12-01", "body": "Thanks for the call."},
        {"from_role": "brand", "sent_at": "2026-12-08", "body":
         f"{intro}\n\n---------- Forwarded message ----------\nFrom: {sender}\n"
         f"Date: Wed, Dec 2\nSubject: Transfer\n\n{quote}\n> We sent the remittance."},
    ]})
    answer = analyze(thread)
    if opened:
        (promise,) = answer["open_items"]
        evidence = promise["receipt"]
        assert evidence["quote"] == quote and promise["due_date"] == "2026-12-07"
        assert thread.messages[1].body[evidence["start"]:evidence["end"]] == quote
    else:
        assert answer["open_items"] == []


def test_upfront_fee_or_overpayment_clears_open_actions():
    for demand in ("First you must pay a $75 activation fee, refundable after the shoot.",
                   "We'll send a cheque and you wire back the extra $200."):
        answer = analyze(thread_with(("brand", f"I'll send the brief. {demand}", "creator")))
        assert answer["category"] == "walk_away"
        assert answer["ball_with"] == "none" and answer["open_items"] == []


@pytest.mark.parametrize(("brand_body", "category"), [
    ("Thanks for the offer. We are unable to proceed at that price.", "walk_away"),
    ("No, the invoice remains in the queue.", "waiting_on_brand_payment"),
])
def test_only_a_deal_refusal_starts_the_brand_silence_clock(brand_body, category):
    thread = Thread.from_dict({"messages": [
        {"from_role": "brand", "sent_at": "2026-10-01", "body": "I'll pay the deposit tomorrow."},
        {"from_role": "brand", "sent_at": "2026-10-02", "body": brand_body},
        {"from_role": "creator", "sent_at": "2026-11-12", "body": "Following up from last month."},
    ]})
    assert analyze(thread)["category"] == category


def test_model_receipt_cannot_remove_negation_or_displace_a_rule():
    thread = thread_with(
        ("manager", "Could you send the storyboard?", "creator"),
        ("creator", "We haven't uploaded the storyboard. It is in our queue.", "manager"),
        ("brand", "Accounting is aiming to issue the PO by Tuesday.", "manager"),
    )
    ledger, audit = build_ledger(thread, [
        {"kind": "commitment", "message_index": 1, "quote": "It is in our queue."},
        {"kind": "commitment", "message_index": 2, "quote": thread.messages[2].body},
    ], [{"message_index": 1, "quote": "uploaded the storyboard"}])
    request, proposal = ledger
    assert not request.fulfillment and audit.checked == audit.accepted
    assert proposal.receipt.source == "llm"
    model = {"category": "waiting_on_brand_payment", "confidence": 0.95}
    decision = decide(thread, ledger, timestamp(REFERENCE_NOW), model)
    assert decision.category == "waiting_on_creator_content" and decision.ball_with == "creator"
    assert decision.should_abstain
    decision = decide(thread, ledger, timestamp(REFERENCE_NOW), {**model, "confidence": 0.79})
    assert not decision.should_abstain


@pytest.mark.parametrize(("text", "expected"), [
    ("I'll send the brief by Friday.", date(2026, 12, 4)),
    ("I'll send the brief by next Tuesday.", date(2026, 12, 8)),
    ("I'll send the brief by Dec 10.", date(2026, 12, 10)),
    ("I'll send the brief by 2027-01-02.", date(2027, 1, 2)),
    ("I'll send the brief in 2 days.", date(2026, 12, 3)),
    ("I'll send the brief tomorrow.", date(2026, 12, 2)),
    ("I'll send the brief by the holiday.", None),
])
def test_due_date(text, expected):
    assert due_date(text, timestamp("2026-12-01T09:00:00Z")) == expected


def test_windows_email_signature_does_not_fulfill_a_request():
    request = ("manager", "Please send the contract.", "brand")
    signature = ("brand", "Still with legal.\r\n-- \r\nContract attached.", "manager")
    (waiting,) = analyze(thread_with(request, signature))["open_items"]
    assert waiting["receipt"]["quote"] == request[1]


def test_abbreviated_month_preserves_due_date_and_receipt():
    quote = "We'll send the contract by Monday, Jan. 15."
    answer = analyze(thread_with(("brand", quote, "manager")), now="2027-01-01")
    (item,) = answer["open_items"]
    assert item["due_date"] == "2027-01-15"
    assert item["receipt"]["quote"] == quote


def test_undated_promise_preserves_the_request_deadline():
    request = ("manager", "Please send the contract by December 2.", "brand")
    promise = ("brand", "I'll send the contract.", "manager")
    answer = analyze(thread_with(request, promise), now="2026-12-03")
    assert answer["ball_with"] == "brand"
    assert answer["open_items"][0]["due_date"] == "2026-12-02"


def test_negated_closure_keeps_the_follow_up():
    promise = ("brand", "I'll send the contract.", "manager")
    reply = ("manager", "Please do not close this out.", "brand")
    answer = analyze(thread_with(promise, reply))
    assert answer["ball_with"] == "brand"
    assert answer["nudge"]["kind"] == "follow_up"
