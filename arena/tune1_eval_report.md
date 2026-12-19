# Ball in Court evaluation

Scored 20 fictional threads at the reference time `2026-12-19T00:00:00+00:00`.

Analysis sources are cache (19), rules (1).

| Metric | Result |
| --- | ---: |
| Category accuracy | 95.0% (19/20) |
| Ball-in-court accuracy | 100.0% (20/20) |
| Abstain rate | 15.0% (3/20) |
| Abstain precision | 100.0% (3/3) |
| Abstain recall | 100.0% (3/3) |
| Open ledger item recall | 100.0% (23/23) |
| Receipt verification rate | 99.4% (160/161) |

Repaired receipt offsets: 65. Unmatched predicted open receipts: 0.

Open item recall counts a match when a verified open receipt contains the gold excerpt verbatim. The receipt rate includes proposed commitments, requests, and fulfillment evidence. An exact receipt establishes what was written and where it appears.

## Category confusion matrix

Rows are gold. Columns are predictions.

| Gold / predicted | brand_legal | brand_payment | brand_brief | brand_reply | creator_content | creator_reply | terms_dispute | not_stalled | walk_away |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| brand_legal | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_payment | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_brief | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_reply | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| creator_content | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| creator_reply | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 0 |
| terms_dispute | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 |
| not_stalled | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 0 |
| walk_away | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |

## Every miss (2 threads)

| Thread | Differences | Decision reason | Gold note |
| --- | --- | --- | --- |
| H007 | Category: expected waiting_on_creator_reply, got waiting_on_creator_content | The model reads this as waiting_on_creator_content (confidence 0.95) and a verified open item backs the creator; rules alone said waiting_on_creator_reply. | The address question was answered, but the creator's promised tax form (due Monday Nov 30) never arrived. |
| H013 | Dropped evidence “We'll return the redlines early next week.”: Quote absent from authored text | The oldest rule-backed open commitment is assigned to the brand. | The promise sits inside a forwarded legal note dated Dec 1, so 'early next week' means Dec 7-8, which has passed. |
