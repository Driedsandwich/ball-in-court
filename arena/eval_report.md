# Ball in Court evaluation

Scored 40 fictional threads at the reference time `2026-12-19T00:00:00+00:00`.

Analysis sources are cache (40).

| Metric | Result |
| --- | ---: |
| Category accuracy | 100.0% (40/40) |
| Ball-in-court accuracy | 95.0% (38/40) |
| Abstain rate | 10.0% (4/40) |
| Abstain precision | 100.0% (4/4) |
| Abstain recall | 100.0% (4/4) |
| Open ledger item recall | 100.0% (33/33) |
| Receipt verification rate | 99.3% (145/146) |

Repaired receipt offsets: 38. Unmatched predicted open receipts: 0.

Open item recall counts a match when a verified open receipt contains the gold excerpt verbatim. The receipt rate includes proposed commitments, requests, and fulfillment evidence. An exact receipt establishes what was written and where it appears.

## Category confusion matrix

Rows are gold. Columns are predictions.

| Gold / predicted | brand_legal | brand_payment | brand_brief | brand_reply | creator_content | creator_reply | terms_dispute | not_stalled | walk_away |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| brand_legal | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_payment | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_brief | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| brand_reply | 0 | 0 | 0 | 5 | 0 | 0 | 0 | 0 | 0 |
| creator_content | 0 | 0 | 0 | 0 | 5 | 0 | 0 | 0 | 0 |
| creator_reply | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| terms_dispute | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| not_stalled | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 |
| walk_away | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |

## Every miss (3 threads)

| Thread | Differences | Decision reason | Gold note |
| --- | --- | --- | --- |
| T009 | Ball: expected none, got brand | Two blockers point to different parties (brand and creator). | The payment promise predates the creator draft. Both sides have distinct work. |
| T014 | Dropped evidence “Here are the talking points.”: Quote absent from authored text | The oldest rule-backed open request is assigned to the brand. | The forwarded talking points cannot close the request. |
| T017 | Ball: expected none, got brand | Two blockers point to different parties (brand and creator). | The brand owes a launch answer and the creator owes an availability answer. |
