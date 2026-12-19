# Ball in Court evaluation

Scored 20 fictional threads at the reference time `2026-12-19T00:00:00+00:00`.

Analysis sources are rules (20).

| Metric | Result |
| --- | ---: |
| Category accuracy | 60.0% (12/20) |
| Ball-in-court accuracy | 75.0% (15/20) |
| Abstain rate | 15.0% (3/20) |
| Abstain precision | 66.7% (2/3) |
| Abstain recall | 66.7% (2/3) |
| Open ledger item recall | 83.3% (15/18) |
| Receipt verification rate | 100.0% (70/70) |

Repaired receipt offsets: 0. Unmatched predicted open receipts: 21.

Open item recall counts a match when a verified open receipt contains the gold excerpt verbatim. The receipt rate includes proposed commitments, requests, and fulfillment evidence. An exact receipt establishes what was written and where it appears.

## Category confusion matrix

Rows are gold. Columns are predictions.

| Gold / predicted | brand_legal | brand_payment | brand_brief | brand_reply | creator_content | creator_reply | terms_dispute | not_stalled | walk_away |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| brand_legal | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| brand_payment | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| brand_brief | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_reply | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| creator_content | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| creator_reply | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 0 | 0 |
| terms_dispute | 0 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| not_stalled | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 2 | 0 |
| walk_away | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |

## Every miss (16 threads)

| Thread | Differences | Decision reason | Gold note |
| --- | --- | --- | --- |
| H3-01 | Unmatched predicted open item “Please send the agreement so Wren can book her shoot day.” | The oldest rule-backed open request is assigned to the brand. | The brand promised the signed-off contract by Wednesday Nov 18 and never sent it; the Nov 25 message is only a chaser. |
| H3-02 | Category: expected waiting_on_brand_legal, got waiting_on_creator_reply; Ball: expected brand, got creator; Abstain: expected True, got False; Missing open item “I'll push them to return the revised draft by Friday, December 4” | The oldest rule-backed open commitment is assigned to the creator. | Two blockers: the brand's dated promise of the revised draft (Nov 18, oldest) and the creator's own promise of company details (Dec 1); category follows the oldest item. |
| H3-03 | Category: expected waiting_on_brand_payment, got waiting_on_brand_reply; Unmatched predicted open item “Can you confirm when it will be paid?” | The oldest rule-backed open request is assigned to the brand. | Content delivered and approved; the brand promised payment by Dec 4 and nothing arrived by Dec 14. |
| H3-04 | Category: expected waiting_on_brand_payment, got waiting_on_brand_reply; Missing open item “the next payment run is Dec 8 and I'll confirm the deposit is in that run”; Unmatched predicted open item “Could you confirm the transfer date?”; Unmatched predicted open item “I'll confirm the deposit is in that run.” | The oldest rule-backed open request is assigned to the brand. | The vendor form was delivered (W-9 resent Nov 23), so the real blocker is the unpaid deposit; the brand's dated confirmation for the Dec 8 run was never given. |
| H3-05 | Unmatched predicted open item “Can you send the brief and the code?” | The oldest rule-backed open commitment is assigned to the brand. | Contract signed; the brand owes the brief and discount code it promised for Nov 20, and no later message supplies them. |
| H3-06 | Unmatched predicted open item “Hi Perrin, any word on the key messages and the product list?” | The oldest rule-backed open request is assigned to the brand. | Creative inputs (key messages, product list) are missing; the Dec 3 promise of 'Friday' (Dec 4) was not kept. |
| H3-08 | Unmatched predicted open item “Which would you prefer?” | The oldest rule-backed open request is assigned to the brand. | The brand owes a decision after the Nov 23 review; 'Will circle back soon' on Dec 1 restates the same obligation without closing it. |
| H3-09 | Abstain: expected False, got True; Unmatched predicted open item “we can review it while you finish.” | Two blockers point to different parties (brand and creator). | The creator promised the first cut by Dec 1 and has not delivered; the brand has asked twice and the creator gave only an apology. |
| H3-12 | Unmatched predicted open item “Could you confirm your shipping address and tote size?”; Unmatched predicted open item “Can you send your address and tote size so we can ship the set?” | The oldest rule-backed open request is assigned to the creator. | The brand needs a confirmation (address and size), not content; the creator promised it for Friday Nov 20 and never sent it. |
| H3-13 | Category: expected waiting_on_creator_reply, got waiting_on_brand_reply; Unmatched predicted open item “Hi Petra, any word on this?”; Unmatched predicted open item “Please confirm whether Aurelio can do it.” | The oldest rule-backed open commitment is assigned to the manager. | The manager made the open promise (by Wednesday Nov 25); the missing item is a confirmation from the creator side, so the category is creator_reply and the ball is with the manager. |
| H3-14 | Ball: expected manager, got brand; Missing open item “I'll take it to Odalys and send you her decision by December 9”; Unmatched predicted open item “Can you confirm which of these works?”; Unmatched predicted open item “Is the brand director's position still perpetual at the flat fee?” | The oldest rule-backed open request is assigned to the brand. | Usage-rights and fee disagreement; the brand's Nov 20 promise was closed by its Dec 3 answer, leaving the manager's dated promise of the creator's decision as the only open item. |
| H3-15 | Category: expected terms_dispute, got waiting_on_brand_reply; Unmatched predicted open item “Can you confirm which you prefer?”; Unmatched predicted open item “Can you also tell me when your two other sponsorships end?” | Two blockers point to different parties (brand and creator). | Exclusivity and fee disagreement with two blockers: the brand's revised language (Nov 12, oldest) and the creator's end dates (Nov 13); category follows the oldest item. |
| H3-17 | Category: expected not_stalled, got waiting_on_creator_reply; Ball: expected none, got creator; Unmatched predicted open item “I'll post the reel by Friday, December 11.” | The oldest rule-backed open commitment is assigned to the creator. | The three-week contract delay was resolved Dec 1, the reel was posted on time and the invoice was paid Dec 16; nothing is left open. |
| H3-18 | Unmatched predicted open item “Hi Teodora, could you send your story stats for the garland launch?” | Activity is recent and no extracted deadline has passed. | Short healthy exchange; the one request was answered the next day and the thread closed on Dec 18. |
| H3-19 | Category: expected walk_away, got waiting_on_brand_legal; Ball: expected none, got brand; Unmatched predicted open item “Could you send a contract and tell me how you found me?”; Unmatched predicted open item “We will send a cheque for $9,500.” | The oldest rule-backed open request is assigned to the brand. | Overpayment scam pattern: ID and bank details up front, no contract, a cheque with money to forward; nothing to chase. |
| H3-20 | Category: expected walk_away, got waiting_on_brand_reply; Ball: expected none, got brand; Unmatched predicted open item “Are you still planning to run it this season?” | The oldest rule-backed open request is assigned to the brand. | The brand said no on Nov 2 and never answered the follow-up; 46 days of silence at the reference date. |
