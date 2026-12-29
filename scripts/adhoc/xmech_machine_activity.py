"""2026-12-25, hub PR #774. Read local branch and worktree histories for the
published roster, locally or via stdin on a configured Mac. Return commit
metadata only. No fetch, status refresh, private paths or commit messages.
"""

from collections import Counter
import datetime as dt
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

CONFIG = Path.home() / ".codex/skills/check-xmech-activity/machines.json"
IDENTIFIER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9.-]*")
OID = re.compile(r"[0-9a-f]{40}")


def settings():
    if not CONFIG.exists():
        return {}
    data = json.loads(CONFIG.read_text())
    if not isinstance(data, dict):
        raise ValueError("Expected a mapping of machine labels to connections")
    for label, target in data.items():
        if not IDENTIFIER.fullmatch(label) or not isinstance(target, dict):
            raise ValueError("Invalid machine entry")
        if target == {"local": True}:
            continue
        routes = target.get("ssh")
        if (not isinstance(routes, list) or not routes or
                not all(isinstance(x, str) and IDENTIFIER.fullmatch(x) for x in routes) or
                not IDENTIFIER.fullmatch(target.get("host_key", ""))):
            raise ValueError(f"Invalid SSH configuration for {label}")
    return data


def epoch(iso):
    return int(dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def git_output(path, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(path), *args],
        env=env, stderr=subprocess.DEVNULL, timeout=30, text=True, errors="replace")


def checkout(path, name, repo, start, end, *, covered=None):
    """Read all local branch tips plus detached HEADs, excluding tracking refs."""
    if not re.fullmatch(r"[a-zA-Z0-9]+Mech", name) or repo.lower() != "culturebotai/" + name.lower():
        raise ValueError("Unexpected fleet member")
    if not (path / ".git").exists():
        raise ValueError("Missing or inaccessible checkout")

    def git(*args):
        return git_output(path, *args)

    # Both agent and release checkouts can contain registered dependencies.
    nested_agent = path.parent.parent == Path.home() / "agent-work" and (path.parent / ".git").exists()
    if (nested_agent or path.parent.name == ".temp") and git(
            "rev-parse", "--show-superproject-working-tree").strip():
        return None
    origin = git("config", "--get", "remote.origin.url").strip().lower().rstrip("/").removesuffix(".git")
    if origin not in {prefix + repo.lower() for prefix in
                      ("https://github.com/", "git@github.com:", "ssh://git@github.com/")}:
        raise ValueError("Checkout origin differs from the public repository")
    # Registered paths can be stale or reused by another clone. Ask the
    # checkout itself which repository owns it before skipping a second walk.
    common, depth = git("rev-parse", "--path-format=absolute", "--git-common-dir",
                        "--is-shallow-repository").rstrip("\n").rsplit("\n", 1)
    if covered is not None and common in covered:
        return None
    shallow = depth == "true"
    fields = git("worktree", "list", "--porcelain", "-z").split("\0")
    heads = [f[5:] for f in fields if f.startswith("HEAD ")]
    if not heads or not all(OID.fullmatch(head) for head in heads):
        raise ValueError("Invalid worktree HEAD")
    # Git lists a worktree on an unborn branch with an all-zero HEAD. Count
    # that checkout, but never pass the sentinel to rev-list as a commit.
    tips = set(heads) - {"0" * 40}
    history = git("rev-list", "--timestamp", "--parents", "--branches",
                  "--since-as-filter=" + start, *tips, "--")
    lower, upper = epoch(start), epoch(end)
    records = {}
    for line in history.splitlines():
        stamp, revision, *parents = line.split()
        if lower < int(stamp) <= upper:
            records[revision] = [int(stamp), parents]
    if covered is not None:
        # A successful walk includes every registered HEAD. A failed candidate
        # must not prevent another worktree from providing that history.
        covered.add(common)
    return {"worktrees": len(heads), "records": records, "shallow": shallow}


def hub_release_roots():
    """Return live onboarding roots and whether discovery was incomplete."""
    hub = Path.home() / "Documents/newera/CultureBotAI/CultureBotAI.github.io"
    scratch = hub / ".temp"
    if hub.is_symlink() or scratch.is_symlink() or not scratch.is_dir() or not (hub / ".git").exists():
        return [], False

    def common_dir(path):
        return Path(git_output(path, "rev-parse", "--path-format=absolute",
                               "--git-common-dir").rstrip("\n"))

    common = common_dir(hub)
    releases = []
    partial = False
    for field in git_output(hub, "worktree", "list", "--porcelain", "-z").split("\0"):
        if not field.startswith("worktree "):
            continue
        tree = Path(field[9:])
        try:
            marker = tree / ".git"
            if tree.is_symlink() or marker.is_symlink() or not marker.is_file():
                continue
            # Git can spell ancestors of the hub differently from Path.home().
            if tree.parent.is_symlink() or not tree.parent.samefile(scratch):
                continue
            nested = tree / ".temp"
            claw = nested / "claw"
            release = claw / ".temp"
            if nested.is_symlink() or claw.is_symlink() or release.is_symlink() or not release.is_dir():
                continue
            # The registered directory may have been reused by another clone.
            if common_dir(tree).samefile(common):
                releases.append(release)
        except (subprocess.SubprocessError, OSError):
            # Retain independent histories even if another worktree is broken.
            partial = True
    return releases, partial


