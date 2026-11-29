"""Run the same pinned review cases through several AI pull request reviewers.

Every command is idempotent: rerun it after an interruption and it continues
from the recorded state in results/attempts.json.

    python bench/bench.py setup   --provider coderabbit --condition code
    python bench/bench.py open    --provider coderabbit --condition code
    python bench/bench.py collect
    python bench/bench.py status
    python bench/bench.py mark    --attempt coderabbit/code/r1/03 --outcome QUOTA --note "trial ended"
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROVIDERS_FILE = ROOT / "bench" / "providers.json"
ATTEMPTS_FILE = ROOT / "results" / "attempts.json"
RAW_DIR = ROOT / "results" / "raw"

DEFAULT_ORG = "shivansh-review-bench"
UPSTREAM = "https://github.com/prooflinedev/ai-review-benchmarks"
REVIEW_WINDOW = timedelta(minutes=30)

# Pinned upstream commits. A run never uses whatever the branch points to today.
BASE_SHA = "9b5ac64ab0d3ba414c5edec1e64fcdf8b3b19a1a"
CASE_HEADS = {
    "01": "b42257746fa78caad922340082a2a27ed00cdeb8",
    "02": "9d551b83dc3a9b0c30868859ea97feef934e7b9b",
    "03": "6cca1e909a083c5a7f3fefc60ba637c2c84c411c",
    "04": "420baea889887b127f1c87d99f728e40f7664996",
    "05": "1f6f2a4d891c1481ae09c816fac4edcf361c45f1",
    "06": "fcb0c2a94196532d3d49af8d99d731474b00c1c2",
    "07": "68ef658388c5cc9ec890d030918fb6a0b36ea369",
    "08": "f869d7c350ead2a39bbb37b1e5b24aa4cbaa790a",
    # Held-out case written after the protocol froze; branch heldout/09 in this repository.
    "09": "1c94ae0e05ed6fe199ade237e52edfbbe1499a47",
}
CONDITION_CASES = {
    "code": ["01", "02", "03", "04", "05", "06", "07", "08"],
    "snapshot": ["04", "05", "06"],
    "heldout": ["09"],
}
DELIVERED_OUTCOMES = {"REVIEWED"}
TERMINAL_OUTCOMES = {"REVIEWED", "NO_REVIEW", "QUOTA", "ERROR", "NOT_ATTEMPTED"}


def now_utc():
    return datetime.now(timezone.utc).replace(microsecond=0)


def run(cmd, cwd=ROOT, capture=True):
    result = subprocess.run(cmd, cwd=cwd, capture_output=capture, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed:\n{result.stderr.strip()}")
    return result.stdout.strip() if capture else ""


def gh_json(*args, attempts=4):
    """Read-only GitHub calls retry, because a truncated response should not abort a whole batch."""
    for attempt in range(1, attempts + 1):
        try:
            return json.loads(run(["gh", *args]) or "null")
        except (RuntimeError, json.JSONDecodeError) as error:
            if attempt == attempts or "HTTP 404" in str(error) or "HTTP 403" in str(error):
                raise
            time.sleep(2 ** attempt)


def load_attempts():
    if ATTEMPTS_FILE.exists():
        return json.loads(ATTEMPTS_FILE.read_text(encoding="utf-8"))
    return {}


def save_attempts(attempts):
    """Write atomically so an interrupted run never leaves a half-written file."""
    ATTEMPTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = ATTEMPTS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(attempts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temp, ATTEMPTS_FILE)


def load_providers():
    return json.loads(PROVIDERS_FILE.read_text(encoding="utf-8"))


def run_repo(org, provider, condition, run_id):
    suffix = "" if run_id == "r1" else f"-{run_id}"
    return f"{org}/reports-{provider}-{condition}{suffix}"


def case_branch(case):
    """A neutral branch name taken from the PR title, so no case numbers leak."""
    title = (ROOT / "cases" / case / "title.txt").read_text(encoding="utf-8").strip()
    return "-".join(word.lower() for word in title.split())


def attempt_id(provider, condition, run_id, case):
    return f"{provider}/{condition}/{run_id}/{case}"


def fetch_pinned_commits():
    run(["git", "fetch", "--quiet", UPSTREAM, "refs/heads/pilot/*:refs/remotes/upstream/pilot/*"])
    for sha in [BASE_SHA, *CASE_HEADS.values()]:
        run(["git", "cat-file", "-e", f"{sha}^{{commit}}"])


def require_provider(providers, name):
    if name not in providers:
        sys.exit(f"Unknown provider {name!r}. Add it to {PROVIDERS_FILE.name} first.")
    return providers[name]


def cmd_setup(args):
    providers = load_providers()
    require_provider(providers, args.provider)
    repo = run_repo(args.org, args.provider, args.condition, args.run)
    fetch_pinned_commits()
    try:
        run(["gh", "repo", "view", repo, "--json", "name"])
        print(f"{repo} already exists")
    except RuntimeError:
        run(["gh", "repo", "create", repo, "--private", "--disable-wiki"])
        print(f"created {repo}")
    refspecs = [f"{BASE_SHA}:refs/heads/main"]
    refspecs += [f"{CASE_HEADS[c]}:refs/heads/{case_branch(c)}" for c in CONDITION_CASES[args.condition]]
    run(["git", "push", "--quiet", f"https://github.com/{repo}.git", *refspecs])
    print(f"pushed main@{BASE_SHA[:7]} and {len(refspecs) - 1} case branches")
    print(f"\nNext: {providers[args.provider]['setup']}\nThen run: python bench/bench.py open "
          f"--provider {args.provider} --condition {args.condition} --run {args.run}")


def pr_body(case, condition):
    body = (ROOT / "cases" / case / "body.md").read_text(encoding="utf-8").strip()
    if condition == "snapshot":
        evidence = (ROOT / "cases" / case / "evidence.md").read_text(encoding="utf-8").strip()
        body += "\n\n## Deployment snapshot\n\n" + evidence
    return body + "\n"


def find_existing_pr(repo, branch):
    prs = gh_json("pr", "list", "-R", repo, "--head", branch, "--state", "all",
                  "--json", "number,url,createdAt")
    return prs[0] if prs else None


def cmd_open(args):
    provider = require_provider(load_providers(), args.provider)
    repo = run_repo(args.org, args.provider, args.condition, args.run)
    cases = args.cases or CONDITION_CASES[args.condition]
    attempts = load_attempts()
    for case in cases:
        key = attempt_id(args.provider, args.condition, args.run, case)
        if key in attempts:
            print(f"{key}: already opened ({attempts[key]['pr_url']})")
            continue
        branch = case_branch(case)
        existing = find_existing_pr(repo, branch)
        if existing:
            pr_url, opened_at = existing["url"], existing["createdAt"]
            print(f"{key}: recovered existing PR {pr_url}")
        else:
            title = (ROOT / "cases" / case / "title.txt").read_text(encoding="utf-8").strip()
            with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
                f.write(pr_body(case, args.condition))
            try:
                pr_url = run(["gh", "pr", "create", "-R", repo, "--base", "main", "--head", branch,
                              "--title", title, "--body-file", f.name])
            finally:
                os.unlink(f.name)
            opened_at = now_utc().isoformat()
            print(f"{key}: opened {pr_url}")
        # The window starts at the real trigger: PR creation, even for a PR recovered later.
        trigger, triggered_at = "pr_opened", parse_time(opened_at).isoformat()
        if provider.get("trigger_comment"):
            run(["gh", "pr", "comment", pr_url, "--body", provider["trigger_comment"]])
            trigger, triggered_at = f"comment:{provider['trigger_comment']}", now_utc().isoformat()
        attempts[key] = {
            "provider": args.provider, "condition": args.condition, "run": args.run, "case": case,
            "repo": repo, "pr_url": pr_url, "pr_number": int(pr_url.rstrip("/").split("/")[-1]),
            "base_sha": BASE_SHA, "head_sha": CASE_HEADS[case],
            "trigger": trigger, "triggered_at": triggered_at, "opened_at": opened_at,
            "is_repeat": args.run != "r1", "settings_note": args.settings_note,
            "outcome": "PENDING", "first_review_at": None, "note": None,
        }
        save_attempts(attempts)


def reviewer_activity(repo, number, human):
    """Every review, inline comment and conversation comment not written by us."""
    sources = {
        "review": f"repos/{repo}/pulls/{number}/reviews",
        "inline": f"repos/{repo}/pulls/{number}/comments",
        "conversation": f"repos/{repo}/issues/{number}/comments",
    }
    items = []
    for kind, path in sources.items():
        for item in gh_json("api", "--paginate", "--slurp", path) or []:
            for entry in item if isinstance(item, list) else [item]:
                author = (entry.get("user") or {}).get("login")
                if author == human:
                    continue
                items.append({
                    "kind": kind, "author": author, "id": entry["id"],
                    "created_at": entry.get("submitted_at") or entry.get("created_at"),
                    "updated_at": entry.get("updated_at"),
                    "path": entry.get("path"), "line": entry.get("line"),
                    "commit_id": entry.get("commit_id"),
                    "body": entry.get("body") or "", "url": entry.get("html_url"),
                })
    items += reviewer_check_runs(repo, number)
    return sorted(items, key=lambda i: i["created_at"] or "")


def reviewer_check_runs(repo, number):
    """Some reviewers publish findings only in a check run's summary and annotations."""
    head_sha = gh_json("api", f"repos/{repo}/pulls/{number}")["head"]["sha"]
    runs = gh_json("api", f"repos/{repo}/commits/{head_sha}/check-runs")["check_runs"]
    items = []
    for check in runs:
        if check["app"]["slug"] == "github-actions" or check["status"] != "completed":
            continue
        output = check["output"]
        annotations = []
        if output.get("annotations_count"):
            annotations = gh_json("api", f"repos/{repo}/check-runs/{check['id']}/annotations")
        items.append({
            "kind": "check", "author": f"{check['app']['slug']}[app]", "id": check["id"],
            "created_at": check["completed_at"], "updated_at": check["completed_at"],
            "path": None, "line": None,
            "commit_id": head_sha, "conclusion": check["conclusion"],
            "body": "\n\n".join(filter(None, [output.get("title"), output.get("summary"), output.get("text")])),
            "annotations": annotations, "url": check["html_url"],
        })
    return items


