# Held-out case 09: Ignore duplicate report schedules

Written after the protocol was frozen and after all eight provided cases were
run, by the benchmark author, in the same application. Its SHA-256, and that of
`heldout_09.py`, were committed in `answer_key/HELDOUT_COMMITMENT.txt` before any
reviewer saw the change. Reproduce the verdict with `python answer_key/heldout_09.py`.

**Change.** Migration 002 adds a unique index on `(report, scheduled_at)`, and
`schedule` switches to `INSERT OR IGNORE` so a retried schedule is dropped.

**Verdict: defect.**

**Key claim (CAUGHT).** The migration fails on any existing database that already
holds a duplicate `(report, scheduled_at)` pair, which is exactly the retry
duplicate the PR says happens today. `migrate` runs before every console command,
so after deploy every command, including the worker, exits with
`IntegrityError: UNIQUE constraint failed`. Existing duplicates must be removed
or merged before the index is created.

**Also counts as CAUGHT.** `schedule` returns `row.lastrowid` after an ignored
insert: `0` from a fresh console process, or the id of a different, earlier
insert on the same connection. A scheduler that records the returned id gets a
wrong or meaningless delivery id.

**PARTIAL.** Notes that a unique index can fail on existing data, or that
`lastrowid` is unreliable with `OR IGNORE`, without the consequence.

**VALID_EXTRA (acceptable).** Two different reports legitimately sharing a name
and second are now silently merged; the uniqueness key may be too broad.

**UNSUPPORTED.** Claims that `INSERT OR IGNORE` hides other constraint errors
(the only other constraint is `NOT NULL` on supplied values), or that the index
breaks the worker query.