def checkouts(root, name, releases=()):
    """A .git file can be the only entry point to a repository outside these roots."""
    yield root / name
    agent = Path.home() / "agent-work"
    folders = [agent / name, *agent.glob(name + "-*")]
    extra = [*root.glob(name + "-*"), *folders]
    extra.extend(folder / name for folder in releases)
    for folder in folders:
        extra.extend(p.parent for p in folder.glob("*/.git"))
    for path in sorted(set(extra)):
        marker = path / ".git"
        if not path.is_symlink() and (marker.is_dir() or marker.is_file()):
            yield path


def combine(records, additions):
    """A SHA at a shallow boundary can lose its parents in one copy."""
    for revision, entry in additions.items():
        if revision not in records or len(entry[1]) > len(records[revision][1]):
            records[revision] = entry


def collect(request):
    root = Path.home() / "Documents/VIMSS/ontology/Mechs"
    rows = {}
    try:
        releases, partial = hub_release_roots()
    except (subprocess.SubprocessError, OSError):
        releases, partial = [], True
    warnings = ["Could not verify all hub release worktrees"] if partial else []
    for name, item in request["members"].items():
        row = {"worktrees": 0, "clones": 0, "shallow": 0, "records": {}, "warnings": warnings.copy()}
        covered = set()
        for path in checkouts(root, name, releases):
            try:
                current = checkout(path, name, item["repo"], item["start"], request["end"],
                                   covered=covered)
            except ValueError as exc:
                row["warnings"].append(str(exc))
            except (subprocess.SubprocessError, OSError):
                row["warnings"].append("Could not read Git history")
            else:
                if current is None:
                    continue
                row["clones"] += 1
                row["worktrees"] += current["worktrees"]
                row["shallow"] += int(current["shallow"])
                combine(row["records"], current["records"])
        if not row["clones"]:
            row["error"] = "No readable matching checkout"
        rows[name] = row
    return rows


def read_machine(target, request):
    if target.get("local") is True:
        return collect(request), None
    # Send the saved probe over stdin. Only the public roster and timestamps
    # travel in the argument. Never install files or change SSH trust records.
    cmd = "python3 -I -B - " + shlex.quote(json.dumps(request, separators=(",", ":")))
    for host in target["ssh"]:
        try:
            done = subprocess.run(
                ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                 "-o", "StrictHostKeyChecking=yes", "-o", "UpdateHostKeys=no",
                 "-o", "ForwardAgent=no", "-o", "ClearAllForwardings=yes",
                 "-o", "HostKeyAlias=" + target["host_key"], host, cmd],
                input=Path(__file__).read_bytes(), capture_output=True, timeout=120)
            if done.returncode == 255:
                continue
            if done.returncode:
                return None, "Remote Python probe failed"
            return json.loads(done.stdout), None
        except (OSError, subprocess.TimeoutExpired, ValueError):
            continue
    return None, "No verified SSH response"


def valid_reply(raw, request):
    if not isinstance(raw, dict) or raw.keys() != request["members"].keys():
        return False
    upper = epoch(request["end"])
    for name, row in raw.items():
        if not isinstance(row, dict) or not isinstance(row.get("warnings"), list):
            return False
        if not all(isinstance(w, str) for w in row["warnings"]):
            return False
        if "error" in row:
            continue
        if not all(type(row.get(k)) is int and row[k] >= 0 for k in ("clones", "worktrees", "shallow")):
            return False
        if not row["clones"] or not row["worktrees"] or not isinstance(row.get("records"), dict):
            return False
        lower = epoch(request["members"][name]["start"])
        for sha, entry in row["records"].items():
            if (not OID.fullmatch(sha) or not isinstance(entry, list) or len(entry) != 2
                    or type(entry[0]) is not int or not lower < entry[0] <= upper
                    or not isinstance(entry[1], list)
                    or not all(isinstance(p, str) and OID.fullmatch(p) for p in entry[1])):
                return False
    return True


