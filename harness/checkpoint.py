"""Validate and resume Template checkpoints; no network access or writes."""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent / "checkpoints"
REPOS = {
    "ngocnhanvo/template-actions": "main",
    "ngocnhanvo/template-astro": "master",
    "ngocnhanvo/template-php": "master",
}
STAGES = ("source", "staging", "deployment", "live")
ID = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
SHA = re.compile(r"[0-9a-f]{40}")
RESULTS = {"pass", "fail", "blocked", "not_tested", "not_applicable"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def shape(obj, keys, name):
    require(isinstance(obj, dict) and set(obj) == set(keys.split()), f"{name}: wrong fields")


def note(value, name):
    require(
        isinstance(value, str) and 0 < len(value.strip()) <= 1000
        and not any(ord(c) < 32 or ord(c) == 127 for c in value),
        f"{name}: expected a nonempty single line (max 1000 characters)",
    )


def https(value):
    if not isinstance(value, str) or re.search(r"\s|[\x00-\x1f\x7f]", value):
        return False
    url = urlsplit(value)
    return bool(url.scheme == "https" and url.hostname and not url.username and not url.password
                and url.path not in ("", "/") and not url.query and not url.fragment)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON field")
        result[key] = value
    return result


def read(path):
    require(path.is_file() and not path.is_symlink(), "checkpoint not found or not a regular file")
    require(path.stat().st_size <= 32000, "checkpoint exceeds 32 KB")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    shape(data, "version id status goal scope repositories decisions checks blockers next_step", "checkpoint")
    require(type(data["version"]) is int and data["version"] == 1, "unsupported version")
    work_id = data["id"]
    require(isinstance(work_id, str) and len(work_id) <= 80 and ID.fullmatch(work_id)
            and work_id == path.stem, "id must match the filename")
    require(data["status"] in ("active", "blocked", "done"), "invalid work status")
    note(data["goal"], "goal")
    note(data["scope"], "scope")
    repos = data["repositories"]
    require(isinstance(repos, dict) and repos and set(repos) <= set(REPOS), "unknown or empty repository scope")
    for repo, ref in repos.items():
        shape(ref, "branch sha", repo)
        require(ref["branch"] == REPOS[repo] or
                (repo == "ngocnhanvo/template-astro" and ref["branch"] == "github"),
                f"{repo}: unexpected branch")
        sha = ref["sha"]
        require(isinstance(sha, str) and SHA.fullmatch(sha) and sha != "0" * 40,
                f"{repo}: a real 40-character SHA is required")
    decisions = data["decisions"]
    require(isinstance(decisions, list) and decisions, "at least one decision and reason required")
    for decision in decisions:
        shape(decision, "decision reason", "decision")
        note(decision["decision"], "decision")
        note(decision["reason"], "reason")
    blockers = data["blockers"]
    require(isinstance(blockers, list), "blockers must be a list")
    for blocker in blockers:
        note(blocker, "blocker")
    require((data["status"] == "blocked") == bool(blockers), "work status and blockers do not agree")
    if data["status"] == "done":
        require(data["next_step"] is None, "done requires null next_step")
    else:
        note(data["next_step"], "next_step")
    checks = data["checks"]
    shape(checks, " ".join(STAGES), "checks")
    for stage, check in checks.items():
        require(isinstance(check, dict), f"{stage}: expected a result object")
        state = check.get("status")
        require(isinstance(state, str) and state in RESULTS, f"{stage}: invalid result")
        if data["status"] == "done":
            require(state in ("pass", "not_applicable"), f"{stage}: unresolved result for done work")
        if state == "pass":
            shape(check, "status url summary shas", stage)
            require(https(check["url"]), f"{stage}: evidence must be a clean HTTPS link")
            note(check["summary"], f"{stage} evidence summary")
            require(check["shas"] == {r: ref["sha"] for r, ref in repos.items()},
                    f"{stage}: evidence must match the checkpoint SHA set")
        else:
            shape(check, "status", stage)
    return data


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list")
    actions.add_parser("check")
    resume = actions.add_parser("resume")
    resume.add_argument("id")
    resume.add_argument("--head", action="append", default=[], metavar="OWNER/REPO=SHA")
    args = parser.parse_args(argv)
    try:
        if args.action != "resume":
            paths = sorted(root.glob("*.json"))
            require(paths, "no checkpoints found")
            for path in paths:
                try:
                    data = read(path)
                except (ValueError, OSError) as exc:
                    raise ValueError(f"{path.name}: {exc}") from exc
                print(f'{data["id"]}: {data["status"]}')
            print(f"{len(paths)} checkpoint(s) validated")
            return 0
        require(len(args.id) <= 80 and ID.fullmatch(args.id), "invalid checkpoint id")
        data = read(root / (args.id + ".json"))
        heads = {}
        for value in args.head:
            repo, sep, sha = value.partition("=")
            require(sep and repo in data["repositories"] and repo not in heads and SHA.fullmatch(sha)
                    and sha != "0" * 40, "invalid, duplicate or out-of-scope observed HEAD")
            heads[repo] = sha
        stale = False
        for repo, ref in data["repositories"].items():
            observed = heads.get(repo)
            state = "MATCH" if observed == ref["sha"] else "DRIFT" if observed else "MISSING"
            stale |= state != "MATCH"
            print(f'{state} {repo}@{ref["branch"]} expected={ref["sha"]} observed={observed or "-"}')
        if stale:
            print("STOP: reconcile source refs and evidence before taking the next step.")
            return 2
        print(f'{data["id"]}: {data["status"]}\nGoal: {data["goal"]}\nScope: {data["scope"]}')
        for stage in STAGES:
            print(f'{stage}: {data["checks"][stage]["status"]}')
        for blocker in data["blockers"]:
            print(f"Blocker: {blocker}")
        if data["next_step"]:
            print(f'{"Unblock" if data["status"] == "blocked" else "Next"}: {data["next_step"]}')
        return 0
    except (ValueError, OSError, RecursionError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
