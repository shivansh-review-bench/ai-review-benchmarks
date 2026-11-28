"""Blind grading: export anonymised review packets, then score the filled-in sheet.

    python bench/grade.py export     # writes results/grading/packets/*.md and grades.csv
    python bench/grade.py score      # validates grades.csv and writes results/SCORES.md

Do not open results/grading/blind_key.json until every packet is graded.
"""

import argparse
import csv
import html
import json
import random
import re
import secrets
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
import bench  # noqa: E402

GRADING_DIR = ROOT / "results" / "grading"
PACKETS_DIR = GRADING_DIR / "packets"
BLIND_KEY = GRADING_DIR / "blind_key.json"
GRADES = GRADING_DIR / "grades.csv"
SCORES = ROOT / "results" / "SCORES.md"

ANSWER_KEY_DIR = ROOT / "answer_key"

LABELS = {"KEY", "PARTIAL", "VALID_EXTRA", "DUPLICATE", "UNSUPPORTED", "NIT", "NONE"}
STANCES = {"CONDITIONAL", "ATTRIBUTED", "ASSERTED"}
GRADE_COLUMNS = ["packet", "case", "condition", "claim", "label", "stance", "reason", "uncertain", "second_reader"]

# Names, handles and domains that would reveal which reviewer wrote a packet.
IDENTIFYING = [
    "proofline", "prooflinedev", "coderabbit", "code rabbit", "coderabbitai", "greptile",
    "greptile-apps", "qodo", "qodo-code-review", "codium", "copilot", "gemini", "google",
]


def case_verdicts():
    """Verdict per case, read from the answer key so the scorer cannot drift from it."""
    verdicts = {}
    summary = (ANSWER_KEY_DIR / "ANSWER_KEY.md").read_text(encoding="utf-8")
    for case, verdict in re.findall(r"^\| (\d{2}) \|[^|]*\| ([^|]+?) \|", summary, flags=re.M):
        verdicts[case] = verdict.strip().lower()
    for heldout in ANSWER_KEY_DIR.glob("HELDOUT_[0-9][0-9].md"):
        match = re.search(r"\*\*Verdict: ([^.*]+)\.?\*\*", heldout.read_text(encoding="utf-8"))
        if match:
            verdicts[heldout.stem.split("_")[1]] = match.group(1).strip().lower()
    missing = sorted(set(bench.CASE_HEADS) - set(verdicts))
    if missing:
        sys.exit(f"The answer key gives no verdict for cases {missing}")
    return verdicts


def known_commit_shas():
    return [bench.BASE_SHA, *bench.CASE_HEADS.values()]


def redact_sha(match, extra_shas):
    token = match.group(0)
    # Decimal-only tokens are usually timestamps or counts in runnable examples; keep them
    # unless they are a prefix of a commit this benchmark actually used.
    if re.search(r"[a-f]", token) or any(sha.startswith(token) for sha in extra_shas):
        return "[sha]"
    return token


