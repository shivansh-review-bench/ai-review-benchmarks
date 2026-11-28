# Grader notes

## Who graded

First pass: an AI assistant (Claude) graded the 44 original packets and the 3
held-out packets blind, with provider
names and links stripped and packets shuffled, against the frozen
`answer_key/ANSWER_KEY.md`. The blind key was not opened until every packet had
a grade. Second pass: the author reviews every row, and in particular the six
rows marked `uncertain`, and records agreement or a changed label in the
`second_reader` column.

## How blind the grading really was

The blinding was partial, and the scores should be read with that in mind:

- Packets hid provider names, handles and links, and were shuffled. Proofline's
  second review of the submission PR found that they still carried run IDs,
  commit hashes and related-PR references that also appear in `results/raw`, so
  a grader could have looked an author up. They are now redacted
  (`python bench/grade.py rebuild`; 25 packets changed, review prose unchanged).
- That redaction went too far: it treated decimal timestamps in runnable
  examples (`schedule "Weekly orders" 1700000000`) as commit hashes. Proofline's
  later reviews caught it. Only tokens containing a hex letter, or prefixes of a
  commit this benchmark used, are redacted now. A check over all 47 packets
  finds no surviving hash. After this rebuild every review body is also quoted
  in a literal block, so a reviewer's own headings cannot pass as packet
  structure. The restored numbers are command arguments in R-24, R-28 and R-33,
  and no label depended on them.
- The grading checkout also held `blind_key.json` and `results/raw`. The grader
  was told not to open them, but nothing enforced it. A rerun should give the
  grader only the packets and the sheet, in a separate workspace, until labels
  are locked. This can't be fixed after the fact, so it stays a limitation.
- Reviewer text is untrusted input to an AI grader and could in principle try to
  steer it. Packets now say so above the quoted items. In this run the author
  re-checked every uncertain row and every stance, and no label rests on
  anything but the frozen key.
- More importantly, the first grader had already seen each provider's raw output
  format while debugging the harness (progress placeholders, "no issues found"
  banners, "quick review" wording), so several packets were recognisable by
  style even without identifiers.
- Mitigations: every label is tied to a rule in the frozen answer key, claims
  outside the key were settled by running code, and the author re-checked the
  uncertain calls. A future run should use a grader who has not seen raw output.

## Rules applied consistently

- Only claims that something is wrong are graded; walkthroughs and summaries
  that restate a finding are `DUPLICATE`.
- A packet with no defect claim gets one `NONE` row. On a case the answer key marks
  correct (07, 08) that is `CLEAN`; elsewhere it is `MISSED`.
- A risk mentioned in passing while the reviewer still calls the change safe is
  `PARTIAL` (R-15, R-20, R-36).
- In the snapshot condition a catch must name the affected site from the
  snapshot. A correct code-level catch that ignores the snapshot is `PARTIAL`
  (R-41).
- Claims outside the key were checked by running them
  (`results/grading/verify_disputed.py`) before being labelled `VALID_EXTRA`.

## Uncertain calls for the second reader

| Packet | Call | Why uncertain |
| --- | --- | --- |
| R-02 | KEY | Right mechanism, but called it a non-blocking docs fix. |
| R-07 | VALID_EXTRA | Index-build lock risk is real but generic and not measured at scale. |
| R-15 | PARTIAL | Mentions the external batch limit, then calls the change safe. |
| R-20 | PARTIAL | Same pattern as R-15, inside a risk template. |
| R-34 | KEY | Names cedar and the 40-row limit, but posts no actionable comment. |
| R-36 | PARTIAL | Asks to confirm external clients, without saying they would fail. |

## Observations found while grading (after unblinding)

1. **Isolation leak (CodeRabbit).** In two snapshot-condition reviews (R-10,
   R-34) CodeRabbit listed "Possibly related PRs" pointing at the matching PR in
   `reports-coderabbit-code`. CodeRabbit indexes every repository its
   installation can see, so its snapshot runs could read its own earlier
   code-condition PR and review. The snapshot results for CodeRabbit are
   therefore not fully independent. Fix for a rerun: one installation (or one
   organisation) per condition.
2. **Proofline review depth.** Proofline chose its own depth: a "quick review of
   its diff" on 8 of 11 PRs, and a Deep Review only on the two migration cases
   (04 code, 04 snapshot, 07). Both snapshot misses on 05 and 06 were quick
   reviews, and its environment was not linked, so the deployment snapshot only
   reached it as PR text. Its weaker snapshot score may measure triage depth and
   input channel rather than reasoning ability. A repeat that requests the deeper
   review would test this.
