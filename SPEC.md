# Ball in Court — build spec (OVO Hack 48, Track 3 "Rescue the stalled deal")

## Problem
Creator-brand deals rarely die in one email. They stall quietly: a contract waits on legal, a creator never sent the
draft, a brand never answered the usage-rights question, a PO was promised "by Friday". A talent manager needs to know,
for each stalled thread: is it really stalled, why, who holds the ball right now, and what single message would move it.

## What makes this different (visible in code, UI and README)
1. **Promise ledger.** Every message is parsed into commitments ("I'll send the contract by Friday") and requests
   ("can you confirm usage rights?"), each with the exact quote and character offsets, who made it, to whom, and a due date if stated.
   A commitment is *open* until a later message fulfils it (also with a quote). Quotes must be verbatim substrings or they are dropped.
2. **Ball in court.** The party holding the ball is the owner of the oldest open commitment or the recipient of the oldest
   unanswered request — computed deterministically from the ledger, not guessed by the model.
3. **Abstain.** If two open items point at different parties, or the thread is ambiguous, say "two blockers" and route to a human with both.
4. **One targeted nudge.** The draft follow-up names the exact open item with its quote and date, addressed to whoever holds the ball
   (brand nudge, creator nudge, or internal note to the manager). Max ~110 words. Never auto-send.
5. **Honest evaluation** against gold labels written independently, with a table of every miss.

## Stall categories (exact strings)
`waiting_on_brand_legal`, `waiting_on_brand_payment`, `waiting_on_brand_brief`, `waiting_on_brand_reply`,
`waiting_on_creator_content`, `waiting_on_creator_reply`, `terms_dispute` (usage rights / exclusivity / fee disagreement),
`not_stalled` (healthy or recently active), `walk_away` (scam, bad terms, brand ghosted > 45 days after a "no").

## Pipeline
1. `ledger.py` — deterministic extraction of commitments/requests/fulfilments with regex + cue phrases
   ("I'll", "we will", "by Friday", "can you", "could you confirm", "attached", "sent", "here is"), dates relative to message time.
2. `llm.py` — optional LLM layer on an OpenAI-compatible chat completions endpoint configured by env vars
   `BIC_LLM_BASE_URL`, `BIC_LLM_MODEL`, `BIC_LLM_KEY_ENV` (name of the env var that holds the key; read from env only, never log).
   Asks for JSON ledger items with verbatim quotes, stall category, confidence. stdlib `urllib`, 60 s timeout, one JSON-repair retry,
   min interval `BIC_LLM_MIN_INTERVAL` (default 4 s), on HTTP 429 stop calling the LLM for the rest of the run and fall back.
   Disk cache under `cache/llm/` (sha256 of model+prompt), committed, so it runs with no key (`--offline`).
3. `verify.py` — receipt check of every quote/offset (repair offsets if the quote is found verbatim, else drop and record why).
4. `court.py` — ball-in-court from the verified ledger; days silent; abstain rules (LLM confidence < 0.6, conflicting owners, LLM and rules disagree on not_stalled vs stalled).
5. `nudge.py` — deterministic templates per category; optional LLM polish keeping the same quoted item.
6. `arena.py` → `arena/answers.json`; `evaluate.py` → `arena/eval_report.md` (category accuracy, ball-in-court accuracy,
   abstain rate and precision, ledger item recall vs gold, receipt verification rate, confusion matrix, every miss with reason).
7. `server.py` (stdlib http.server) + `ui/index.html` (one file, inline CSS/JS, no CDN): left = pipeline of stalled deals sorted by
   days silent and value; middle = thread with ledger quotes highlighted (open = amber, fulfilled = green, request = blue) and a
   timeline; right = "Ball is with: <party>" badge, the open item, and the editable nudge with "Copy". A "paste a thread" box.
   Light theme, high contrast, not default-looking, no cream/ivory backgrounds, 1280×800.
8. `mcp_server.py` — minimal MCP server over stdio (hand-written JSON-RPC 2.0) with tools `build_ledger`, `who_has_the_ball`, `draft_nudge`.

## Data
`data/threads.jsonl`: `{"id": "T001", "creator": "...", "brand": "...", "deal_value_usd": 2500, "messages": [{"from_role": "brand|creator|manager", "from_name": "...", "sent_at": "2026-11-20T15:00:00Z", "body": "..."}]}`
`data/gold.jsonl`: `{"id": "T001", "category": "...", "ball_with": "brand|creator|manager|none", "should_abstain": bool, "open_items": ["short verbatim quote", ...], "note": "..."}`
Reference "now" for days-silent = 2026-12-19T00:00:00Z (configurable). All people, brands, domains fictional (.example).

## Engineering rules
Python 3.11+, stdlib only at runtime, pytest tests without network. `python -m bic arena|eval|serve|mcp` (package name `bic`).
README "Run it in 3 commands", DECISIONS.md. No real personal data, emails or phone numbers.
