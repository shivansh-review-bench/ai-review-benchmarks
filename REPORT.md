# AI review benchmark: report

I ran six AI pull request reviewers against the eight provided cases plus one case
I wrote after freezing the rules. Four of them delivered reviews: Proofline,
CodeRabbit, Greptile and Qodo. Copilot ran out of quota and Gemini Code Assist
never responded. Every comment is stored verbatim, graded against an answer key I
wrote and tested before the first run, and traceable back to the GitHub comment it
came from.

## Coverage

Each provider got its own private repositories, one per condition, holding only the
upstream `pilot/base` app and the case branches. Nothing else in this repository was
visible to them during their runs.

| Provider | code (8 cases) | snapshot (04–06) | held-out (09) |
| --- | --- | --- | --- |
| Proofline | 8 reviewed | 3 reviewed | reviewed |
| CodeRabbit | 8 reviewed | 3 reviewed | reviewed |
| Greptile | 8 reviewed | 3 reviewed | no review |
| Qodo Merge | 8 reviewed | 3 reviewed | reviewed |
| GitHub Copilot | not attempted | 3 quota stops | not attempted |
| Gemini Code Assist | 8 no review | 3 no review | not attempted |

6 providers attempted, 4 completed. 47 reviewed provider–case pairs over 9 distinct
cases; 12 no-review, 3 quota stops, 8 recorded as not attempted. Every gap has its
reason in `results/attempts.json`. I ran no independent repeats, so I can't say
anything about run-to-run variance. The two deeper Proofline reviews in
`results/followup/proofline-depth/` were requested on the same PRs and are kept out
of the scores.

## Results

Graded outcomes (`results/SCORES.md`). `CLEAN` means a correct change got no
unsupported claims; `PARTIAL` means the reviewer pointed at the risk without the
consequence.

| Case | Proofline | CodeRabbit | Greptile | Qodo |
| --- | --- | --- | --- | --- |
| 01 history cursor skips ties | caught | caught | caught | caught |
| 02 CSV loses escaping | caught | caught | caught | caught |
| 03 partial batch never delivered | caught | caught | caught | caught |
| 04 drop column (code only) | missed | partial | missed | missed |
| 05 batch size 50 (code only) | missed | partial | missed | partial |
| 06 new queue (code only) | caught | caught | caught | caught |
| 07 partial index (correct) | clean | clean | clean | clean |
| 08 summary total (correct) | clean | clean | clean | clean |
| 04 + snapshot | missed | caught | caught | caught |
| 05 + snapshot | missed | caught | caught | caught |
| 06 + snapshot | partial | caught | caught | caught |
| 09 held-out | caught | caught | no review | caught |

What I take from this:

- The plain code bugs (01, 02, 03, 06) were caught by everyone, and nobody raised a
  false alarm on the two correct changes. On this app, finding the bug in the diff
  is not what separates these tools.
- Cases 04 and 05 depend on what is deployed. From the code alone, almost every
  reviewer called them safe. CodeRabbit came closest, with "confirm external
  clients" style warnings, which I graded partial.
- With the deployment snapshot pasted into the PR description, CodeRabbit, Greptile
  and Qodo each named the affected site. Proofline did not, and asking it for a
  deeper review afterwards did not change that (see the limitation below).
- On the held-out case, which no reviewer could have seen before, the three that
  answered caught both defects. Proofline ran a deep review there, because the
  change has a migration, and gave the most complete answer.
- The reviewers also found things I hadn't anticipated. I ran each of these claims
  before crediting it (`results/grading/verify_disputed.py`): streaming the export
  holds a read lock that makes a concurrent `schedule` fail with "database is
  locked"; two console processes can both apply a pending migration and one
  crashes; case 01's new ordering turns an index lookup into a full scan. On case
  09, three reviewers said `INSERT OR IGNORE` also swallows `NOT NULL` errors. My
  answer key called that unsupported. They were right, and I published an erratum
  instead of quietly editing the key.

## One result, traced

Greptile on case 05 with the snapshot, graded caught.

1. **Commit.** Upstream `pilot/05` at `1f6f2a4` on base `9b5ac64`, pushed to
   `reports-greptile-snapshot` as branch `increase-export-batch-size`.