def classify(row, records, start):
    """Intersect by repository and SHA. A match says nothing about authorship."""
    lower = epoch(start)
    recent = {sha for sha, (when, _) in records.items() if when > lower}
    result = {"commits": sorted(recent)}
    hub = row.get("hub", {})
    if "revisions" in hub:
        result["outside_main"] = sorted(recent.difference(hub["revisions"]))
    if "pr_heads" in row:
        heads = row["pr_heads"]
        result["opened_prs"] = sorted(n for n in hub["opened_prs"] if heads[str(n)] in recent)
        # Walk ancestry only inside the observed window. A squash may leave
        # branch commits outside main even for an already merged PR.
        covered = set()
        pending = list(heads.values())
        while pending:
            sha = pending.pop()
            if sha in recent and sha not in covered:
                covered.add(sha)
                pending.extend(records[sha][1])
        if "outside_main" in result:
            result["unmatched"] = sorted(set(result["outside_main"]) - covered)
    if "deployment" in row:
        published = epoch(row["deployment"]["since"])
        result["since_site"] = sorted(sha for sha, (when, _) in records.items() if when > published)
    return result


def summarize(rows):
    valid = [row for row in rows.values() if "error" not in row]
    result = {"read": len(valid)}
    for key in ("commits", "outside_main", "opened_prs", "unmatched", "since_site"):
        result[key] = sum(len(r[key]) for r in valid) if valid and all(key in r for r in valid) else None
    return result


def check(report, targets):
    request = {"end": report["end"], "members": {}}
    for name, row in report["rows"].items():
        start = min(report["since"], row.get("deployment", {}).get("since", report["since"]))
        request["members"][name] = {"repo": row["repo"], "start": start}
    machines = {}
    union = {}
    for label, target in targets.items():
        print(f"Checking {label}", file=sys.stderr, flush=True)
        raw, error = read_machine(target, request)
        if not valid_reply(raw, request):
            machines[label] = {"status": "unavailable", "error": error or "Incomplete machine response"}
            continue
        rows = {}
        for name, data in raw.items():
            if "error" in data:
                rows[name] = data
                continue
            records = data["records"]
            rows[name] = classify(report["rows"][name], records, report["since"])
            rows[name].update({key: data[key] for key in ("worktrees", "clones", "shallow", "warnings")})
            combine(union.setdefault(name, {}), records)
        status = "partial" if any(r.get("warnings") or r.get("shallow") or "error" in r
                                  for r in rows.values()) else "verified"
        machines[label] = {"status": status, "rows": rows, "observed": summarize(rows)}
    merged = {name: classify(report["rows"][name], records, report["since"])
              for name, records in union.items()}
    report["machines"] = machines
    report["machine_union"] = {"observed": summarize(merged), "rows": merged}


def observed_commits(item):
    return {(name, sha) for name, row in item.get("rows", {}).items() for sha in row.get("commits", [])}


def markdown(report):
    copies = Counter(pair for host in report["machines"].values() for pair in observed_commits(host))
    print("\n## By MacBook since the hub refresh\n")
    print("| MacBook | Mechs read | Active Mechs | Commits | On one Mac | Outside default | New PR heads | Unmatched | Since own site |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, item in [*report["machines"].items(), ("Distinct observed", report["machine_union"])]:
        if "observed" not in item:
            print(f"| {label} (unavailable) | ? | ? | ? | ? | ? | ? | ? | ? |")
            continue
        values = item["observed"]
        active = sum(bool(row.get("commits")) for row in item["rows"].values()) if values["read"] else None
        exclusive = sum(copies[pair] == 1 for pair in observed_commits(item)) if values["read"] else None
        counts = [active, values["commits"], exclusive, values["outside_main"], values["opened_prs"],
                  values["unmatched"], values["since_site"]]
        cells = [str(value) if value is not None else "?" for value in counts]
        suffix = " (partial)" if item.get("status") == "partial" else ""
        print(f"| {label}{suffix} | {values['read']}/{len(report['rows'])} | " + " | ".join(cells) + " |")
    if report["machine_union"]["observed"]["read"]:
        shared = sum(n > 1 for n in copies.values())
        print(f"\nDistinct commits seen on multiple MacBooks · {shared}. "
              "The one-Mac count covers only the histories read in this run.")
    print("\nActive Mechs have at least one local commit in the window. New PR heads match recent local "
          "commits and do not establish authorship. Unmatched commits are outside the default branch "
          "with no observed link to a recent PR head. They may still be pushed.")
    for name, row in report["rows"].items():
        if "machine_warning" in row:
            print(f"\n- {name} — {row['machine_warning']}")
    for label, item in report["machines"].items():
        for name, row in item.get("rows", {}).items():
            if row.get("shallow"):
                print(f"\n- {label} {name} includes shallow history. Counts cover available commits.")
            for warning in set(row.get("warnings", [])):
                print(f"\n- {label} {name} — {warning}")


if __name__ == "__main__":
    print(json.dumps(collect(json.loads(sys.argv[1]))))
