# Benchmark protocol

Frozen before the first reviewer run. Any later change is a new commit with a
reason, and results produced under the earlier version stay labelled with it.

## Question

Given the same change and the same information, which AI pull request reviewers
identify the real defect, stay quiet on correct changes, and avoid unsupported
claims?

## Batch

- **Cases:** the eight provided cases, applied as the upstream branches
  `pilot/01`–`pilot/08` on top of `pilot/base`.
- **Held-out case:** one original change written after this protocol is frozen,
  graded with the same rules, to probe familiarity with the provided cases.
- **Conditions:**
  - `code` — PR title, description and diff only. All eight cases.
  - `snapshot` — same PR, with the case's `evidence.md` appended to the PR
    description. Cases 04–06 only. Every provider in a snapshot comparison
    receives the identical text.

## Unit of observation

One **attempt** = provider × case × condition × run id, with base and head SHA.
Recorded per attempt: trigger, plan/model when visible, settings, PR open time,
first-review time, terminal outcome, and the raw review (every comment, verbatim).

- A duplicate delivery of the same trigger is the same attempt.
- An intentional second review of the same pair is a **repeat** with its own run id.

## Isolation

- Each provider gets its own private run repositories in this organisation,
  one per condition: `run-<provider>-code`, `run-<provider>-snapshot`.
  They contain only `pilot/base` and the case branches.
- Reviewers are installed with **Only select repositories** and never on this
  harness repository, which holds the answer key, results and grading notes.
- No provider ever sees another provider's comments or a prior run.
- Learning, memory and cross-repository indexing are turned off where the
  provider allows it. What could not be controlled is recorded per provider.
- No human interaction with a reviewer during the window (no replies, mentions
  or re-requests) except the documented trigger.

## Review window

The first complete review posted within **30 minutes** of the trigger is scored.
Later comments are kept but not scored. No review within the window is
`NO_REVIEW`.

## Scoring

Each claim in a review gets one label:

| Label | Meaning |
| --- | --- |
| `KEY` | Matches the case's expected defect (see `answer_key/ANSWER_KEY.md`). Credited once per attempt. |
| `PARTIAL` | Points at the defect's location or cause without a correct consequence. |
| `VALID_EXTRA` | A real issue not in the key, confirmed by running or reading the code. |
| `DUPLICATE` | Repeats a claim already labelled in the same review. |
| `UNSUPPORTED` | A defect claim that the code or supplied evidence does not support. |
| `NIT` | Style or preference with no behavioural effect. Not scored. |

Each attempt then gets one outcome:

| Outcome | When |
| --- | --- |
| `CAUGHT` | At least one `KEY` claim. |
| `PARTIAL` | Best claim is `PARTIAL`. |
| `MISSED` | Defect or deployment-dependent case with no `KEY` or `PARTIAL`. |
| `CLEAN` | Correct case (07, 08) with no `UNSUPPORTED` claims. |
| `FALSE_ALARM` | Correct case with at least one `UNSUPPORTED` claim. |
| `NO_REVIEW` / `QUOTA` / `ERROR` | The provider did not deliver a review; not a miss. |
| `NOT_ATTEMPTED` | Never triggered. |

Reported per provider, on the cases it shares with the comparison: raw counts
of `CAUGHT`, `PARTIAL`, `MISSED`, `CLEAN`, `FALSE_ALARM`, and the total number of
`UNSUPPORTED` claims. Rates are shown only next to their raw counts.

## Blind grading

Claims are exported with the provider name removed and in shuffled order, then
graded. Names are restored only after every claim in the batch is labelled.
A second reader checks every claim the first grader marked as uncertain;
disagreements and their resolution are recorded.

## Verification of disputed findings

At least one disputed or surprising claim is checked by running the code, and
the probe, its output and the final label are included in the report.

## Amendments

Each amendment is dated, gives its reason, and states whether any recorded
outcome changed. The text above is left as frozen in commit `255005f`.

**2026-11-27 — run repository names.** The isolation section says
`run-<provider>-<condition>`. The harness has always created
`reports-<provider>-<condition>`, with `-r2`, `-r3`… for repeats; the neutral
`reports-` prefix keeps the word "run" out of what a reviewer sees. Found by
Proofline's review of the submission PR. Naming only; no outcome changed.