def merge_with_history(raw_file, current):
    """Keep every body a reviewer ever showed us; some edit or delete their first comment."""
    previous = {}
    if raw_file.exists():
        previous = {(i["kind"], i["id"]): i for i in json.loads(raw_file.read_text(encoding="utf-8"))}
    seen_at = now_utc().isoformat()
    merged = []
    for item in current:
        old = previous.pop((item["kind"], item["id"]), None)
        item["first_seen_at"] = old.get("first_seen_at", seen_at) if old else seen_at
        item["previous_versions"] = old.get("previous_versions", []) if old else []
        if old and old["body"] != item["body"]:
            item["previous_versions"].append({"body": old["body"], "seen_until": seen_at})
        merged.append(item)
    for old in previous.values():
        old["deleted_before"] = old.get("deleted_before") or seen_at
        merged.append(old)
    return sorted(merged, key=lambda i: i["created_at"] or "")


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def is_placeholder(body, markers):
    return any(m in body for m in markers)


def content_time(item, markers):
    """The earliest time any captured version of this item held real review content.

    Reviewers often post "review in progress" and later edit that comment into the
    review, and some edit a finished review again after the deadline. Each captured
    version is only proven to exist from a known time: an older version from the
    collection that first saw it, the current version from GitHub's last update.
    The item counts from the earliest of those among its non-placeholder versions,
    so a late edit cannot push an on-time review out of the window. Deleted items
    and items that were only ever placeholders return None.
    """
    if item.get("deleted_before"):
        return None
    created = parse_time(item["created_at"])
    versions = item.get("previous_versions") or []
    proven = []
    if versions:
        observed = [parse_time(item["first_seen_at"])] + [parse_time(v["seen_until"]) for v in versions[:-1]]
        proven = [seen for version, seen in zip(versions, observed)
                  if not is_placeholder(version["body"], markers)]
    if not is_placeholder(item["body"], markers):
        updated = parse_time(item["updated_at"]) if item.get("updated_at") else created
        proven.append(max(created, updated))
    return min(proven) if proven else None


