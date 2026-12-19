# Ball in Court evaluation

Scored 20 fictional threads at the reference time `2026-12-19T00:00:00+00:00`.

Analysis sources are cache (20).

| Metric | Result |
| --- | ---: |
| Category accuracy | 70.0% (14/20) |
| Ball-in-court accuracy | 75.0% (15/20) |
| Abstain rate | 25.0% (5/20) |
| Abstain precision | 60.0% (3/5) |
| Abstain recall | 100.0% (3/3) |
| Open ledger item recall | 73.7% (14/19) |
| Receipt verification rate | 100.0% (127/127) |

Repaired receipt offsets: 50. Unmatched predicted open receipts: 22.

Open item recall counts a match when a verified open receipt contains the gold excerpt verbatim. The receipt rate includes proposed commitments, requests, and fulfillment evidence. An exact receipt establishes what was written and where it appears.

## Category confusion matrix

Rows are gold. Columns are predictions.

| Gold / predicted | brand_legal | brand_payment | brand_brief | brand_reply | creator_content | creator_reply | terms_dispute | not_stalled | walk_away |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| brand_legal | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_payment | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_brief | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_reply | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| creator_content | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| creator_reply | 0 | 0 | 0 | 2 | 0 | 1 | 0 | 0 | 0 |
| terms_dispute | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| not_stalled | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 0 |
| walk_away | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |

## Every miss (18 threads)

