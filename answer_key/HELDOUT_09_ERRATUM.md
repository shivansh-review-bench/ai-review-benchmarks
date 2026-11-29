# Erratum to HELDOUT_09.md

`HELDOUT_09.md` is published exactly as committed (its SHA-256 matches
`HELDOUT_COMMITMENT.txt` from commit `ea1edd4`, pushed 2026-11-27T14:39:12Z, six
minutes before the first held-out PR opened). This erratum records one error in it.

**The key was wrong about `INSERT OR IGNORE` and `NOT NULL`.** It listed "claims that
`INSERT OR IGNORE` hides other constraint errors" as `UNSUPPORTED`, reasoning that
the only other constraint is `NOT NULL` and the console always supplies values.
SQLite's `OR IGNORE` resolution also applies to `NOT NULL`, and the console is not
the only caller: `aws/handler.py` passes `event["report"]` straight from the
invocation payload, where JSON `null` becomes `None`.

All three reviewers that answered (R-45, R-46, R-47) made this claim. Running it
(`results/grading/verify_disputed.py`):

| Code | `schedule(db, None, 1)` |
| --- | --- |
| baseline | `IntegrityError: NOT NULL constraint failed: deliveries.report` |
| case 09 | returns `0`, inserts no row, raises nothing |

The claim is graded `VALID_EXTRA`. The verdict for case 09 (defect) and both key
claims are unaffected.
