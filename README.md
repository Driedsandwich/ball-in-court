# Ball in Court

**OVO Hack 48 · Track 3 · Rescue the stalled deal** · [Demo video (2.5 min)](https://youtu.be/wn8RUwtYluc)

Creator–brand deals rarely die in one email. They stall quietly: a contract waits on legal, a draft never arrives, a usage question goes unanswered, a purchase order was promised "by Friday". Ball in Court reads a deal thread and helps a talent manager answer three questions, showing the quotes behind the open items it finds:

1. **Why it stalled.** One of nine categories: waiting on the brand's legal team, payment, brief or reply; waiting on the creator's content or reply; a terms dispute; not stalled (recent activity and no missed deadline; it is also the answer when no open item it can act on, dispute or waiting phrase is found, even after a long silence); or walk away (a deal-ending signal).
2. **Who holds the ball.** The brand, the creator, or the manager: whoever owes the earliest promise or request in the thread that is still open. Every open item it finds is listed with who owes it, to whom, its due date and the exact quote.
3. **The one message that moves it.** A short follow-up to whoever holds the ball. It names the open item with its quote, the date it was written and its due date, if it has one. It is copy-only and never sent automatically.

It sends a thread to human review when it detects open items owed by different sides that block each other, or a blocker with no verified item or no clear recipient. The review shows the reason and the open items it found.

Every quote, from the rules or from the model, is a receipt: it must appear in the thread word for word, or it is dropped.

## Run it in 3 commands (no API key needed)

Python 3.11 or later, standard library only:

```sh
python3 -m bic arena --offline --threads data/holdout3_threads.jsonl --gold data/holdout3_gold.jsonl --output arena/holdout_answers.json
python3 -m bic eval --offline --threads data/holdout3_threads.jsonl --gold data/holdout3_gold.jsonl --answers arena/holdout_answers.json --output arena/holdout_eval_report.md
python3 -m bic serve --offline
```

Then open `http://127.0.0.1:8000`. The model's answers are cached in `cache/llm/`, so these commands replay the exact model run without a key. The dashboard shows the 40 dev threads; add `--threads data/holdout3_threads.jsonl` to `serve` to see the held-out set. The left column lists stalled deals by days silent. Open one to see the thread with its promise ledger highlighted, the "Ball is with" badge, and the editable follow-up. **Paste a thread** analyzes your own text; offline, a pasted thread has no cached model answer, so the rules alone decide. Days silent and missed deadlines are counted from a fixed reference date, 2026-12-19 (shown at the top of the dashboard), not from today. To judge a thread as of another day, start `serve` with `--now` and an ISO 8601 date, for example `--now 2027-01-15`; the cached model answers belong to the default date, so with `--offline` the sample threads then use the rules alone too.

For the 40-thread dev set, run `python3 -m bic arena --offline` and then `python3 -m bic eval --offline` with no other options. They write `arena/answers.json` and `arena/eval_report.md`. To run on the rules alone, set `BIC_LLM_MODEL=rules-only`.

## How it works

- **Promise ledger** (`bic/ledger.py`). Each message is parsed for commitments ("We'll send the contract by Friday") and requests ("Can you confirm the usage window?"). Each item records who owes it, to whom, its due date, and the exact quote. A later message can fulfil it, and that fulfilment also needs a quote.
- **Receipts** (`bic/verify.py`). Every quote must appear in the thread word for word. If the model gives the wrong character position but the quote appears exactly once in the message, the position is corrected. A quote that is missing, or that repeats so its place is unclear, is dropped, with the reason recorded.
- **Ball in court** (`bic/court.py`). The rules find the earliest open item that is backed by a verified quote, and whoever owes it holds the ball. A second step lets the model's category win when the model is confident (0.90 or higher) and a verified open item backs the side that category names. It replaces a generic "waiting on a reply" category, or moves the ball to that side. The model cannot cross four guards:
  - an explicit dispute found by the rules stays a dispute;
  - recent activity with no passed deadline stays "not stalled";
  - the model alone never marks a deal as walk-away;
  - a specific rules category for the same side (brand legal, brand payment, brand brief, creator content) stays.
- **Model** (`bic/llm.py`). Gemini (`gemini-3.1-flash-lite`, free tier) runs through its OpenAI-compatible endpoint. It proposes ledger items with verbatim quotes and a category with a confidence. Answers are cached on disk, keyed by a hash of the model and prompt.
- **Nudge** (`bic/nudge.py`). Deterministic templates per category, addressed to the party holding the ball.
- **Interfaces.** A local web dashboard (`bic/server.py`, `ui/index.html`), a batch run called the arena that writes answers for every thread, an evaluator that scores them against reference answers (`data/*gold.jsonl`), and an MCP (Model Context Protocol) server (`python3 -m bic mcp --offline`) with three tools: `build_ledger`, `who_has_the_ball` and `draft_nudge`. Other AI agents can call those tools.

## Results

All threads are synthetic. All columns are for the final code with the cached Gemini run. Dev, Tune 1 and Tune 2 were used to make changes, so their numbers are optimistic. The held-out column shows results on synthetic threads that were not used for tuning. How each set was used is explained below the table. "Expected" means the reference answer for each thread. For the three 20-thread sets, Claude Sonnet wrote the threads and the reference answers together (see `data/HOLDOUT*_LABELING.md`).

| | Dev (40) | Tune 1 (20) | Tune 2 (20) | **Held-out (20)** |
| --- | ---: | ---: | ---: | ---: |
| Stall category correct | 40/40 | 19/20 | 14/20 | **15/20** |
| Ball holder matches the expected answer | 38/40 | 20/20 | 15/20 | **16/20** |
| Sent to human review | 4/40 | 3/20 | 5/20 | 3/20 |
| Of those, correctly sent | 4/4 | 3/3 | 3/5 | 2/3 |
| Expected review threads that were sent | 4/4 | 3/3 | 3/3 | 2/3 |
| Expected open items found | 33/33 | 23/23 | 14/19 | 15/18 |
| Proposed quotes found word for word | 145/146 | 160/161 | 127/127 | 133/133 |

On the held-out set, the rules alone get 12/20 categories and 15/20 ball holders (`arena/baseline_rules_only/`). Proposed quotes, from the rules or the model, that are not found word for word are dropped and never shown.

How the sets were used:

- **Dev (40, `data/threads.jsonl`).** OpenAI Codex wrote these threads with the code. They are template-like, so the dev numbers are optimistic.
- **Tune 1 (20, `data/holdout_threads.jsonl`).** Claude Sonnet wrote these separately, without seeing the code. They were first scored as a held-out set: 10/20 categories and 15/20 ball holders. Their misses were then used to tune the rules (now 19/20).
- **Tune 2 (20, `data/holdout2_threads.jsonl`).** A fresh set, also by Claude Sonnet, first scored after that tuning: 9/20 categories, so the rules had fit the threads they were tuned on. The model's category by itself was right on 16/20, which led to the model-category step above (now 14/20).
- **Held-out (20, `data/holdout3_threads.jsonl`).** A third fresh set, written by Claude Sonnet after the code was frozen and scored once with that code. After that score, a date-reading bug (a weekday followed by a written date) and a punctuation bug (a doubled period in the follow-up) were fixed; see `DECISIONS.md`. All four sets were scored again, and no number changed.

The full reports, with a confusion matrix and every miss, are in `arena/eval_report.md`, `arena/tune1_eval_report.md`, `arena/tune2_eval_report.md` and `arena/holdout_eval_report.md`. How each set was labeled is in `data/HOLDOUT*_LABELING.md`.

## Model settings

To call the model live, set `BIC_LLM_BASE_URL` (for example `https://generativelanguage.googleapis.com/v1beta/openai`), `BIC_LLM_MODEL`, and `BIC_LLM_KEY_ENV`, the **name** of the environment variable that holds the key. Then omit `--offline`. `BIC_LLM_MIN_INTERVAL` sets the seconds between calls (default 4). After an HTTP 429, the run stops calling the model and uses the rules. In live mode the model provider receives the thread text, so use fictional material for demos.

## Demo video

`video/make_video.py` records the demo by driving the running app with Playwright at 1280×800. It adds a synthesized voice (macOS `say`) and joins the clips with ffmpeg. The scenes and narration are in `video/scenes.json`, and the title and results pages are in `video/slides.html`. Start the app first with `python3 -m bic serve --offline --port 8540 --threads data/holdout3_threads.jsonl`.

## Tests

Install pytest first (`python3 -m pip install 'pytest>=7'`). Then `python3 -m pytest` runs 64 tests with no network.

## How this was built

- The project was built during the hackathon with AI agents.
  - OpenAI Codex (GPT-6.2 Sol) wrote most of the code and the 40-thread dev set.
  - Claude Code wrote the spec and the evaluation protocol, reviewed and merged the changes, and wrote the model-category step and its tests.
  - Claude Sonnet wrote the three 20-thread sets used for tuning and the held-out score, without seeing the code.
  - In the product, Gemini reads the threads.
- `DECISIONS.md` lists each design change with its reason.
- No code was reused from earlier projects.

MIT License.
