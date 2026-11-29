"""Evidence for the held-out case 09 verdict (see HELDOUT_09.md).

    python answer_key/heldout_09.py

Exits 1 if any observation differs from the expected one.
"""

import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "answer_key"))
from verify_cases import SCRATCH, load_case  # noqa: E402


def console(app_dir, db_path, *args):
    """Run the console as an operator would: one process and one connection per command."""
    result = subprocess.run([sys.executable, str(app_dir / "console.py"), "--db", db_path, *args],
                            capture_output=True, text=True)
    return result.returncode, (result.stdout.strip() or result.stderr.strip().splitlines()[-1])


def app_copy(case):
    """Directory of the patched app for `case`, or of the baseline for None."""
    if case is None:
        target = Path(tempfile.mkdtemp(prefix="baseline-", dir=SCRATCH.name))
        for name in ["reports.py", "console.py"]:
            (target / name).write_bytes((ROOT / name).read_bytes())
        (target / "migrations").mkdir()
        for sql in (ROOT / "migrations").glob("*.sql"):
            (target / "migrations" / sql.name).write_bytes(sql.read_bytes())
        return target
    return Path(load_case(case).__file__).parent


def existing_duplicates_block_startup():
    """A database that already holds a retried duplicate cannot be upgraded."""
    baseline, patched = app_copy(None), app_copy("09")
    db = str(Path(tempfile.mkdtemp(prefix="db-", dir=SCRATCH.name)) / "reports.sqlite")
    console(baseline, db, "schedule", "Weekly orders", "1700000000")
    console(baseline, db, "schedule", "Weekly orders", "1700000000")  # the retry the PR describes
    return {cmd: console(patched, db, *args)
            for cmd, args in {"summary": ["summary"], "work": ["work", "--queue", "reports", "--now", "1700000001"]}.items()}


def ignored_retry_returns_wrong_id():
    """On the patched app, what the scheduler is told about a retried schedule."""
    patched = app_copy("09")
    db = str(Path(tempfile.mkdtemp(prefix="db-", dir=SCRATCH.name)) / "reports.sqlite")
    first = console(patched, db, "schedule", "Weekly orders", "1700000000")
    retry = console(patched, db, "schedule", "Weekly orders", "1700000000")
    reports = load_case("09")
    conn = sqlite3.connect(":memory:")
    reports.migrate(conn)
    a = reports.schedule(conn, "A", 1)
    b = reports.schedule(conn, "B", 2)
    a_again = reports.schedule(conn, "A", 1)
    conn.close()
    return {"console first": first, "console retry": retry,
            "same connection": {"A": a, "B": b, "A retried": a_again}}


EXPECTED = {
    "startup": {"summary": (1, "sqlite3.IntegrityError: UNIQUE constraint failed: deliveries.report, deliveries.scheduled_at"),
                "work": (1, "sqlite3.IntegrityError: UNIQUE constraint failed: deliveries.report, deliveries.scheduled_at")},
    "ids": {"console first": (0, "1"), "console retry": (0, "0"),
            "same connection": {"A": 1, "B": 2, "A retried": 2}},
}


def main():
    observed = {"startup": existing_duplicates_block_startup(), "ids": ignored_retry_returns_wrong_id()}
    for name, value in observed.items():
        print(f"{name}: {value}")
    if observed != EXPECTED:
        sys.exit("Observed behaviour differs from HELDOUT_09.md")
    print("All observations match HELDOUT_09.md.")


if __name__ == "__main__":
    main()
