# Implementation decisions

## Evidence and assignment

- Message indices follow chronological order, with stable input order for timestamp ties. Spans are zero-based Unicode character offsets with an exclusive end. The verifier repairs an offset when the exact quote has a unique authored match. Repeated quotes require an exact original span. Ordinary forwarded history, mail quote lines and common signature separators are excluded from extraction and offset repair. Explicitly relayed department commitments follow the exception below.
- The sender owns a commitment and the intended recipient owns a request. Use `to_role` when the thread includes it, then look for an authored salutation or infer the recipient from context. An unresolved request without a recipient goes to human review. Fulfillment needs a later verified receipt from the responsible party or an acknowledgment from the commitment's recipient. Rules match artifact cues so a delivered invoice does not close an open PO.
- Relative dates use the date as sent. An unqualified weekday means the next occurrence, including the same day. “Next Monday” means the Monday of the following calendar week. A date due on the reference day is treated as due. Silence uses whole elapsed 24-hour periods since the latest message.
- Give deal-ending signals priority over open work and model suggestions because closure ends the need for a follow-up. A refusal with over 45 days of brand silence can also trigger walk-away.
- Preserve the terms-dispute category when the thread explicitly disputes terms because an open request explains who acts next while the dispute explains the stall.
- Prefer the oldest rule-backed action for category and owner when one exists because a model label alone supplies no new evidence for either.
- Admit a model-only action at confidence 0.80 or higher when its category agrees with the evidence and its quote shows a commitment or a request to the message's recorded recipient. This recovers phrasing the rule extractor misses while screening out status updates and deliveries.
- Send threads with competing actions, rule-backed requests with no identifiable recipient, or a visible stall without assignable work to human review because each requires a manager's judgment. Model uncertainty and bare label disagreement leave the evidence-based decision in place.
- Apply the three-day recency check to decision-eligible actions and their deadlines because unexpired work on an active thread can wait.
- Keep the manager as the owner of a creator-side follow-up and classify it under creator reply because the manager is responsible for moving that conversation forward.
- Anchor the nudge to the selected action and expose all verified open ledger rows because the evidence audit and the follow-up serve different purposes.
- Internal notes and follow-ups are drafts. The selected message date and due date appear beside the exact receipt. Long receipts use a contiguous excerpt in the draft while the dashboard shows the entire receipt.

## Natural-thread tuning

- Keep the oldest open item's owner on a two-owner review and route via `should_abstain` so the reviewer sees both the current assignment and the conflict.
- Distinguish confirmations from creator deliverables and recognize creative inputs such as talking points and promo codes so the category describes the action owed.
- Use nearby authored clauses to resolve explicit references and recognize coordinated promises and interim follow-ups so ordinary phrasing still produces exact receipts.
- Keep one representative receipt per matched open obligation and preserve its original position so chasers and reschedules preserve priority.
- Accumulate fulfillment by remaining artifact, including numbered installments, and require a delivery cue for handoffs so partial deliveries and approvals leave the right work open.
- Split an attachment from a request to sign it and accept a later signature or specific answer as fulfillment so completed handoffs leave the open ledger.
- Hold tracking requests behind their pending shipment so the next nudge asks for the prerequisite.
- Use the original dated header for a department commitment explicitly relayed by the brand, with matching attribution and exact offsets, because the forwarding date can shift a relative deadline.
- Separate payment prerequisites from disputed terms, and recognize explicit refusals and advance-fee or overpayment demands so commercial dependencies and deal closure receive different outcomes.
- Check the full authored clause for model evidence and retain rule receipts when merging duplicates so a status quote or truncated negation cannot manufacture or erase a blocker.

## Evaluation and limitations

- Gold rows describe the fictional stories and were written before the evaluation run. Ledger recall measures verbatim excerpt coverage in predicted open receipts. The miss table includes unmatched predicted open receipts and dropped evidence alongside classification and assignment differences.
- Receipt verification checks string identity and position. Extraction and fulfillment are heuristic. Unusual actor wording, implied promises, multiple similar deliverables, and partial or wholly implicit answers can require a manager's judgment.
- The eight sample labels cover eight distinct categories at the default date. At a later reference date, S007 illustrates the ninth category. All nine categories have at least three labeled examples in the 40-thread set.
- The bundled cache includes a sample fixture and the development model responses. The live client uses the model and prompt to key the cache, retries malformed JSON once and stops live requests after the first HTTP 429.

## Development replay

The original merge replaced supported categories with model labels, sent health disagreements to review, and let model-extracted status updates and deliveries count as open blockers. This made a completed handoff look stalled and routed clear assignments to review. The revised merge keeps the model's recovery of the payment commitment the rules missed.

| Mode | Category correct | Ball correct | Abstained | Abstain precision | Abstain recall | Open receipt recall | Receipts verified |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original rules only | 38/40 | 39/40 | 5/40 | 4/5 | 4/4 | 32/33 | 64/64 |
| Original rules + cached model | 31/40 | 34/40 | 12/40 | 3/12 | 3/4 | 33/33 | 145/146 |
| Revised rules only | 39/40 | 39/40 | 5/40 | 4/5 | 4/4 | 32/33 | 64/64 |
| Revised rules + cached model | 40/40 | 40/40 | 4/40 | 4/4 | 4/4 | 33/33 | 145/146 |

The 40-thread replay used `gemini-3.1-flash-lite` with 40 cache hits at `2026-12-19T00:00:00Z`. The cached ledger still contains 20 unmatched open receipts, including status notes. The verifier still drops the forwarded talking points.
- After the rule decision, a model category with confidence 0.90 or higher replaces the rules' generic `..._reply` category or moves the ball to the side the category names, but only when a verified open item backs that side. Why: on a 20-thread set nobody had tuned on (holdout 2), the rules tuned on dev and holdout 1 got 9/20 categories while the model's own category got 16/20; the hand rules fit the wording they were tuned on.
- The model cannot cross three guards: an explicit dispute found by the rules stays a dispute, recent activity with no passed deadline stays not stalled, and the model alone never sets walk_away; a specific rule category on the same side (legal, payment, brief, content) also stays. Why: these are the cases where a wrong model call costs most or the rules have direct textual evidence.
- After the held-out score, two display fixes: a weekday followed by a written date ("by Monday, December 7") now takes the written date, and a quote that ends in punctuation no longer gets a second period in the nudge. Why: both showed up while preparing the demo. All four sets were re-scored after the fix and no number changed.