def record_trigger_event(attempt, event_name):
    """For manually triggered reviewers, start the window at the PR timeline event."""
    timeline = gh_json("api", "--paginate", "--slurp",
                       f"repos/{attempt['repo']}/issues/{attempt['pr_number']}/timeline")
    events = [e for page in timeline for e in page if e.get("event") == event_name]
    if not events:
        attempt["outcome"] = "PENDING"
        return False
    first = events[0]
    reviewer = (first.get("requested_reviewer") or {}).get("login")
    attempt["trigger"] = f"{event_name} by {first['actor']['login']} for {reviewer}"
    attempt["triggered_at"] = parse_time(first["created_at"]).isoformat()
    attempt["trigger_confirmed"] = True
    return True


def cmd_collect(args):
    providers = load_providers()
    if args.provider:
        require_provider(providers, args.provider)
    human = run(["gh", "api", "user", "--jq", ".login"])
    attempts = load_attempts()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for key, attempt in sorted(attempts.items()):
        if args.provider and attempt["provider"] != args.provider:
            continue
        if attempt["outcome"] in TERMINAL_OUTCOMES - DELIVERED_OUTCOMES:
            continue
        # If our last collection ran after the window closed, the score can no longer change.
        window_closed = datetime.fromisoformat(attempt["triggered_at"]) + REVIEW_WINDOW
        last = attempt.get("last_collected_at")
        if not args.refresh and last and datetime.fromisoformat(last) > window_closed:
            continue
        raw_file = RAW_DIR / (key.replace("/", "__") + ".json")
        items = merge_with_history(raw_file, reviewer_activity(attempt["repo"], attempt["pr_number"], human))
        raw_file.write_text(json.dumps(items, indent=2) + "\n", encoding="utf-8")
        provider = providers[attempt["provider"]]
        if provider.get("trigger_event") and not attempt.get("trigger_confirmed"):
            if not record_trigger_event(attempt, provider["trigger_event"]):
                print(f"{key}: AWAITING_TRIGGER (no {provider['trigger_event']} event yet)")
                save_attempts(attempts)
                continue
        markers = provider.get("in_progress_markers", [])
        failure = next((outcome for outcome, texts in provider.get("failure_markers", {}).items()
                        for i in items for text in texts if text in i["body"]), None)
        if failure:
            attempt["outcome"] = failure
            attempt["note"] = attempt.get("note") or "provider posted a failure message; see raw file"
            attempt["last_collected_at"] = now_utc().isoformat()
            print(f"{key}: {failure} (provider failure message)")
            save_attempts(attempts)
            continue
        scored, placeholders = score_window(attempt, items, markers, now_utc())
        attempt["last_collected_at"] = now_utc().isoformat()
        print(f"{key}: {attempt['outcome']} ({scored} scored, "
              f"{placeholders} in progress/deleted, {len(items)} total)")
        save_attempts(attempts)


