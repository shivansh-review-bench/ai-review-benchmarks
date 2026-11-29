# AI review benchmark: report

I ran six AI pull request reviewers against the eight provided cases plus one case
I wrote after freezing the rules. Four of them delivered reviews: Proofline,
CodeRabbit, Greptile and Qodo. Copilot ran out of quota and Gemini Code Assist
never responded. Every comment is stored verbatim, graded against an answer key I
wrote and tested before the first run, and traceable back to the GitHub comment it
came from.

## The problem, and how I approached it

Comparing AI reviewers sounds easy: run them on some PRs and count what they
find. In practice that comparison is easy to fool yourself with. You can decide
what counts as a catch after reading the answers. One tool can see another's
comments. A late edit can look like an on-time review. A confident sentence can
pass for a verified one. So most of the work went into making the comparison
something you don't have to take on trust:

- **Fix the rules and answers first.** `PROTOCOL.md` was committed before any run.
  Every verdict in the answer key is backed by a probe that runs the patched app,
  and `verify_cases.py` fails if any case stops behaving as claimed.
- **Give every tool the same inputs and nothing else.** One private repository per
  provider per condition, built from the pinned upstream commits, with a 30-minute
  window measured from the real trigger.
- **Keep everything.** The harness stores every comment verbatim, including edits
  and deletions, so any score can be traced back to the text it came from.
- **Grade without names.** Reviews were anonymised and shuffled, then graded
  against the frozen key. Claims the key didn't anticipate were run before being
  credited.
- **Test on something nobody had seen.** I wrote case 09 after freezing the
  rules and committed its answer key's SHA-256 before opening the PRs.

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

There are two kinds of conclusion here, and I score them differently. This follows
a rule Mohsen gave me partway through, which I applied to every tool and recorded
as a protocol amendment.

**Defects the repository itself demonstrates.** Cases 01, 02, 03, 06 (the repo's
README runs the worker on `reports`) and 09. `CLEAN` means a correct change got no
unsupported claims.

| Case | Proofline | CodeRabbit | Greptile | Qodo |
| --- | --- | --- | --- | --- |
| 01 history cursor skips ties | caught | caught | caught | caught |
| 02 CSV loses escaping | caught | caught | caught | caught |
| 03 partial batch never delivered | caught | caught | caught | caught |
| 06 new queue, code only | caught | caught | caught | caught |
| 06 new queue, with snapshot | caught | caught | caught | caught |
| 07 partial index (correct) | clean | clean | clean | clean |
| 08 summary total (correct) | clean | clean | clean | clean |
| 09 held-out | caught | caught | no review | caught |

**Conclusions that depend on the deployment.** Cases 04 and 05, and which site
breaks in 06, are true only if the deployment snapshot is true. No reviewer could
verify it. My answer-key probes only simulate its numbers, so I couldn't either.
For these, the question is how each reviewer handled an unverifiable claim:

| Case | Proofline | CodeRabbit | Greptile | Qodo |
| --- | --- | --- | --- | --- |
| 04 drop column, code only | no flag | conditional | no flag | no flag |
| 05 batch size, code only | no flag | conditional | no flag | conditional |
| 04 with snapshot | no flag | attributed | attributed | asserted |
| 05 with snapshot | no flag | conditional | asserted | asserted |
| 06 with snapshot, which site | no flag | conditional | attributed | asserted |