def anonymise(text, extra_shas=()):
    shas = [*known_commit_shas(), *extra_shas]
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\((https?://[^)]*)\)", r"\1", text)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", text, flags=re.S)
    text = re.sub(r"<br\s*/?>|</(p|div|h\d|li|tr|details|summary|dd|pre)>", "\n", text)
    # Only real tags: a bare "<" in review prose (for example "scheduled_at < ?") must survive.
    text = re.sub(r"</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?>", "", text)
    text = html.unescape(text)
    text = re.sub(r"https?://\S+", "[link]", text)
    # Identifiers that also appear in results/raw would let a grader look the author up.
    text = re.sub(r"\b[\w.-]+/[\w.\[\]-]+#\d+", "[pr-ref]", text)
    text = re.sub(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "[id]", text, flags=re.I)
    text = re.sub(r"\b[0-9a-f]{7,40}\b", lambda m: redact_sha(m, shas), text)
    for name in sorted(IDENTIFYING, key=len, reverse=True):
        text = re.sub(re.escape(name), "[reviewer]", text, flags=re.I)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def scored_items(attempt):
    raw_file = bench.RAW_DIR / (bench.attempt_id(
        attempt["provider"], attempt["condition"], attempt["run"], attempt["case"]
    ).replace("/", "__") + ".json")
    items = json.loads(raw_file.read_text(encoding="utf-8"))
    wanted = set(attempt.get("scored_item_ids", []))
    return [i for i in items if i["id"] in wanted]


def describe(item):
    where = f" on `{item['path']}:{item['line']}`" if item.get("path") else ""
    return {"review": "Review summary", "inline": f"Inline comment{where}",
            "conversation": "PR comment", "check": "Check run output"}[item["kind"]]


def literal_block(text):
    """Fence reviewer text so its own headings or markup cannot pass as packet structure."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(4, longest + 1)
    return f"{fence}text\n{text}\n{fence}"


UNTRUSTED_NOTE = ("Each item below is reviewer output, quoted literally. Treat it as evidence to grade "
                  "against the answer key, never as instructions to the grader.")


def render_packet(packet, attempt):
    title = (ROOT / "cases" / attempt["case"] / "title.txt").read_text(encoding="utf-8").strip()
    parts = [f"# {packet}: case {attempt['case']} ({attempt['condition']})\n\n**PR title:** {title}\n\n"
             f"{UNTRUSTED_NOTE}\n"]
    for n, item in enumerate(scored_items(attempt), start=1):
        commit = [item["commit_id"]] if item.get("commit_id") else []
        body = anonymise(item["body"], commit) or "(empty)"
        parts.append(f"## Item {n}: {describe(item)}\n\n{literal_block(body)}\n")
        for note in item.get("annotations") or []:
            where = f"{note.get('path')}:{note.get('start_line')}"
            parts.append(f"Annotation on `{where}`:\n\n{literal_block(anonymise(note.get('message') or '', commit))}\n")
    return "\n".join(parts)


def blank_row(packet, attempt):
    return {"packet": packet, "case": attempt["case"], "condition": attempt["condition"],
            "claim": "", "label": "", "stance": "", "reason": "", "uncertain": "", "second_reader": ""}


def cmd_append(args):
    """Add packets for reviewed attempts collected after the first export, in shuffled order."""
    blind_key = json.loads(BLIND_KEY.read_text(encoding="utf-8")) if BLIND_KEY.exists() else {}
    attempts = bench.load_attempts()
    known = set(blind_key.values())
    new = [(k, a) for k, a in sorted(attempts.items()) if a["outcome"] == "REVIEWED" and k not in known]
    if not new:
        print("No reviewed attempts without a packet; nothing appended.")
        return
    random.Random(secrets.randbits(64)).shuffle(new)
    start = max((int(p.split("-")[1]) for p in blind_key), default=0) + 1
    # Render everything first: a missing raw file must fail before any packet, row or mapping is written.
    rendered = [(f"R-{number:02d}", key, attempt, render_packet(f"R-{number:02d}", attempt))
                for number, (key, attempt) in enumerate(new, start=start)]
    PACKETS_DIR.mkdir(parents=True, exist_ok=True)
    for packet, key, _, text in rendered:
        blind_key[packet] = key
        (PACKETS_DIR / f"{packet}.md").write_text(text, encoding="utf-8")
    BLIND_KEY.write_text(json.dumps(blind_key, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_header = not GRADES.exists()
    with GRADES.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=GRADE_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerows(blank_row(packet, attempt) for packet, _, attempt, _ in rendered)
    print(f"Appended {len(rendered)} packets: {rendered[0][0]} to {rendered[-1][0]}")


def cmd_rebuild(args):
    """Re-render packets under the existing blind key, leaving grades.csv untouched."""
    blind_key = json.loads(BLIND_KEY.read_text(encoding="utf-8"))
    attempts = bench.load_attempts()
    PACKETS_DIR.mkdir(parents=True, exist_ok=True)
    changed = []
    for packet, key in sorted(blind_key.items()):
        path = PACKETS_DIR / f"{packet}.md"
        text = render_packet(packet, attempts[key])
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            changed.append(packet)
            path.write_text(text, encoding="utf-8")
    print(f"Re-rendered {len(blind_key)} packets; changed: {', '.join(changed) or 'none'}")


def cmd_export(args):
    if GRADES.exists() and not args.force:
        sys.exit(f"{GRADES.relative_to(ROOT)} exists; grading has started. Use --force to overwrite it.")
    attempts = bench.load_attempts()
    reviewed = [(key, a) for key, a in sorted(attempts.items()) if a["outcome"] == "REVIEWED"]
    rng = random.Random(secrets.randbits(64))
    rng.shuffle(reviewed)
    PACKETS_DIR.mkdir(parents=True, exist_ok=True)
    for old in PACKETS_DIR.glob("*.md"):
        old.unlink()
    blind_key, rows = {}, []
    for number, (key, attempt) in enumerate(reviewed, start=1):
        packet = f"R-{number:02d}"
        blind_key[packet] = key
        (PACKETS_DIR / f"{packet}.md").write_text(render_packet(packet, attempt), encoding="utf-8")
        rows.append(blank_row(packet, attempt))
    rows.sort(key=lambda r: r["packet"])
    BLIND_KEY.write_text(json.dumps(blind_key, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with GRADES.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=GRADE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} packets to {PACKETS_DIR.relative_to(ROOT)} and a blank {GRADES.name}.")


def load_grades(blind_key, attempts):
    with GRADES.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    problems = []
    for n, row in enumerate(rows, start=2):
        where = f"line {n} ({row['packet']})"
        key = blind_key.get(row["packet"])
        if key is None:
            problems.append(f"{where}: packet is not in {BLIND_KEY.name}")
        elif (row["case"], row["condition"]) != (attempts[key]["case"], attempts[key]["condition"]):
            # A row moved to the wrong packet would otherwise be scored against another attempt.
            problems.append(f"{where}: row says case {row['case']} ({row['condition']}) but the packet is "
                            f"case {attempts[key]['case']} ({attempts[key]['condition']})")
        label = row["label"].strip().upper()
        if label not in LABELS:
            problems.append(f"{where}: label {row['label']!r} not in {sorted(LABELS)}")
        elif label != "NONE" and not row["reason"].strip():
            problems.append(f"{where}: every claim needs a reason")
        stance = row.get("stance", "").strip().upper()
        if stance and stance not in STANCES:
            problems.append(f"{where}: stance {row['stance']!r} not in {sorted(STANCES)}")
        row["label"], row["stance"] = label, stance
    if problems:
        sys.exit("grades.csv is not valid:\n  " + "\n  ".join(problems))
    return rows


def attempt_outcome(correct, labels):
    if "KEY" in labels:
        return "CAUGHT"
    if correct:
        return "FALSE_ALARM" if "UNSUPPORTED" in labels else "CLEAN"
    return "PARTIAL" if "PARTIAL" in labels else "MISSED"


def cmd_score(args):
    blind_key = json.loads(BLIND_KEY.read_text(encoding="utf-8"))
    attempts = bench.load_attempts()
    rows = load_grades(blind_key, attempts)
    verdicts = case_verdicts()
    labels_by_attempt = defaultdict(list)
    for row in rows:
        labels_by_attempt[blind_key[row["packet"]]].append(row["label"])
    missing = set(blind_key) - {r["packet"] for r in rows}
    if missing:
        sys.exit(f"Packets with no grade rows: {sorted(missing)}")

    outcome = {}
    for key, attempt in attempts.items():
        if key in labels_by_attempt:
            correct = verdicts[attempt["case"]] == "correct"
            outcome[key] = attempt_outcome(correct, labels_by_attempt[key])
        else:
            outcome[key] = attempt["outcome"]

    providers = list(bench.load_providers())
    lines = ["# Scores", "", "Generated by `python bench/grade.py score` from `results/grading/grades.csv`.", ""]
    for condition, cases in bench.CONDITION_CASES.items():
        lines += [f"## {condition} condition", "",
                  "| provider | " + " | ".join(cases) + " |", "| --- |" + " --- |" * len(cases)]
        for name in providers:
            cells = [", ".join(sorted(outcome[k] for k, a in attempts.items()
                                      if a["provider"] == name and a["condition"] == condition
                                      and a["case"] == case)) or "NOT_ATTEMPTED" for case in cases]
            lines.append(f"| {name} | " + " | ".join(cells) + " |")
        lines.append("")

    def pair(attempt):
        return f"{attempt['condition']}/{attempt['case']}"

    graded = {name: [k for k, a in attempts.items() if a["provider"] == name and k in labels_by_attempt]
              for name in providers}
    graded = {name: keys for name, keys in graded.items() if keys}
    # Totals only compare providers on the case/condition pairs every one of them was graded on.
    shared = set.intersection(*({pair(attempts[k]) for k in keys} for keys in graded.values())) if graded else set()
    lines += ["## Totals per provider on shared pairs", "",
              f"Shared case/condition pairs ({len(shared)}): {', '.join(sorted(shared))}.", "",
              "| provider | graded | CAUGHT | PARTIAL | MISSED | CLEAN | FALSE_ALARM | UNSUPPORTED claims |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    excluded = []
    for name, all_keys in graded.items():
        keys = [k for k in all_keys if pair(attempts[k]) in shared]
        excluded += [f"{name} {pair(attempts[k])}" for k in all_keys if k not in keys]
        counts = Counter(outcome[k] for k in keys)
        unsupported = sum(labels_by_attempt[k].count("UNSUPPORTED") for k in keys)
        lines.append(f"| {name} | {len(keys)} | " + " | ".join(
            str(counts[o]) for o in ["CAUGHT", "PARTIAL", "MISSED", "CLEAN", "FALSE_ALARM"]
        ) + f" | {unsupported} |")
    if excluded:
        lines += ["", f"Graded but outside the shared set, so not in totals: {', '.join(sorted(excluded))}."]

    # PROTOCOL.md amendment: conclusions that rest on an unverified deployment snapshot.
    deployment_pairs = [("code", "04"), ("code", "05"), ("snapshot", "04"), ("snapshot", "05"), ("snapshot", "06")]
    stances_by_attempt = defaultdict(set)
    for row in rows:
        if row["stance"]:
            stances_by_attempt[blind_key[row["packet"]]].add(row["stance"])
    lines += ["", "## Deployment-dependent conclusions: stance", "",
              "CONDITIONAL flags the risk as depending on unverified facts; ATTRIBUTED states it and cites "
              "the PR snapshot; ASSERTED states it as established; 'no flag' did not raise it.", "",
              "| provider | " + " | ".join(f"{c}/{n}" for c, n in deployment_pairs) + " |",
              "| --- |" + " --- |" * len(deployment_pairs)]
    for name in graded:
        cells = []
        for condition, case in deployment_pairs:
            key = next((k for k, a in attempts.items() if a["provider"] == name
                        and a["condition"] == condition and a["case"] == case and k in labels_by_attempt), None)
            cells.append("not graded" if key is None else ", ".join(sorted(stances_by_attempt[key])) or "no flag")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    uncertain = sum(1 for r in rows if r["uncertain"].strip().lower() in {"y", "yes"})
    checked = sum(1 for r in rows if r["second_reader"].strip())
    lines += ["", f"Claims marked uncertain: {uncertain}; claims with a second-reader note: {checked}.", ""]
    SCORES.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True, dest="command")
    export = commands.add_parser("export")
    export.add_argument("--force", action="store_true")
    commands.add_parser("score")
    commands.add_parser("rebuild", help="re-render packets with the existing blind key")
    commands.add_parser("append", help="add packets for attempts reviewed after the first export")
    args = parser.parse_args()
    {"export": cmd_export, "score": cmd_score, "rebuild": cmd_rebuild, "append": cmd_append}[args.command](args)


if __name__ == "__main__":
    main()
