import io
import json
from dataclasses import replace
from pathlib import Path
from urllib.error import HTTPError

import pytest

from bic import analyze
from bic.arena import load_threads
from bic.court import decide
from bic.ledger import build_ledger
from bic.llm import LLMClient, analysis_prompt, valid_analysis
from bic.models import REFERENCE_NOW, Thread, timestamp

PROMPT = [{"role": "user", "content": "Return JSON."}]
RESPONSE = {"category": "waiting_on_brand_reply", "confidence": 0.8, "items": [], "fulfillments": []}
DATA = Path(__file__).resolve().parents[1] / "data"
NOW = timestamp(REFERENCE_NOW)


def configure(monkeypatch):
    monkeypatch.setenv("BIC_LLM_BASE_URL", "https://model.example/v1")
    monkeypatch.setenv("BIC_LLM_MODEL", "fixture-model")
    monkeypatch.setenv("BIC_LLM_KEY_ENV", "TEST_BIC_KEY")
    monkeypatch.setenv("TEST_BIC_KEY", "mock-value")
    monkeypatch.setenv("BIC_LLM_MIN_INTERVAL", "0")


def response(content):
    return io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())


def test_repair_and_offline_cache_replay(monkeypatch, tmp_path):
    configure(monkeypatch)
    calls = []

    def fake_http(request, *, timeout):
        assert timeout == 60
        assert request.full_url == "https://model.example/v1/chat/completions"
        assert request.get_header("Authorization") == "Bearer mock-value"
        calls.append(json.loads(request.data))
        return response("not JSON" if len(calls) == 1 else json.dumps(RESPONSE))

    monkeypatch.setattr("bic.llm.urlopen", fake_http)
    online = LLMClient(cache_dir=tmp_path)
    assert online.complete(PROMPT, valid_analysis) == RESPONSE
    assert online.last_status == "live"
    assert len(calls) == 2
    assert calls[1]["messages"][-2]["content"] == "not JSON"
    assert "Repair" in calls[1]["messages"][-1]["content"]
    (cache_file,) = tmp_path.glob("*.json")
    assert cache_file.stem == online.cache_key(PROMPT)
    assert "mock-value" not in cache_file.read_text(encoding="utf-8")
    monkeypatch.delenv("TEST_BIC_KEY")
    offline = LLMClient(offline=True, cache_dir=tmp_path)
    assert offline.complete(PROMPT, valid_analysis) == RESPONSE
    assert offline.last_status == "cache"
    assert len(calls) == 2


def test_rate_limit_stops_rest_of_run(monkeypatch, tmp_path):
    configure(monkeypatch)
    seen = []

    def limited(request, *, timeout):
        seen.append(request)
        raise HTTPError(request.full_url, 429, "Too Many Requests", {}, None)

    monkeypatch.setattr("bic.llm.urlopen", limited)
    client = LLMClient(cache_dir=tmp_path)
    assert client.complete(PROMPT, valid_analysis) is None
    assert client.rate_limited
    second = [{"role": "user", "content": "A new thread"}]
    assert client.complete(second, valid_analysis) is None
    assert client.last_status == "rate-limited"
    assert len(seen) == 1


def test_minimum_interval_and_only_one_repair(monkeypatch, tmp_path):
    configure(monkeypatch)
    monkeypatch.setenv("BIC_LLM_MIN_INTERVAL", "4")
    waits = []
    monkeypatch.setattr("bic.llm.time.sleep", waits.append)
    monkeypatch.setattr("bic.llm.time.monotonic", lambda: 10)
    monkeypatch.setattr("bic.llm.urlopen", lambda request, *, timeout: response("{}"))
    client = LLMClient(cache_dir=tmp_path)
    assert client.complete(PROMPT, valid_analysis) is None
    assert client.last_status == "invalid-json"
    assert waits == [4]
    assert not list(tmp_path.iterdir())


def test_low_confidence_health_disagreement_keeps_rule_assignment(monkeypatch, tmp_path):
    configure(monkeypatch)
    suggestion = {**RESPONSE, "category": "not_stalled", "confidence": 0.5}
    monkeypatch.setattr("bic.llm.urlopen", lambda request, *, timeout: response(json.dumps(suggestion)))
    thread = Thread.from_dict({"messages": [
        {"from_role": "manager", "to_role": "brand", "sent_at": "2026-12-01",
         "body": "Could you confirm the shoot date by Friday?"}
    ]})
    answer = analyze(thread, client=LLMClient(cache_dir=tmp_path))
    assert answer["category"] == "waiting_on_brand_reply"
    assert not answer["should_abstain"] and answer["ball_with"] == "brand"
    assert answer["model_category"] == "not_stalled"


@pytest.fixture(scope="module")
def dev_threads():
    return {thread.id: thread for thread in load_threads(DATA / "threads.jsonl")}


@pytest.fixture
def cached_model(monkeypatch, tmp_path):
    monkeypatch.setenv("BIC_LLM_MODEL", "gemini-3.1-flash-lite")
    return LLMClient(offline=True, cache_dir=tmp_path)


