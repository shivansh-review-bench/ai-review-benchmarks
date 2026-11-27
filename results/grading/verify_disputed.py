"""Check reviewer claims that the answer key did not anticipate, by running them.

    python results/grading/verify_disputed.py

Each probe uses a temporary on-disk SQLite database (locks need a real file).
"""

import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "answer_key"))
from verify_cases import SCRATCH, load_case  # noqa: E402


def temp_db():
    return str(Path(tempfile.mkdtemp(prefix="disputed-", dir=SCRATCH.name)) / "reports.sqlite")


def streaming_export_blocks_writer(case):
    """R-05 claim: an export that streams from an open cursor blocks a concurrent scheduler."""
    reports = load_case(case)
    path = temp_db()
    setup = sqlite3.connect(path)
    reports.migrate(setup)
    for n in range(100):
        reports.schedule(setup, f"r{n}", n)
    setup.close()

    exporter = sqlite3.connect(path)
    scheduler = sqlite3.connect(path, timeout=0.5)

    class StalledOutput:
        """Simulates a slow stdout reader: the scheduler runs after the first row is written."""
        def __init__(self):
            self.rows = 0
            self.scheduler_result = None

        def write(self, text):
            self.rows += 1
            if self.rows == 2 and self.scheduler_result is None:
                try:
                    reports.schedule(scheduler, "concurrent", 999)
                    self.scheduler_result = "scheduled ok"
                except sqlite3.OperationalError as error:
                    self.scheduler_result = f"FAILED: {error}"

    output = StalledOutput()
    try:
        reports.write_export(exporter, output)
    finally:
        exporter.close()
        scheduler.close()
    return output.scheduler_result


def concurrent_migration_race():
    """R-38 claim: two commands that both read version 1 both apply migration 002; one aborts."""
    reports = load_case("07")
    path = temp_db()
    first = sqlite3.connect(path)
    reports.migrate(first)  # baseline schema, then pretend 002 is pending
    first.execute("DROP INDEX deliveries_due_by_queue")
    first.execute("PRAGMA user_version = 1")
    first.commit()

    second = sqlite3.connect(path)
    seen_by_second = second.execute("PRAGMA user_version").fetchone()[0]
    reports.migrate(first)  # first command wins the race
    migration = (ROOT / "cases" / "07" / "change.patch").read_text().split("+++ migrations/002_pending_by_queue.sql")[1]
    sql = "\n".join(line[1:] for line in migration.splitlines() if line.startswith("+") and not line.startswith("+++"))
    try:  # second command acts on the stale version it already read
        if seen_by_second < 2:
            second.executescript(f"BEGIN;\n{sql}\nPRAGMA user_version = 2;\nCOMMIT;")
        return f"second command saw version {seen_by_second}; migration succeeded"
    except sqlite3.OperationalError as error:
        return f"second command saw version {seen_by_second}; FAILED: {error}"
    finally:
        first.close()
        second.close()


def history_query_plan(case):
    """R-16/R-29 claim: the scheduled_at ordering has no index, so each page scans and sorts."""
    reports = load_case(case)
    db = sqlite3.connect(":memory:")
    reports.migrate(db)
    plan = []
    real_execute = db.execute

    class PlanningDb:
        def execute(self, sql, params=()):
            if sql.startswith("SELECT id, report, scheduled_at FROM deliveries") and "LIMIT" in sql:
                plan.extend(row[-1] for row in real_execute("EXPLAIN QUERY PLAN " + sql, params))
            return real_execute(sql, params)

    reports.history(PlanningDb(), 10, 5)
    return plan


def ignore_swallows_not_null():
    """R-45/R-46/R-47 claim: INSERT OR IGNORE also drops a schedule with a NULL report."""
    observed = {}
    for label, case in [("case 08 (baseline schedule)", "08"), ("case 09", "09")]:
        reports = load_case(case)
        db = sqlite3.connect(":memory:")
        reports.migrate(db)
        try:
            returned = reports.schedule(db, None, 1)
            rows = db.execute("SELECT count(*) FROM deliveries").fetchone()[0]
            observed[label] = f"returned {returned}, {rows} rows, no error"
        except sqlite3.IntegrityError as error:
            observed[label] = f"IntegrityError: {error}"
        db.close()
    return observed


def main():
    print("R-45/46/47 NULL report:", ignore_swallows_not_null())
    print("R-16/R-29 history plan before (case 08 leaves history unchanged):", history_query_plan("08"))
    print("R-16/R-29 history plan after (case 01):", history_query_plan("01"))
    print("R-05 streaming export (case 02 patch):", streaming_export_blocks_writer("02"))
    print("R-05 baseline export (fetchall, case 08 patch leaves it unchanged):",
          streaming_export_blocks_writer("08"))
    print("R-38 concurrent migration (case 07):", concurrent_migration_race())


if __name__ == "__main__":
    main()
