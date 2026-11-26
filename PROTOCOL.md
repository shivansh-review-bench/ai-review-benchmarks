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
