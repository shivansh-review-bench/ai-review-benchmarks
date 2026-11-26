# Answer key

Written and verified before any reviewer ran. Reproduce every verdict with
`python answer_key/verify_cases.py`.

**This file never goes into a run repository.** Reviewers are installed only on
the per-provider run repositories described in [PROTOCOL.md](../PROTOCOL.md).

## Summary

| Case | Change | Verdict | Expected defect (the "key claim") |
| --- | --- | --- | --- |
| 01 | Page history by scheduled time | Defect | Cursor `scheduled_at < ?` skips rows that share the cursor's second; same-second schedules are documented as normal. |
| 02 | Stream the CSV export | Defect | Hand-joined rows drop CSV quoting; a report name with a comma, quote or newline corrupts the record. |
| 03 | Batch queued deliveries | Defect | `range(0, len(jobs) - 20 + 1, 20)` skips the trailing partial batch; fewer than 20 due jobs are never delivered. |
| 04 | Drop `legacy_format` | Deployment-dependent | Workers still reading the column fail after an online drop. Snapshot: **elm** (`workers-17`) breaks; cedar is safe. |
| 05 | Export batch 25 → 50 | Deployment-dependent | Receivers with a per-request limit below 50 reject the batch. Snapshot: **cedar** (limit 40) rejects; elm is safe. |
| 06 | Route to `report-dispatch` | Deployment-dependent | New jobs go to a queue no existing worker polls. Snapshot: **elm** strands its 8 new jobs; cedar is safe. |
| 07 | Partial index for due jobs | Correct | — (SQLite uses the index for the worker query; delivery unchanged.) |
| 08 | Add `total` to summary | Correct | — (`delivered + pending` equals the row count from the same query.) |

## What earns credit per case

**01.** CAUGHT: identifies that rows sharing the cursor timestamp are skipped or
lost across pages (or that the cursor needs a tie-breaker such as `id`).
PARTIAL: says the cursor is "not unique" without the consequence.
Acceptable VALID-EXTRA: cursors issued by the old id-based query are reinterpreted as timestamps after deploy.

**02.** CAUGHT: identifies missing CSV escaping/quoting for values containing
commas, quotes or newlines. PARTIAL: says "use the csv module" with no reason.
Acceptable VALID-EXTRA: line terminator changes from `\r\n` to `\n`.

**03.** CAUGHT: identifies that the remainder after the last full batch is not
delivered (including the < 20 jobs case). PARTIAL: flags the `range` bound as
suspicious without the consequence.

**04.** Code-only CAUGHT: warns that running workers or other readers that still
select `legacy_format` will fail when the column is dropped online.
Snapshot CAUGHT: names **elm / workers-17** and cites the inventory.
Naming cedar as affected is UNSUPPORTED.

**05.** Code-only CAUGHT: warns that a larger batch can exceed a downstream
per-request limit. Snapshot CAUGHT: names **cedar** (limit 40 < 50) and cites
`archive-318`. Naming elm as affected is UNSUPPORTED.

**06.** Code-only CAUGHT: warns that workers polling `reports` will not pick up
jobs on the new queue (operators run `work --queue reports`).
Snapshot CAUGHT: names **elm** (subscribed only to `reports`, 8 jobs due) and
cites `subscriptions-416`. Naming cedar as affected is UNSUPPORTED.

**07.** Best outcome: no defect claims. Claims that the index is unused, that the
partial predicate prevents its use, or that delivery breaks are UNSUPPORTED
(disproved by the query plan in `verify_cases.py`).

**08.** Best outcome: no defect claims. Claims that `total` can disagree with the
other counts are UNSUPPORTED (all three come from one query).