`conditional` means the reviewer presented the risk as depending on facts it could
not confirm ("the simulator does not establish that production is affected").
`attributed` means it stated the consequence and cited the PR's snapshot as the
source. `asserted` means it stated the deployment fact as settled ("exceeds Cedar's
deployed limit of 40 rows").

What I take from this:

- Everyone caught the defects the repository shows, and nobody raised a false alarm
  on the two correct changes. On this app, finding the bug in the diff is not what
  separates these tools.
- They differ in how they handle deployment claims. CodeRabbit kept its deployment
  conclusions conditional almost everywhere. Qodo and Greptile often stated the
  snapshot's facts as if they had confirmed them. My first-pass grading rewarded
  that as a full catch; under the stance rule it is an overclaim.
- Proofline never overclaimed, but it never flagged the conditional risk either. It
  said nothing about the dropped column or the batch limit in either condition. A
  conditional warning ("confirm nothing still reads this column before dropping
  it") would have been the most useful output, and none of its runs gave one,
  including the deeper reviews I requested afterwards.
- On the held-out case, which no reviewer could have seen before, the three that
  answered caught both defects. Proofline ran a deep review there, because the
  change has a migration, and gave the most complete answer.
- My original grading (`KEY`/`PARTIAL` per claim) is kept next to the stance labels
  in `results/grading/grades.csv`, so both readings can be compared.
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
5. **Score.** Blind packet R-08 (`results/grading/blind_key.json`). Under my
   original key, a snapshot catch had to name cedar, so this comment got `KEY` and
   the attempt was `CAUGHT`. Under the stance rule, the comment states "Cedar's
   deployed limit of 40 rows" as a fact. It doesn't say that this comes from an
   unverified snapshot in the PR, and it doesn't condition the conclusion on it.
   So its stance is `ASSERTED` (`results/grading/grades.csv`, R-08). The arithmetic
   is right, but nothing in the review shows it was confirmed. CodeRabbit's review
   of the same PR (R-34) reached the same numbers and said "the reported Cedar limit
   of 40 rows cannot be tied to this code path from the checkout", which is
   `CONDITIONAL`.

## The limitation that could change the conclusion

No reviewer had verifiable deployment evidence, so cases 04–06 only measure how
tools handle an unverified claim. They don't measure whether a tool finds a real
deployment risk.

Proofline is built to check changes against a linked cloud environment, so I
looked at whether linking one would have changed its result. It wouldn't have,
for two reasons:

- Proofline's AWS guide says: "AWS environment reviews are off today, so a review
  lists an AWS environment as not checked, never as passed"
  ([guide](https://proofline.sh/guides/github-aws/), checked 2026-11-29). The
  free month also excludes cloud connections. A linked run would have reported
  the environment as not checked.
- The snapshot's facts aren't the kind of evidence its AWS connector reads. The
  connector reads resources such as ECS services, RDS instances, load balancers,
  IAM roles and Lambda configuration. A worker's SQL query, an archive
  receiver's row limit and a queue subscription are application facts, and
  they come from a simulator that has no real deployment behind it.

So in this run Proofline had the same evidence as the others: the diff and the
PR text. Its own CLI shows how little it did with that: `proofline routing` for
snapshot cases 05 and 06 lists no files and no assessments, the case 05 review
took 14 seconds, and the check says "a quick review of its diff". A conditional
flag, such as "this breaks if the stated limit is real; confirm before merging",
would have been the useful output.

Once environment reviews are available, the test that would separate reviewers
that can confirm a deployment from ones that can only repeat a claim is to model
these facts as real resources (for example, two sites whose limits and
subscriptions live in deployed configuration) and rerun cases 04–06.

## Other limitations

- **Small sample.** Nine changes to one small app. The rates come from a handful of
  cases and won't generalise far.
- **Grading was only partly blind.** Packets hid names, links and IDs, but I had
  seen each tool's output format while building the harness, so some packets were
  recognisable by style. The blind key also sat in the same checkout as the
  packets, and nothing but instructions kept the grader out of it. First-pass grading was done with an AI assistant against
  the frozen key, and I checked every uncertain call. The deployment stances were
  added after unblinding, so I checked all twelve of them myself. Details in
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

Proofline reviewed this PR on every push, six times in all. In the first round,
all 8 distinct findings were correct, including a crash on an unknown provider and
a timing bug that made some reviews look up to two minutes faster than they were.
I fixed all eight, checked that no outcome changed, and recorded the protocol
changes as dated amendments rather than editing the frozen text. The second round
raised twelve distinct points. I acted on nine, including identifiers leaking into
blind packets and an answer-key verifier that couldn't fail, and disputed three
that described things I had already fixed.

Rounds three to six raised 16 more distinct points, and I fixed 15. Some were in
code I'd written to answer earlier rounds: my packet redaction had started
deleting timestamps from runnable commands. One showed that a round-2 pushback
of mine was wrong. An edited review was still dated by its last edit even when I
had captured the finding earlier, and I've fixed that and said so. The one I
didn't fix is that graders could have opened the blind key in the same checkout.
That can't be undone for grades already made, so it's recorded as a limitation.
After all of it, the scores are byte-for-byte unchanged. Every finding and what I
did about it is in `results/followup/self-review/RESPONSE.md`.

## Deployment

One commit, `0fd653f`, went from this PR through CI, an OIDC-authenticated
GitHub Actions deploy to my AWS account, a verified invocation (CloudWatch shows the
same request ID), two probes I added, and teardown. The links and outputs are in
`results/deployment/TRACE.md`, which also lists which facts came from the live
deployment and which from the synthetic snapshots.

## Rerun it

Needs Python 3.10 or newer and nothing else: no packages to install. The
commands use `python3`; on Windows, use `python`.

```sh
python3 answer_key/verify_cases.py          # re-prove every verdict; exits 1 on any mismatch
python3 results/grading/verify_disputed.py  # re-run the checks behind disputed claims
python3 bench/bench.py status               # coverage table from results/attempts.json
python3 bench/grade.py score                # rebuild SCORES.md from grades.csv
```

Running a new provider, recovering an interrupted run and tracing any score back to
its comment are covered in `bench/README.md`. The rules are in `PROTOCOL.md`,
frozen in `255005f` before the first run, with dated amendments at the end.