@pytest.mark.parametrize(("thread_id", "category", "ball", "abstain"), [
    pytest.param("T009", "waiting_on_brand_payment", "brand", True, id="competing-rule-actions"),
    pytest.param("T014", "waiting_on_brand_brief", "brand", False, id="calendar-note-is-not-a-blocker"),
    pytest.param("T019", "waiting_on_brand_reply", "none", True, id="stall-without-an-assignee"),
    pytest.param("T025", "waiting_on_creator_reply", "creator", False, id="availability-is-not-a-promise"),
    pytest.param("T029", "terms_dispute", "brand", False, id="explicit-dispute-keeps-category"),
    pytest.param("T031", "terms_dispute", "none", True, id="positions-without-a-next-action"),
    pytest.param("T034", "not_stalled", "none", False, id="recent-with-a-future-deadline"),
    pytest.param("T040", "walk_away", "none", False, id="deal-ending-signal-takes-priority"),
])
def test_cached_merge_replays_evidence_precedence(dev_threads, cached_model, thread_id, category, ball, abstain):
    answer = analyze(dev_threads[thread_id], client=cached_model)
    assert answer["source"] == "cache"
    assert answer["category"] == category
    assert answer["ball_with"] == ball and answer["should_abstain"] == abstain


def test_cached_model_recovers_commitment_missing_from_rules(dev_threads, cached_model):
    thread = dev_threads["T010"]
    assert analyze(thread)["should_abstain"]
    answer = analyze(thread, client=cached_model)
    assert answer["source"] == "cache"
    assert answer["category"] == "waiting_on_brand_payment"
    assert answer["ball_with"] == "brand" and not answer["should_abstain"]
    (action,) = answer["open_items"]
    assert action["receipt"]["source"] == "llm"
    assert action["receipt"]["quote"] in answer["nudge"]["text"]
    assert answer["verification"]["accepted"] == answer["verification"]["checked"]


def test_nudge_uses_the_oldest_action_and_ignores_model_status_notes(dev_threads, cached_model):
    answer = analyze(dev_threads["T022"], client=cached_model)
    assert answer["source"] == "cache"
    (selected,) = answer["open_items"]
    assert selected["receipt"]["source"] == "rules"
    assert selected["receipt"]["quote"] in answer["nudge"]["text"]


def test_manager_keeps_ball_for_creator_side_follow_up(dev_threads, cached_model):
    thread = dev_threads["T027"]
    for client in (None, cached_model):
        answer = analyze(thread, client=client)
        assert answer["category"] == "waiting_on_creator_reply"
        assert answer["ball_with"] == "manager" and not answer["should_abstain"]
        assert answer["nudge"]["recipient"] == "manager"
    assert answer["source"] == "cache"


@pytest.mark.parametrize(("confidence", "category", "abstain"), [
    (0.79, "waiting_on_creator_reply", False),
    (0.80, "waiting_on_creator_reply", True),
    (0.95, "waiting_on_brand_reply", False),
    (1.00, "walk_away", False),
])
def test_competing_model_action_needs_confidence_and_category_support(dev_threads, confidence, category, abstain):
    thread = dev_threads["T017"]
    (brand, creator), _ = build_ledger(thread)
    model_request = replace(creator, receipt=replace(creator.receipt, source="llm"))
    decision = decide(thread, [brand, model_request], NOW, {"confidence": confidence, "category": category})
    assert decision.category == "waiting_on_brand_reply"
    assert decision.should_abstain == abstain
    assert decision.ball_with == "brand"
    assert decision.blockers == ((brand, model_request) if abstain else (brand,))


def test_model_cannot_reopen_a_completed_handoff_with_its_delivery_quote(dev_threads, cached_model):
    thread = dev_threads["T033"]
    proposal = cached_model.complete(analysis_prompt(thread, NOW.isoformat()), valid_analysis)
    assert cached_model.last_status == "cache"
    ledger, _ = build_ledger(thread, proposal["items"], proposal["fulfillments"])
    (handoff,) = ledger
    assert handoff.fulfillment is not None

    decision = decide(thread, ledger, NOW, {**proposal, "category": "waiting_on_creator_content"})
    assert decision.category == "not_stalled"
    assert decision.ball_with == "none" and not decision.should_abstain


def test_model_can_anchor_an_explicit_dispute_to_a_verified_terms_request(dev_threads):
    thread = dev_threads["T029"]
    (request,), _ = build_ledger(thread)
    model_request = replace(request, receipt=replace(request.receipt, source="llm"))
    decision = decide(thread, [model_request], NOW, {"category": "terms_dispute", "confidence": 0.95})
    assert decision.category == "terms_dispute"
    assert decision.ball_with == "brand" and not decision.should_abstain


def test_offline_replay_outside_the_checkout(monkeypatch, tmp_path, dev_threads):
    monkeypatch.chdir(tmp_path)
    answer = analyze(dev_threads["T010"], client=LLMClient(offline=True))
    assert answer["source"] == "cache"


def test_offline_replay_handles_non_string_model_topic(tmp_path):
    quote = "We'll reply tomorrow."
    thread = Thread.from_dict({"messages": [
        {"from_role": "brand", "sent_at": "2026-12-01", "body": quote},
    ]})
    client = LLMClient(offline=True, cache_dir=tmp_path)
    prompt = analysis_prompt(thread, NOW.isoformat())
    response = {**RESPONSE, "items": [
        {"message_index": 0, "quote": quote, "kind": "commitment", "topic": ["reply"]},
    ]}
    client.write_cache(tmp_path / f"{client.cache_key(prompt)}.json", response)
    answer = analyze(thread, client=client)
    assert answer["source"] == "cache"
    assert answer["ledger"] == analyze(thread)["ledger"]
