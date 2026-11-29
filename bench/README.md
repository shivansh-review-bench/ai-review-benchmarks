# Operating the benchmark

Everything runs with Python 3.10+ and an authenticated GitHub CLI (`gh auth status`).
The rules the harness enforces are in [PROTOCOL.md](../PROTOCOL.md); the expected
answers are in [answer_key/ANSWER_KEY.md](../answer_key/ANSWER_KEY.md).

## Layout

| Path | Purpose |
| --- | --- |
| `bench/bench.py` | Creates run repositories, opens case PRs, collects reviews, records outcomes. |
| `bench/providers.json` | One entry per reviewer: trigger, progress markers, failure markers, setup notes. |
| `bench/grade.py` | Exports anonymised packets for blind grading and scores the filled sheet. |
| `results/attempts.json` | One record per provider × case × condition × run. The source of truth. |
| `results/raw/` | Every reviewer comment, review, inline comment and check run, verbatim, with earlier versions. |
| `results/grading/` | Blind packets, the blind key, `grades.csv`, grader notes and disputed-claim probes. |
| `results/SCORES.md` | Generated scores. |

## Run a provider

```sh
python bench/bench.py setup   --provider NAME --condition code      # private run repo, pinned commits
# install the reviewer on reports-NAME-code only (Only select repositories)
python bench/bench.py open    --provider NAME --condition code --settings-note "plan and settings seen"
python bench/bench.py collect --provider NAME                       # repeat until nothing is PENDING
python bench/bench.py status
```

Use `--condition snapshot` for cases 04–06 with the deployment snapshot in the PR
description. Each condition gets its own repository, so a reviewer never sees the
other condition's PRs. Wait a few minutes after installing an app before opening
PRs; one provider ignored PRs opened 45 seconds after installation.

## Add the next provider

1. Add an entry to `bench/providers.json`:
   ```json
   "newtool": {
     "display_name": "New Tool",
     "trigger_comment": null,
     "in_progress_markers": [],
     "setup": "How to install it on the run repositories only."
   }
   ```
   - `trigger_comment`: text to post on each PR if the tool only reviews on command.
   - `trigger_event: "review_requested"`: for tools requested as a reviewer by hand;
     the window then starts at that timeline event instead of PR creation.
   - `in_progress_markers`: text that appears only in a "review running" placeholder.
   - `failure_markers`: `{"QUOTA": ["text"]}` for messages that mean the tool refused.
2. Run one case, then inspect `results/raw/newtool__code__r1__01.json`. If the first
   comment is a placeholder or an error, add its marker and run `collect` again.
3. Run the rest of the batch.

## Recover from an interrupted run

Every command is idempotent. `setup` skips an existing repository, `open` skips
recorded attempts and adopts a PR that exists on GitHub but missed the record,
and `collect` resumes from `results/attempts.json`, which is written atomically.
GitHub reads retry with backoff. A window that closed before the last
collection is not downloaded again; `collect --refresh` forces it.

When a provider stops for its own reasons, record it instead of retrying:

```sh
python bench/bench.py mark --attempt NAME/code/r1/03 --outcome QUOTA --note "what the provider said"
```

`mark --outcome` accepts `QUOTA`, `ERROR`, `NO_REVIEW` and `NOT_ATTEMPTED`.
`collect` sets `PENDING`, `REVIEWED` and `NO_REVIEW` itself from the review window,
and sets `QUOTA` or `ERROR` when a provider posts one of its `failure_markers`.

After changing a timing rule, `python bench/bench.py rescore` re-applies it to the
stored raw reviews without contacting GitHub and prints every attempt whose
first-review time, scored items or outcome changed.

## Repeat a run

`--run r2` creates `reports-NAME-CONDITION-r2` and marks its attempts as repeats.
A fresh repository keeps the first run's PRs and comments out of the repeat.

## Grade blind

```sh
python bench/grade.py export     # once; refuses to overwrite a started grades.csv
# fill results/grading/grades.csv without opening blind_key.json
python bench/grade.py score      # validates labels and reasons, unblinds, writes SCORES.md
python bench/grade.py rebuild    # re-render packets under the same blind key after an anonymiser fix
```

## Trace a score back to the original review

1. `results/SCORES.md` gives the outcome for a provider and case.
2. `results/attempts.json`, key `provider/condition/run/case`, gives the PR URL,
   base and head SHAs, trigger time and `scored_item_ids`.
3. `results/raw/provider__condition__run__case.json` holds those items verbatim,
   each with its GitHub URL and any earlier versions.
4. `results/grading/blind_key.json` maps the attempt to its packet; `grades.csv`
   rows for that packet hold the label and the reason for each claim.
