# Holdout 2: how it was written and labeled

**Author and inputs.** Claude (Sonnet) wrote the 20 threads (`holdout2_threads.jsonl`, ids H2-01 to H2-20) and their gold labels (`holdout2_gold.jsonl`) in one pass. Inputs read: `SPEC.md`, `data/HOLDOUT_LABELING.md`, and one first line each of `holdout_threads.jsonl` and `holdout_gold.jsonl` (JSON shape only). Not read: anything under `bic/`, `tests/`, `cache/`, `arena/`, the rest of `threads.jsonl`, `gold.jsonl` and the first holdout. Brands, people and situations are invented; the only email-like string is `.example`; no phone numbers. Reference "now" is 2026-12-19T00:00:00Z. All `sent_at` fall between 2026-11-01 and 2026-12-17, ascending within each thread. Weekdays in bodies ("Friday Nov 20") were verified with Python against the 2026 calendar.

**Method.** Threads were written first; labels were then derived with the conventions in `HOLDOUT_LABELING.md` (open item = unfulfilled commitment or unanswered request; `ball_with` = owner of the oldest open obligation; `should_abstain` only when open items point at two different parties; `not_stalled` and `walk_away` use `ball_with` none and `open_items` []). Every `open_items` string was checked to be a verbatim, case-sensitive substring of a single message body in its own thread.

**Distribution (20 threads).**

| category | n | ids |
|---|---|---|
| waiting_on_brand_legal | 2 | H2-01, H2-02 |
| waiting_on_brand_payment | 2 | H2-03, H2-04 |
| waiting_on_brand_brief | 2 | H2-05, H2-18 (abstain) |
| waiting_on_brand_reply | 2 | H2-06, H2-07 |
| waiting_on_creator_content | 3 | H2-08, H2-09, H2-19 (abstain) |
| waiting_on_creator_reply | 3 | H2-10, H2-11, H2-20 (abstain) |
| terms_dispute | 2 | H2-12, H2-13 |
| not_stalled | 2 | H2-14, H2-15 |
| walk_away | 2 | H2-16, H2-17 |

`ball_with`: brand 9, creator 6, manager 1 (H2-13), none 4. `should_abstain` true: 3 (H2-18, H2-19, H2-20); each lists two open items whose owners differ, and `ball_with` and `category` follow the oldest item (brand brief, creator content, creator reply respectively). Messages per thread: 4 to 6.

**Hard scenes.** Dated promise never kept: H2-01, H2-02, H2-04, H2-05, H2-07, H2-09. Relative date ("end of day Wednesday"): H2-03. Vague promise ("will get back to you soon"): H2-06, H2-12 (vague reply on top of a dated request). Partial delivery with a new date: H2-08. Reason differs from real blocker (PO versus signed contract): H2-04. Manager holds the ball: H2-13. Late but kept promise (not stalled): H2-15. Two blockers: H2-18, H2-19, H2-20.

**Judgement calls.**
1. *One item per obligation.* When the same obligation appears as a request, a vague reply and a chaser, only one phrasing is listed. Choice order: the dated phrasing if any (H2-01 to H2-05, H2-07 to H2-13); otherwise the brand's vague promise (H2-06). In H2-10, H2-11 and H2-12 the dated phrasing is a request rather than a promise. A scorer that expects every distinct phrasing to be listed will see recall differences on these threads.
2. *H2-08.* The first promise (first cut by Nov 20) was partly delivered (intro half). It is treated as superseded by the dated Nov 30 promise for the missing part, which is the only listed item.
3. *H2-12 category.* A fee and usage-rights disagreement where the manager's counter was never answered is labeled `terms_dispute` with ball with the brand (recipient of the unanswered dated request).
4. *H2-13.* Category `terms_dispute`, ball with the manager (he promised the creator's position by Dec 10). The spec has no manager-specific category, so the stall type, not the holder, sets the category.
5. *H2-15.* A completed deal whose promise was kept four days late is labeled `not_stalled` (nothing left to chase), though its last message is 2 days old.
6. *H2-16 and H2-17.* `walk_away` threads have unanswered requests inside them (manager asks for contract details; manager asks about a single reel) that are deliberately not listed, following the guide's convention. H2-17 is compressed into Nov 1-2 so the last message (Nov 2 15:00) is 46 days 9 hours before the reference time, more than 45 days under both whole-day and fractional counting; the "no" is on Nov 1.
7. *Abstain ordering.* "Oldest" is by the message in which the obligation was made, not by its due date. In H2-19 both orderings agree (creator Nov 10 / due Nov 17; brand Nov 11 / due Dec 4).
8. *H2-20 addressee.* The W-9 request is written to the creator in the second person ("your W-9"), with the manager only copied, so the unanswered request belongs to the creator even though the manager replied.
9. Deal values are plausible but do not affect labels.