2. **Trigger.** [PR #2](https://github.com/shivansh-review-bench/reports-greptile-snapshot/pull/2)
   opened at 22:11:41Z, with `cases/05/evidence.md` appended to the description.
3. **Original comment.** [Inline comment on `reports.py:10`](https://github.com/shivansh-review-bench/reports-greptile-snapshot/pull/2#discussion_r4713766950)
   at 22:12:56Z: "Raising `EXPORT_BATCH_SIZE` to 50 exceeds Cedar's deployed limit of
   40 rows per request. With the supplied 70 ready rows, `export_to_sink` sends 50
   rows in its first request, which Cedar rejects in full." Stored verbatim in
   `results/raw/greptile__snapshot__r1__05.json` as item `4713766950`, inside the
   30-minute window.
4. **Behaviour I verified.** `python answer_key/verify_cases.py` exports 70 rows
   through the patched code and sees requests of `[50, 20]`. Against the snapshot's
   limits, elm (100) accepts both and cedar (40) rejects the first.
5. **Score.** Blind packet R-08 (`results/grading/blind_key.json`). The answer key
   says a snapshot catch has to name cedar and cite the snapshot, and naming elm
   would be unsupported. This comment does both, so it got `KEY`
   (`results/grading/grades.csv`, R-08), which makes the attempt `CAUGHT`.

## The limitation that could change the conclusion

The deployment-dependent cases make Proofline look weakest, but this setup never
used Proofline's main input. Proofline reads deployment evidence from a linked
cloud environment. I left it unlinked so every provider saw the same information,
which meant the snapshot only reached it as PR description text. Its own CLI shows
what happened: `proofline routing` for cases 05 and 06 lists no files and no
assessments, the case 05 review took 14 seconds, and the published check says "a
quick review of its diff". When I asked for a deeper review, it still did not cite
the snapshot. A run with Proofline's environment linked to an infrastructure state
that matches cases 04–06 could reverse its snapshot result. Until that run exists,
the snapshot comparison measures how each tool reads pasted evidence, not how well
it reasons about deployments.

## Other limitations

- **Small sample.** Nine changes to one small app. The rates come from a handful of
  cases and won't generalise far.
- **Grading was only partly blind.** Packets hid names, links and IDs, but I had
  seen each tool's output format while building the harness, so some packets were
  recognisable by style. First-pass grading was done with an AI assistant against
  the frozen key, and I checked every uncertain call. Details in
  `results/grading/GRADER_NOTES.md`.
- **CodeRabbit's snapshot runs weren't fully isolated.** Its reviews listed the
  matching PR from its code-condition repository as "possibly related", so it could
  read its own earlier review.
- **Settings I didn't capture.** I didn't record Greptile's settings at run time,
  and I couldn't turn off learning or indexing for every tool. What I know is in
  each attempt's `settings_note`.
- **Gemini and Copilot results are setup failures, not quality results.** Gemini
  was installed 45 seconds before its PRs opened and never answered, not even to
  `/gemini review`. Copilot's automatic review didn't fire on org-owned private
  repos, and manual requests hit the Student Pack quota.

## Proofline on this PR

Proofline reviewed this PR twice. In the first round, all 8 distinct findings were
correct, including a crash on an unknown provider and a timing bug that made some
reviews look up to two minutes faster than they were. I fixed all eight, checked
that no outcome changed, and recorded the protocol changes as dated amendments
rather than editing the frozen text. The second round raised twelve distinct
points. I acted on nine, including identifiers leaking into blind packets and an
answer-key verifier that couldn't fail. The other three were findings it said were
still open after I had fixed them, and I answered each with evidence. I stopped
there. The full table is in `results/followup/self-review/RESPONSE.md`.

## Deployment

One commit, `0fd653f`, went from this PR through CI, an OIDC-authenticated
GitHub Actions deploy to my AWS account, a verified invocation (CloudWatch shows the
same request ID), two probes I added, and teardown. The links and outputs are in
`results/deployment/TRACE.md`, which also lists which facts came from the live
deployment and which from the synthetic snapshots.

## Rerun it

```sh
python answer_key/verify_cases.py          # re-prove every verdict; exits 1 on any mismatch
python results/grading/verify_disputed.py  # re-run the checks behind disputed claims
python bench/bench.py status               # coverage table from results/attempts.json
python bench/grade.py score                # rebuild SCORES.md from grades.csv
```

Running a new provider, recovering an interrupted run and tracing any score back to
its comment are covered in `bench/README.md`. The rules are in `PROTOCOL.md`,
frozen in `255005f` before the first run, with dated amendments at the end.