| Thread | Differences | Decision reason | Gold note |
| --- | --- | --- | --- |
| H2-01 | Missing open item “I'll have our counsel draft the agreement and get it to you by Tuesday Nov 10”; Unmatched predicted open item “Are the 16th dates still good for you?”; Unmatched predicted open item “Jonah has given the 16th slot to another project, so please send it over, as new dates will be needed.” | The model reads this as waiting_on_brand_legal (confidence 0.95) and a verified open item backs the brand; rules alone said waiting_on_brand_reply. | Brand promised the draft agreement by Tue Nov 10 and never sent it; the Nov 13 reply only explains the delay. The 'are the 16th dates good' question was answered on Nov 13. |
| H2-02 | Unmatched predicted open item “Could you send back a clean version with those changes?” | The model reads this as waiting_on_brand_legal (confidence 0.95) and a verified open item backs the brand; rules alone said waiting_on_brand_reply. | Brand promised a clean redlined copy by Fri Nov 27; none arrived. The earlier request for a clean version and the 'any news' question are restatements of the same obligation, so only the dated phrasing is listed. |
| H2-03 | Unmatched predicted open item “Can you confirm when it will be paid?” | The model reads this as waiting_on_brand_payment (confidence 0.95) and a verified open item backs the brand; rules alone said waiting_on_brand_reply. | Work is live and invoiced (net-30 expired). Brand promised on Tue Dec 8 to confirm the payment date by Wed Dec 9; nothing followed. The manager's Dec 7 question is the same obligation, so only the dated promise is listed. |
| H2-05 | Unmatched predicted open item “I'll come back to you once it's locked.”; Unmatched predicted open item “Dec 14 is the last filming window before the holidays, can we lock the brief this week?” | The model reads this as waiting_on_brand_brief (confidence 0.95) and a verified open item backs the brand; rules alone said waiting_on_brand_reply. | Brand owes the creative brief, key messages and code, dated Thu Nov 19. The Dec 1 'I'll come back to you once it's locked' is a vague restatement of the same obligation, so the dated phrasing is listed. |
| H2-06 | Missing open item “will get back to you soon”; Unmatched predicted open item “Could you confirm whether you'd like paid whitelisting included?”; Unmatched predicted open item “Hi Ingrid, any word on whitelisting?”; Unmatched predicted open item “Would you let us know where you stand?” | The oldest rule-backed open request is assigned to the brand. | No dates anywhere. The whitelisting question was never answered; the brand's only commitment is the vague 'will get back to you soon' (Nov 30), which is listed per the vague-promise rule. The original request and later chasers restate the same obligation and are not listed separately. |
| H2-07 | Missing open item “I'll have an answer for you Monday Dec 7”; Unmatched predicted open item “Does the $1,900 work, or would you like to counter?” | The oldest rule-backed open request is assigned to the brand. | Brand owes an answer on the $1,900 rate, promised for Mon Dec 7; two manager chasers got no response. Manager's budget question is the same obligation as the dated promise. |
| H2-08 | Missing open item “I'll send it Monday Nov 30”; Unmatched predicted open item “I'll send the first cut by Friday Nov 20.”; Unmatched predicted open item “Could you send the unboxing section today?” | The oldest rule-backed open commitment is assigned to the creator. | Partial delivery: the intro half arrived Nov 24, the unboxing section was promised for Mon Nov 30 and never came. The earlier 'first cut by Nov 20' promise is superseded by the dated Nov 30 promise for the missing part, so only that is listed. |
| H2-09 | Abstain: expected False, got True; Unmatched predicted open item “Where is the revised cut?” | Two blockers point to different parties (creator and manager). | Creator promised the revised cut for Wed Nov 18 and never uploaded it. The Dec 16 slot question was answered by the manager on Dec 3 and is closed; the brand's Nov 12 request and Dec 12 chaser restate the same obligation. |
| H2-10 | Missing open item “Could you countersign and return it by Friday Nov 27?”; Unmatched predicted open item “I'll sign it this week.” | The oldest rule-backed open commitment is assigned to the creator. | Missing document (countersigned contract) from the creator, so creator_reply rather than creator_content. The creator's 'I'll sign it this week' and the brand's chasers are restatements; the dated request is listed. |
| H2-11 | Category: expected waiting_on_creator_reply, got waiting_on_brand_reply; Ball: expected creator, got manager | The oldest rule-backed open request is assigned to the manager. | Creator never answered the concept-choice question; the manager's Dec 2 message is an acknowledgement, not an answer. Four phrasings of the same request exist; the dated one (Dec 21) is listed. |
| H2-12 | Category: expected terms_dispute, got waiting_on_brand_reply; Unmatched predicted open item “I'll discuss it with the team.” | The model reads this as waiting_on_brand_reply (confidence 0.95) and a verified open item backs the brand; rules alone said walk_away. | Usage-rights/fee disagreement with a manager counter that the brand never accepted or rejected. Listed item is the manager's dated request to the brand; the brand's vague 'I'll discuss it with the team' and the Dec 8 chaser restate it. |
| H2-13 | Category: expected terms_dispute, got waiting_on_brand_reply; Ball: expected manager, got brand; Abstain: expected False, got True; Unmatched predicted open item “Could you narrow it to e-bikes only?” | Two blockers point to different parties (brand and manager). | Exclusivity-scope disagreement. The manager holds the ball: he promised Cleo's position by Thu Dec 10 and did not deliver. The brand's earlier 'Is that workable?' and Dec 14 chaser restate the same obligation. |
| H2-14 | Unmatched predicted open item “Could you confirm Odile's availability for the week of Jan 11?” | Activity is recent and no extracted deadline has passed. | Healthy and recent (last message Dec 17). Every request (availability, signature) was answered within a day or two and no commitment is pending. |
| H2-15 | Unmatched predicted open item “I'll process the invoice by Friday Dec 4.” | The model reads this as not_stalled (confidence 1.00); rules alone said waiting_on_brand_payment. | The Dec 4 payment promise was kept four days late (paid Dec 8, acknowledged Dec 9) and the confirmation request was answered. Nothing open; last message Dec 17. |
| H2-16 | Category: expected walk_away, got waiting_on_brand_legal; Ball: expected none, got brand; Unmatched predicted open item “Please send a contract and your company registration details.”; Unmatched predicted open item “Please confirm the legal entity name and a company address.” | The oldest rule-backed open request is assigned to the brand. | Advance-fee scam pattern: gift-card deposit demanded from the creator before any payout, urgency, threats, no contract or entity details. Nothing to chase. |
| H2-17 | Category: expected walk_away, got waiting_on_brand_reply; Ball: expected none, got brand; Unmatched predicted open item “Would you be open to a smaller deal, a single reel at $1,500?” | The oldest rule-backed open request is assigned to the brand. | Brand declined on Nov 1 and has been silent since; the last message (Nov 2 15:00, manager) is 46 days 9 hours before the reference time, i.e. more than 45 days after the no under both whole-day and fractional counting. The manager's unanswered single-reel request is not listed as an open item, per the walk_away convention. |
| H2-19 | Unmatched predicted open item “The amended agreement was due Friday Dec 4, can you send it?” | Two blockers point to different parties (brand and creator). | Two blockers: creator owes the script draft (Nov 10 promise, oldest) and the brand owes the amended agreement (Nov 11 promise, due Dec 4). Ball and category follow the oldest item (creator content); abstain because the owners differ. The manager's two questions about the agreement restate the brand's promise. |
| H2-20 | Category: expected waiting_on_creator_reply, got waiting_on_brand_reply; Ball: expected creator, got manager | Two blockers point to different parties (brand and manager). | Two blockers: creator owes the W-9 and invoicing name (Nov 12 request addressed to Thandiwe directly, oldest, still outstanding per the brand on Dec 14) and the brand owes the PO (Dec 4 promise). Ball and category follow the oldest item (creator reply); abstain because the owners differ. |