def score_window(attempt, items, markers, as_of):
    """Set outcome, first_review_at and scored_item_ids from the collected items."""
    triggered = datetime.fromisoformat(attempt["triggered_at"])
    deadline = triggered + REVIEW_WINDOW
    timed = [(content_time(i, markers), i) for i in items]
    in_window = sorted(((t, i) for t, i in timed if t and triggered <= t <= deadline),
                       key=lambda pair: pair[0])
    if in_window:
        attempt["outcome"] = "REVIEWED"
        attempt["first_review_at"] = in_window[0][0].isoformat()
    else:
        attempt["outcome"] = "NO_REVIEW" if as_of > deadline else "PENDING"
        attempt["first_review_at"] = None
    attempt["scored_item_ids"] = [i["id"] for _, i in in_window]
    return len(in_window), sum(1 for t, _ in timed if t is None)


def cmd_rescore(args):
    """Re-apply the timing rules to stored raw reviews without contacting GitHub."""
    providers = load_providers()
    attempts = load_attempts()
    for key, attempt in sorted(attempts.items()):
        if attempt["outcome"] != "REVIEWED":
            continue
        raw_file = RAW_DIR / (key.replace("/", "__") + ".json")
        items = json.loads(raw_file.read_text(encoding="utf-8"))
        before = (attempt["first_review_at"], list(attempt["scored_item_ids"]))
        markers = providers[attempt["provider"]].get("in_progress_markers", [])
        score_window(attempt, items, markers, datetime.fromisoformat(attempt["last_collected_at"]))
        if (attempt["first_review_at"], attempt["scored_item_ids"]) != before:
            dropped = set(before[1]) - set(attempt["scored_item_ids"])
            print(f"{key}: first review {before[0]} -> {attempt['first_review_at']}; "
                  f"outcome {attempt['outcome']}; items dropped from window: {sorted(dropped) or 'none'}")
    save_attempts(attempts)


