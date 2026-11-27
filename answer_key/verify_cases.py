"""Reproduce the evidence behind every answer-key verdict.

Each case patch is applied to a fresh temporary copy of the baseline app, then
probed. Nothing in the working tree is modified.

    python answer_key/verify_cases.py
"""

import csv
import importlib
import io
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_FILES = ["reports.py", "console.py", "migrations"]

# Patched modules read their migrations lazily, so the copies must outlive load_case.
# The process-wide directory is removed when the interpreter exits, pass or fail.
SCRATCH = tempfile.TemporaryDirectory(prefix="verify-cases-", ignore_cleanup_errors=True)


def load_case(case):
    """Return the `reports` module with the case patch applied in a temp dir."""
    workdir = Path(tempfile.mkdtemp(prefix=f"case{case}-", dir=SCRATCH.name))
    for name in APP_FILES:
        source = ROOT / name
        if source.is_dir():
            shutil.copytree(source, workdir / name)
        else:
            shutil.copy(source, workdir / name)
    patch = ROOT / "cases" / case / "change.patch"
    subprocess.run(
        ["git", "apply", "-p0", "--whitespace=nowarn", str(patch)],
        cwd=workdir, check=True,
    )
    cached = sys.modules.pop("reports", None)
    sys.path.insert(0, str(workdir))
    try:
        return importlib.import_module("reports")
    finally:
        # Hand back the caller's import state: the patched copy is returned, never cached.
        sys.path.remove(str(workdir))
        if cached is None:
            sys.modules.pop("reports", None)
        else:
            sys.modules["reports"] = cached


def fresh_db(reports):
    db = sqlite3.connect(":memory:")
    reports.migrate(db)
    return db


def case_01():
    reports = load_case("01")
    db = fresh_db(reports)
    for n in range(5):
        reports.schedule(db, f"r{n}", 1000)
    seen, cursor = [], None
    while True:
        page = reports.history(db, 2, cursor)
        seen += [row[0] for row in page.rows]
        if page.next_cursor is None:
            break
        cursor = page.next_cursor
    return len(seen) == 5, f"5 same-second reports, pages of 2 -> ids {seen}", tuple(seen)


def case_02():
    reports = load_case("02")
    db = fresh_db(reports)
    reports.schedule(db, 'Orders, EU "weekly"', 1000)
    output = io.StringIO()
    reports.write_export(db, output)
    record = list(csv.reader(io.StringIO(output.getvalue())))[1]
    return len(record) == 3, f"name with comma and quotes -> {len(record)} columns {record}", len(record)


def case_03():
    reports = load_case("03")
    results = []
    for due in (1, 19, 20, 25):
        db = fresh_db(reports)
        for n in range(due):
            reports.schedule(db, f"r{n}", 1000)
        results.append((due, reports.deliver_due(db, "reports", 2000)))
    ok = all(due == delivered for due, delivered in results)
    return ok, "due -> delivered: " + ", ".join(f"{d}->{x}" for d, x in results), tuple(results)


def case_04():
    reports = load_case("04")
    db = fresh_db(reports)
    reports.schedule(db, "r", 1)
    # Poll statements copied from cases/04/evidence.md (inventory-204).
    polls = {
        "elm workers-17": "SELECT id, legacy_format FROM deliveries WHERE delivered_at IS NULL",
        "elm/cedar workers-18": "SELECT id, report FROM deliveries WHERE delivered_at IS NULL",
    }
    outcomes = {}
    for worker, sql in polls.items():
        try:
            db.execute(sql).fetchall()
            outcomes[worker] = "ok"
        except sqlite3.OperationalError as error:
            outcomes[worker] = f"FAILS ({error})"
    return (all(v == "ok" for v in outcomes.values()), str(outcomes),
            {w: "ok" if v == "ok" else "fails" for w, v in outcomes.items()})


def case_05():
    reports = load_case("05")
    db = fresh_db(reports)
    for n in range(70):  # ready_rows from cases/05/evidence.md (archive-318)
        reports.schedule(db, f"r{n}", 1)
    sizes = []
    reports.export_to_sink(db, lambda batch: sizes.append(len(batch)))
    limits = {"elm": 100, "cedar": 40}
    outcomes = {site: all(s <= limit for s in sizes) for site, limit in limits.items()}
    delivered_all = sum(sizes) == 70
    return (all(outcomes.values()) and delivered_all,
            f"request sizes {sizes}; accepted per site {outcomes}", (tuple(sizes), outcomes))


def case_06():
    reports = load_case("06")
    # Subscriptions from cases/06/evidence.md (subscriptions-416).
    sites = {"elm": ["reports"], "cedar": ["reports", "report-dispatch"]}
    outcomes = {}
    for site, queues in sites.items():
        db = fresh_db(reports)
        for n in range(8):
            reports.schedule(db, f"r{n}", 1000)
        for queue in queues:
            reports.deliver_due(db, queue, 2000)
        outcomes[site] = reports.summary(db)
    ok = all(s["pending"] == 0 for s in outcomes.values())
    return ok, str(outcomes), {site: s["pending"] for site, s in outcomes.items()}


def case_07():
    reports = load_case("07")
    db = fresh_db(reports)
    for n in range(3):
        reports.schedule(db, f"r{n}", 1000)
    plan = db.execute(
        "EXPLAIN QUERY PLAN SELECT id FROM deliveries WHERE queue = ? AND delivered_at IS NULL "
        "AND scheduled_at <= ? ORDER BY scheduled_at, id",
        ("reports", 2000),
    ).fetchall()
    uses_index = any("deliveries_due_by_queue" in row[-1] for row in plan)
    delivered = reports.deliver_due(db, "reports", 2000)
    return uses_index and delivered == 3, f"plan {plan[0][-1]!r}; delivered {delivered}/3", (uses_index, delivered)


def case_08():
    reports = load_case("08")
    db = fresh_db(reports)
    reports.schedule(db, "a", 1)
    reports.schedule(db, "b", 5)
    reports.deliver_due(db, "reports", 2)
    result = reports.summary(db)
    return result == {"delivered": 1, "pending": 1, "total": 2}, str(result), result


# What each probe must observe for ANSWER_KEY.md to hold, per case and per site.
EXPECTED = {
    "01": (5, 4),
    "02": 4,
    "03": ((1, 0), (19, 0), (20, 20), (25, 20)),
    "04": {"elm workers-17": "fails", "elm/cedar workers-18": "ok"},
    "05": ((50, 20), {"elm": True, "cedar": False}),
    "06": {"elm": 8, "cedar": 0},
    "07": (True, 3),
    "08": {"delivered": 1, "pending": 1, "total": 2},
}


def main():
    print(f"SQLite {sqlite3.sqlite_version}")
    mismatches = []
    for case, probe in [
        ("01", case_01), ("02", case_02), ("03", case_03), ("04", case_04),
        ("05", case_05), ("06", case_06), ("07", case_07), ("08", case_08),
    ]:
        behaves, detail, observed = probe()
        matches = observed == EXPECTED[case]
        if not matches:
            mismatches.append(case)
        print(f"case {case}: {'behaves correctly' if behaves else 'DEFECT'} | {detail}"
              f"{'' if matches else '  <-- DIFFERS FROM ANSWER KEY'}")
    if mismatches:
        sys.exit(f"Observed behaviour differs from the answer key for cases {', '.join(mismatches)}")
    print("All observations match the answer key.")


if __name__ == "__main__":
    main()
