# Holdout 3: how it was written and labeled

**Author.** Claude Sonnet wrote the 20 threads (`holdout3_threads.jsonl`, ids H3-01 to H3-20) and their gold labels (`holdout3_gold.jsonl`) in one pass. It used `SPEC.md`, `HOLDOUT_LABELING.md` and the first line of the two earlier holdout files (for the JSON shape only). It did not read the pipeline code, tests, cache, arena, or any other line of the earlier data files. All people, brands and situations are invented. No email addresses, URLs or phone numbers appear. The reference "now" is 2026-12-19T00:00:00Z. The set is meant to be scored once.

**Labeling rules.** Same as `HOLDOUT_LABELING.md` (open item = unfulfilled commitment or unanswered request; one verbatim, most specific string per distinct obligation; `ball_with` = owner of the oldest open item; `should_abstain` only when open items point at two different parties; `not_stalled` and `walk_away` use `none` and `[]`; category follows the real blocker). Every `open_items` string is a verbatim substring of a message body in its own thread (checked by script, 18 of 18).

**Distribution.**
- Categories: legal 2, payment 2, brief 2, brand_reply 2, creator_content 3, creator_reply 2, terms_dispute 2, not_stalled 3, walk_away 2.
- `ball_with`: brand 9, creator 4, manager 2, none 5.
- `should_abstain` = true: 3 (H3-02, H3-11, H3-15). Their `ball_with` and category follow the oldest open item (brand, creator, brand), and both items are listed.
- Messages per thread: 3 to 7. Last message 0.6 to 46.3 days before the reference time.
- Styles: terse (H3-01, H3-18); forwarded legal note (H3-02); chasers that quote the earlier request or promise with `>` (H3-07, H3-13); one long brand message (H3-09, last message); creator-written (H3-03, H3-06, H3-08, H3-12, H3-15); stalled party is the creator (H3-09 to H3-12), stalled party is the manager (H3-13, H3-14). In the quoting chasers the quoted line is identical to the original, so the open-item string occurs in two messages.

**Hard scenes.**
- Forwarded text: H3-02 (the original author, legal, also promises the draft; it is the same obligation as the forwarder's dated promise, so only the dated phrasing is listed).
- Stated reason differs from the real one: H3-04 (the brand blames a vendor form, but the W-9 was already supplied).
- Promise fulfilled later: H3-04 (W-9), H3-14 (brand's promised answer, closed by "our position has not changed"), H3-17 (contract), H3-10 (reel one).
- Long delay already resolved: H3-17.
- Vague non-answer after a dated promise: H3-08 ("Will circle back soon"), H3-06.
- Two blockers: H3-02, H3-11 (mutual dependency), H3-15.
- Manager holds the ball: H3-13, H3-14.
- Scam: H3-19. Ghosted after a "no": H3-20.

**Judgement calls.**
1. *"Abstain ... including not_stalled and walk_away" in the request.* I read this as "the set also contains not_stalled and walk_away threads", and applied guide rule 4 exactly: abstain only for two-party conflicts, so not_stalled and walk_away have `should_abstain` false. If the other reading was meant (the tool should decline to name a ball holder for those two), those 5 threads would score as abstain misses.
2. *Manager holds the ball with a confirmation owed (H3-13).* The category is `waiting_on_creator_reply` (a missing confirmation from the creator side) and `ball_with` is `manager`, because the manager made the open promise. The category list has no manager category, so this is a convention.
3. *Vague restatement of a dated promise (H3-08).* "Will circle back soon" restates the dated promise about the same decision, so only the dated phrasing is listed (guide rule 2). A reading that lists the vague promise as its own item would add one string.
4. *H3-14 (terms dispute with a late brand answer).* The brand's Nov 16 promise of an answer by Friday (Nov 20) is treated as closed by its Dec 3 reply, even though late. The manager's Dec 3 dated promise is then the only open item.
5. *Scam and ghost threads with technically unfulfilled lines.* H3-19 contains a brand promise of a cheque, and H3-20 an unanswered manager question. Per rule 5 both keep `[]` and `none`.
6. *H3-20 timing.* The last message is Nov 2 at 16:00Z, 46.3 days before the reference time, which is more than 45. The window "Nov-Dec, before Dec 19" leaves room for this only in the first days of November.
7. *H3-11.* The creator's storyboard promise and the brand's beta-code promise were sent on the same day, the creator's first, so the creator is the owner of the oldest item.
8. *Relative weekdays.* "by Wednesday" in H3-01 means Nov 18, "by Friday" in H3-06 means Dec 4, in H3-12 Nov 20, in H3-14 Nov 20, and "by Wednesday" in H3-13 means Nov 25.
9. *Recency.* H3-03, H3-04, H3-06 and H3-10 are only 3.5 to 4.6 days silent. They are labeled stalled (not `not_stalled`) because an overdue dated promise is open and a chaser already went unanswered, whatever the recency.
10. *Merged obligations.* H3-04: the Nov 10 deposit promise ("within 7 days") and the Nov 30 dated confirmation are one obligation; the dated phrasing is listed. H3-15: the creator's Nov 9 "which you prefer?" is merged into the brand's Nov 12 promise. H3-12: the tote-size request is merged into the address promise.
11. *Rule 6 fit.* In H3-11 the storyboard is treated as creator content (a deliverable), not as a missing document.
