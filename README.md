# Ball in Court

**OVO Hack 48 · Track 3 · Rescue the stalled deal** · [Demo video (2.5 min)](https://youtu.be/wn8RUwtYluc)

Creator–brand deals rarely die in one email. They stall quietly: a contract waits on legal, a draft never arrives, a usage question goes unanswered, a PO was promised "by Friday". Ball in Court reads a stalled thread and tells a talent manager three things, each backed by a quote from the thread:

1. **Why it stalled.** One of nine categories, such as waiting on the brand's legal team, waiting on the creator's content, or a terms dispute.
2. **Who holds the ball.** The brand, the creator, or the manager, taken from the oldest promise or request that is still open.
3. **The one message that moves it.** A short follow-up that names that open item, with its quote and date, addressed to whoever holds the ball. It is copy-only and never sent automatically.

When two open items point at different people, or the evidence is thin, it does not guess. The thread goes to human review with both items listed.

## Run it in 3 commands (no API key needed)

Python 3.11 or later, standard library only:

```sh
python3 -m bic arena --offline --threads data/holdout3_threads.jsonl --gold data/holdout3_gold.jsonl --output arena/holdout_answers.json
python3 -m bic eval --offline --threads data/holdout3_threads.jsonl --gold data/holdout3_gold.jsonl --answers arena/holdout_answers.json --output arena/holdout_eval_report.md
python3 -m bic serve --offline
```

Then open `http://127.0.0.1:8000`. The model's answers are cached in `cache/llm/`, so these commands replay the exact model run without a key. The left column lists stalled deals by days silent. Open one to see the thread with its promise ledger highlighted, the "Ball is with" badge, and the editable nudge. **Paste a thread** analyzes your own text.

For the 40-thread dev set, drop the `--threads`, `--gold` and `--output` options: the defaults write `arena/answers.json` and `arena/eval_report.md`. To run on the rules alone, set `BIC_LLM_MODEL=rules-only`.

## How it works

- **Promise ledger** (`bic/ledger.py`). Every message is parsed into commitments ("We'll send the contract by Friday") and requests ("Can you confirm the usage window?"). Each item records who owes it, to whom, its due date, and the exact quote. A later message can fulfil it, and that fulfilment also needs a quote.
- **Receipts** (`bic/verify.py`). Every quote must appear in the thread word for word. Wrong character offsets are repaired, and anything that cannot be found is dropped, with the reason recorded.
- **Ball in court** (`bic/court.py`). The rules find the oldest open item that is backed by a verified quote, and its owner holds the ball. A second step lets the model's category win when the model is confident (0.90 or higher) and a verified open item backs the side that category names. It replaces the rules' generic "waiting on a reply" category or moves the ball to that side. The model cannot cross four guards:
  - an explicit dispute found by the rules stays a dispute;
  - recent activity with no passed deadline stays "not stalled";
  - the model alone never marks a deal as walk-away;
  - a specific rule category on the same side (legal, payment, brief, content) stays.
- **Model** (`bic/llm.py`). Gemini (`gemini-3.1-flash-lite`, free tier) runs through its OpenAI-compatible endpoint. It proposes ledger items with verbatim quotes and a category with a confidence. Answers are cached on disk, keyed by a hash of the model and prompt.
- **Nudge** (`bic/nudge.py`). Deterministic templates per category, addressed to the party holding the ball.
- **Interfaces.** A local web dashboard (`bic/server.py`, `ui/index.html`), a batch run called the arena that writes answers for every thread, an evaluator that scores them against gold labels, and an MCP (Model Context Protocol) server over stdio (`python3 -m bic mcp --offline`) with three tools: `build_ledger`, `who_has_the_ball` and `draft_nudge`. Other AI agents can call those tools.

## Results

All threads are synthetic. Model numbers use the cached Gemini run.

| | Dev (40) | Tune 1 (20) | Tune 2 (20) | **Held-out (20, scored once)** |
| --- | ---: | ---: | ---: | ---: |
| Stall category correct | 40/40 | 19/20 | 14/20 | **15/20** |
| Ball holder correct | 38/40 | 20/20 | 15/20 | **16/20** |
| Sent to human review | 4/40 | 3/20 | 5/20 | 3/20 |
| Of those, correctly sent | 4/4 | 3/3 | 3/5 | 2/3 |
| Gold open items found | 33/33 | 23/23 | 14/19 | 15/18 |
| Proposed quotes found word for word | 145/146 | 160/161 | 127/127 | 133/133 |

On the held-out set, the rules alone get 12/20 categories and 15/20 ball holders (`arena/baseline_rules_only/`). Quotes that are not found word for word are dropped and never shown.

How the sets were used. This is the honest part:

- **Dev (40).** OpenAI Codex wrote these threads with the code. They are template-like, so the dev numbers are optimistic.
- **Tune 1 (20).** Claude Sonnet wrote these separately, without seeing the code. We first scored them as a held-out set: 10/20 categories and 15/20 ball holders. We then used their misses to tune the rules.
- **Tune 2 (20).** A fresh set, scored once after that tuning. It showed the rules had overfit: 9/20 categories. The model's own category was right on 16/20, which led to the model-category step above.
- **Held-out (20).** A third fresh set, written after the code was frozen and scored once. These are the numbers to trust. After that score we fixed two display bugs (see `DECISIONS.md`), re-scored every set, and no number changed.

The full reports, with a confusion matrix and every miss, are in `arena/eval_report.md`, `arena/tune1_eval_report.md`, `arena/tune2_eval_report.md` and `arena/holdout_eval_report.md`. How each set was labeled is in `data/HOLDOUT*_LABELING.md`.

## Model settings

To call the model live, set `BIC_LLM_BASE_URL` (for example `https://generativelanguage.googleapis.com/v1beta/openai`), `BIC_LLM_MODEL`, and `BIC_LLM_KEY_ENV`, the **name** of the environment variable that holds the key. Then omit `--offline`. `BIC_LLM_MIN_INTERVAL` sets the seconds between calls (default 4). After an HTTP 429, the run stops calling the model and uses the rules. In live mode the model provider receives the thread text, so use fictional material for demos.

## Demo video

`video/make_video.py` records the demo by driving the running app with Playwright at 1280×800. It adds a synthesized voice (macOS `say`) and joins the clips with ffmpeg. The scenes and narration are in `video/scenes.json`, and the title and results pages are in `video/slides.html`. Start the app first with `python3 -m bic serve --offline --port 8540 --threads data/holdout3_threads.jsonl`.

## Tests

`python3 -m pytest` runs 64 tests with no network.

## How this was built

- The project was built during the hackathon with AI agents.
  - OpenAI Codex (GPT-6.2 Sol) wrote most of the code and the 40-thread dev set.
  - Claude Code wrote the spec and the evaluation protocol, reviewed and merged the changes, and wrote the model-category step and its tests.
  - Claude Sonnet wrote the three 20-thread sets used for tuning and the held-out score, without seeing the code.
  - In the product, Gemini reads the threads.
- `DECISIONS.md` lists each design change with its reason.
- No code was reused from earlier projects.

MIT License.