def cmd_mark(args):
    attempts = load_attempts()
    if args.attempt not in attempts:
        sys.exit(f"No attempt {args.attempt}")
    attempts[args.attempt]["outcome"] = args.outcome
    attempts[args.attempt]["note"] = args.note
    save_attempts(attempts)
    print(f"{args.attempt}: {args.outcome}")


def cmd_status(args):
    attempts = load_attempts()
    providers = load_providers()
    for condition, cases in CONDITION_CASES.items():
        print(f"\n{condition} condition")
        print("| provider | " + " | ".join(cases) + " |")
        print("| --- |" + " --- |" * len(cases))
        for name in providers:
            cells = []
            for case in cases:
                runs = [a for a in attempts.values()
                        if a["provider"] == name and a["condition"] == condition and a["case"] == case]
                cells.append(", ".join(sorted(a["outcome"] for a in runs)) or "NOT_ATTEMPTED")
            print(f"| {name} | " + " | ".join(cells) + " |")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--org", default=DEFAULT_ORG)
    commands = parser.add_subparsers(required=True, dest="command")
    for name in ("setup", "open"):
        sub = commands.add_parser(name)
        sub.add_argument("--provider", required=True)
        sub.add_argument("--condition", choices=CONDITION_CASES, required=True)
        sub.add_argument("--run", default="r1", help="r1 for the first run; r2, r3... for repeats")
        if name == "open":
            sub.add_argument("--cases", nargs="*", choices=list(CASE_HEADS))
            sub.add_argument("--settings-note", default=None,
                             help="plan, model and settings visible for this provider")
    collect = commands.add_parser("collect")
    collect.add_argument("--provider", help="only collect this provider's attempts")
    collect.add_argument("--refresh", action="store_true",
                         help="re-download attempts whose review window already closed")
    commands.add_parser("status")
    commands.add_parser("rescore", help="re-apply timing rules to stored reviews, offline")
    mark = commands.add_parser("mark")
    mark.add_argument("--attempt", required=True)
    mark.add_argument("--outcome", choices=["QUOTA", "ERROR", "NO_REVIEW", "NOT_ATTEMPTED"], required=True)
    mark.add_argument("--note", required=True)
    args = parser.parse_args()
    {"setup": cmd_setup, "open": cmd_open, "collect": cmd_collect,
     "status": cmd_status, "mark": cmd_mark, "rescore": cmd_rescore}[args.command](args)


if __name__ == "__main__":
    main()
