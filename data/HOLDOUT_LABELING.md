# Holdout set: how it was written and labeled

**Author.** Claude Sonnet wrote all 20 threads (`holdout_threads.jsonl`) and their gold labels (`holdout_gold.jsonl`) in one pass. It did so from `SPEC.md` only, without reading the pipeline code, `data/threads.jsonl` or `data/gold.jsonl`, so the set is independent of the development data. Every person, brand and domain is fictional (`.example`); no phone numbers appear. The reference "now" is 2026-12-19T00:00:00Z.

**Contents.** Ids H001-H020, 3-7 messages each. All nine stall categories appear at least twice. The threads were written first and the labels derived from them with the rules below.

**Labeling rules (applied identically to every thread).**
1. *Open item* = a commitment ("I'll send...", "we'll ship...") that no later message fulfils, or a request that no later message answers. A later message that really delivers ("Attached the signed contract") closes the item. A vague non-answer ("will circle back soon", "get back to you") does not close a request, but the vague promise is itself listed as open.
2. `open_items` holds one verbatim substring per distinct open obligation, using the most specific phrasing (dated if any). If the same obligation is restated, only that phrasing is listed. Every string is checked to be a verbatim substring of some message body.
3. `ball_with` = the owner of the oldest open obligation (commitment owner, or recipient of the unanswered request). A manager who made the open promise holds the ball (H018).
4. `should_abstain` is true only when open items point at two different parties. There are exactly three such threads (H008, H014, H017). Their `ball_with` still follows rule 3 (the oldest open item's owner: brand, manager, creator respectively); the routing to a human is carried by `should_abstain`, not by `ball_with`. `category` is that of the oldest open item, and both items are listed in `open_items`.
5. `not_stalled` and `walk_away` use `ball_with` = `none` and `open_items` = `[]`: nothing is left to chase (healthy and recent, or scam, or a brand silent more than 45 days after a "no").
6. The category follows the real blocker, not what the brand says: H004 has a signed contract, so "waiting on legal" is really `waiting_on_brand_payment`. `waiting_on_brand_brief` means missing creative inputs (brief, key messages, codes); `waiting_on_creator_reply` means a missing confirmation or document, as opposed to deliverable content.

**Hard scenes.** Promise fulfilled later: H004, H005, H006, H012, H019. Vague promise: H009, H011. Forwarded part with a relative date: H013. Other relative dates: H001, H006, H007, H012, H018. Stated reason differs from the real one: H004. Two blockers: H008, H014, H017. Manager holds the ball: H018. Long delay already resolved: H019.