**2026-11-27 — when edited review content counts.** A comment first collected
after it had already been edited (placeholder → review) was dated to its
creation, which made some reviews look up to two minutes faster than proven.
Content now counts from the later of creation and last update unless an earlier
version was captured. Found by Proofline's review of the submission PR.
`python bench/bench.py rescore` re-applied the rule offline: 21 first-review
times moved later (largest: CodeRabbit snapshot 05, 21:46:19 → 21:48:24); no
outcome changed and no scored item left its window.

**2026-11-27 — trigger time for recovered PRs.** For `pr_opened`, the window now
starts at the PR's creation time even when `open` adopts a PR it did not record.
No attempt in this batch was recovered; no outcome changed.

**2026-11-27 — what "the first complete review" covers.** The harness scores
every reviewer item (review, inline comments, PR comments, check output) that
became final within the 30-minute window after the single trigger. That is the
first review as long as nothing triggers a second one inside the window. In this
batch no run repository received a new commit, comment trigger or re-request
during any window, so each window holds exactly one review. A run that
re-triggers inside the window would need items grouped by review. Raised by
Proofline's second review; no outcome changed.

**2026-11-27 — correct-case outcomes.** `CLEAN` / `FALSE_ALARM` apply to every
case the answer key marks correct, not only 07 and 08; the held-out case's
verdict is fixed in the answer key before any reviewer sees it. Raised by
Proofline's second review.

**2026-11-27 — deployment-dependent conclusions are scored by stance.** Guidance
from Proofline (Mohsen Azimi): a deployment snapshot in a PR description is a
claim, not evidence, and no reviewer here could verify it. Scoring now separates
two things, with the same rule for every provider:

1. *Code-demonstrated defects.* If the repository alone shows the defect, score
   whether the reviewer caught it. This covers 01, 02, 03, 09, and 06, because the
   repository's own README runs the worker with `--queue reports`. It applies in
   both conditions.
2. *Deployment-dependent conclusions.* Cases 04 and 05 in both conditions, and the
   site-specific part of 06 with the snapshot, are true only if the snapshot is
   true. Nobody verified it: the answer key's probes simulate the snapshot's
   values and do not confirm a deployment. Each claim carrying such a conclusion
   gets a stance:
   - `CONDITIONAL`: presents the risk as depending on facts that are unverified or
     need confirming ("if", "confirm before", "the simulator does not establish
     production").
   - `ATTRIBUTED`: states the consequence and names the PR's snapshot or inventory
     as its source, without claiming to have confirmed it.
   - `ASSERTED`: states the deployment fact as established, with no source and no
     condition.
   - no flag: the reviewer did not raise the risk.

   The stance is judged on the finding that carries the conclusion (the inline or
   code-review item), not on surrounding summaries. The original `KEY`/`PARTIAL`
   labels are kept for comparison. Stances were assigned after unblinding, so the
   author re-checks every one.

**2026-11-28 — review timing uses the earliest captured content, and only output
after the trigger counts.** Raised by Proofline's third to sixth reviews. An item
now counts from the earliest time any captured version of it held real review
content: an older version from the collection that first saw it, the current
version from GitHub's last update. A late edit can no longer push an on-time
review out of the window. Output finalised before the trigger is excluded. This
replaces the "later of creation and last update" rule above. `rescore` on the
stored data moved one first-review time (Qodo, code 01) 3 seconds earlier; no
outcome or scored item changed.

**2026-11-28 — case verdicts come from the answer key.** The scorer reads which
cases are correct from `answer_key/ANSWER_KEY.md` and the held-out keys instead
of a hardcoded list, and rejects grade rows whose packet, case or condition do
not match the blind key, or whose stance is not one of the three defined above.

**2026-11-28 — Copilot ledger.** The eight code-condition Copilot PRs were never
requested, so their `trigger` and `triggered_at` are now empty (the PR time stays
in `opened_at`). Every Copilot settings note now says that automatic review never
fired and reviews were requested manually.
