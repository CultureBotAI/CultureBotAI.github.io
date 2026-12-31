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


# Only public roster entries and known public dependencies can be named.
DEPENDENCIES = ("CultureBotAI/culturebotai-claw", "Knowledge-Graph-Hub/kg-microbe")
ORIGIN_ERROR = "Checkout origin differs from the public repository"


class KnownCheckout(ValueError):
    """A different, recognized public repository. Never include local URLs."""


def identity(path, repo, known):
    """Follow local clones without fetching, executing helpers or searching parent directories."""
    public = {item.lower(): item for item in (*DEPENDENCIES, *known)}
    seen = set()
    for _ in range(12):
        path = path.resolve()
        if path in seen:
            break
        seen.add(path)
        try:
            origin = git_output(path, "config", "--get", "remote.origin.url").strip()
        except subprocess.CalledProcessError as exc:
            if exc.returncode != 1:
                raise
            if len(seen) == 1 and not git_output(path, "for-each-ref", "--count=1"):
                return None
            break
        remote = re.fullmatch(
            r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
            r"([a-z0-9_.-]+/[a-z0-9_.-]+?)(?:\.git)?/?", origin, re.I)
        if remote:
            slug = remote[1].lower()
            if slug == repo.lower():
                return len(seen) > 1
            if slug in public:
                raise KnownCheckout(public[slug])
            break
        if origin.startswith("file:///"):
            from urllib.parse import unquote
            origin = unquote(origin[7:])
        if not origin or ":" in origin or "\n" in origin or "\0" in origin:
            break
        path = (path / origin).resolve()
        if not path.is_dir():
            break
        # Bare repositories and explicit .git paths are also valid clone sources.
        if not (path / ".git").exists() and not (path / "HEAD").is_file():
            break
        if not (path / ".git").exists() and Path(git_output(
                path, "rev-parse", "--absolute-git-dir").strip()).resolve() != path:
            break
    raise ValueError(ORIGIN_ERROR)


def local_tips(git, heads, local_origin):
    """Find distinct branch and detached tips outside remote history, regardless of date."""
    branches = set(git("for-each-ref", "--format=%(objectname)", "refs/heads").splitlines())
    if not all(OID.fullmatch(sha) for sha in branches):
        raise ValueError("Invalid local branch")
    if not heads and not branches:
        return []
    # Tracking a filesystem clone is not evidence of publication.
    exclude = ["--exclude=origin/*"] if local_origin else []
    missing = git("rev-list", "--branches", *heads, "--not", *exclude, "--remotes", "--")
    return sorted((branches | heads).intersection(missing.splitlines()))


def checkout(path, name, repo, start, end, *, covered=None, known=()):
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
    local_origin = identity(path, repo, known)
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
    if local_origin is None and tips:
        raise ValueError(ORIGIN_ERROR)
    untracked = local_tips(git, tips, local_origin)
    history = git("rev-list", "--timestamp", "--parents", "--branches",
                  "--since-as-filter=" + start, *tips, "--")
    lower, upper = epoch(start), epoch(end)
    records = {}
    for line in history.splitlines():
        stamp, revision, *parents = line.split()
        if lower < int(stamp) <= upper:
            records[revision] = [int(stamp), parents]
    if shallow:
        # Only boundaries reached in this local walk and in (start, end] can
        # qualify. The shallow file may also list remote-only roots.
        boundary = Path(git("rev-parse", "--path-format=absolute", "--git-path", "shallow").strip())
        edges = boundary.read_text().splitlines()
        if not edges or not all(OID.fullmatch(sha) for sha in edges):
            raise ValueError("Invalid shallow boundary")
        shallow = not records.keys().isdisjoint(edges)
    if covered is not None:
        # A successful walk includes every registered HEAD. A failed candidate
        # must not prevent another worktree from providing that history.
        covered.add(common)
    return {"worktrees": len(heads), "records": records, "shallow": shallow,
            "tips": untracked, "empty": not tips and not records and not untracked}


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
    known = [item["repo"] for item in request["members"].values()
             if re.fullmatch(r"CultureBotAI/[a-zA-Z0-9]+Mech", item["repo"], re.I)]
    for name, item in request["members"].items():
        row = {"worktrees": 0, "clones": 0, "shallow": 0, "records": {}, "warnings": warnings.copy()}
        covered, tips = set(), set()
        row["notes"] = []
        missing = False
        for path in checkouts(root, name, releases):
            try:
                if path == root / name:
                    try:
                        path.lstat()
                    except FileNotFoundError:
                        missing = True
                        continue
                current = checkout(path, name, item["repo"], item["start"], request["end"],
                                   covered=covered, known=known)
            except KnownCheckout as exc:
                row["notes"].append(f"Different repository ({exc}) skipped")
            except ValueError as exc:
                row["warnings"].append(ORIGIN_ERROR if str(exc) == ORIGIN_ERROR
                                       else "Could not verify checkout")
            except (subprocess.SubprocessError, OSError, RuntimeError):
                row["warnings"].append("Could not read Git history")
            else:
                if current is None:
                    continue
                row["clones"] += 1
                row["worktrees"] += current["worktrees"]
                row["shallow"] += int(current["shallow"])
                if current.get("empty"):
                    row["notes"].append("Read an empty checkout")
                tips.update(current.get("tips", []))
                combine(row["records"], current["records"])
        row["tips"] = sorted(tips)
        if missing and row["clones"]:
            row["notes"].append("Missing default folder, read another checkout")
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
        if "notes" in row and (not isinstance(row["notes"], list) or
                               not all(isinstance(n, str) for n in row["notes"])):
            return False
        if "tips" in row and (not isinstance(row["tips"], list) or
                              not all(isinstance(t, str) and OID.fullmatch(t) for t in row["tips"])):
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
    if any("unpublished_tips" in r for r in valid):
        result["unpublished_tips"] = (sum(len(r["unpublished_tips"]) for r in valid)
                                      if all(r.get("unpublished_tips") is not None for r in valid)
                                      else None)
    return result


def github_holds(repo, tips):
    """One public-repository object lookup per 100 candidates, including deleted PR branches."""
    if (not re.fullmatch(r"CultureBotAI/[a-zA-Z0-9]+Mech", repo, re.I)
            or not all(isinstance(t, str) and OID.fullmatch(t) for t in tips)):
        return None
    ordered = sorted(tips)
    present = set()
    for start in range(0, len(ordered), 100):
        batch = ordered[start:start + 100]
        fields = " ".join(f'a{i}:object(oid:"{sha}"){{oid}}' for i, sha in enumerate(batch))
        query = ('query{repository(owner:"CultureBotAI",name:"' + repo.split("/")[1]
                 + '"){' + fields + '}}')
        try:
            proc = subprocess.run(["gh", "api", "graphql", "-f", "query=" + query],
                                  text=True, capture_output=True, timeout=30)
            if proc.returncode:
                return None
            answer = json.loads(proc.stdout)
            if not isinstance(answer, dict) or answer.get("errors"):
                return None
            objects = answer["data"]["repository"]
            for i, sha in enumerate(batch):
                value = objects[f"a{i}"]
                if value is not None:
                    if value != {"oid": sha}:
                        return None
                    present.add(sha)
        except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
            return None
    return present


def verify_tips(report, machines, merged):
    """Deduplicate lookups across hosts without confusing unverified with zero."""
    for name, result in merged.items():
        owners = [(host, host["rows"][name]) for host in machines.values()
                  if name in host.get("rows", {}) and "tips" in host["rows"][name]]
        if not owners:  # Earlier snapshots contain no all-time observation.
            continue
        candidates = {sha for _, row in owners for sha in row["tips"]}
        present = github_holds(report["rows"][name]["repo"], candidates) if candidates else set()
        if present is not None:
            result["unpublished_tips"] = sorted(candidates - present)
        for host, row in owners:
            tips = row.pop("tips")
            if present is not None:
                row["unpublished_tips"] = sorted(set(tips) - present)
            elif tips:
                row["warnings"].append("Could not verify all-time tips on GitHub")
                host["status"] = "partial"
                row["unpublished_tips"] = None
                result["unpublished_tips"] = None
            else:
                row["unpublished_tips"] = []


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
            rows[name]["notes"] = data.get("notes", [])
            if "tips" in data:
                rows[name]["tips"] = data["tips"]
            combine(union.setdefault(name, {}), records)
        status = "partial" if any(r.get("warnings") or r.get("shallow") or "error" in r
                                  for r in rows.values()) else "verified"
        machines[label] = {"status": status, "rows": rows}
    merged = {name: classify(report["rows"][name], records, report["since"])
              for name, records in union.items()}
    verify_tips(report, machines, merged)
    for item in machines.values():
        if "rows" in item:
            item["observed"] = summarize(item["rows"])
    report["machines"] = machines
    report["machine_union"] = {"observed": summarize(merged), "rows": merged}


def observed_commits(item):
    return {(name, sha) for name, row in item.get("rows", {}).items() for sha in row.get("commits", [])}


def markdown(report):
    copies = Counter(pair for host in report["machines"].values() for pair in observed_commits(host))
    print("\n## By MacBook since the hub refresh\n")
    print("| MacBook | Mechs read | Active Mechs | Commits | On one Mac | Outside default | New PR heads | Unmatched | Since own site | Unpublished tips (all dates) |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, item in [*report["machines"].items(), ("Distinct observed", report["machine_union"])]:
        if "observed" not in item:
            print(f"| {label} (unavailable) | ? | ? | ? | ? | ? | ? | ? | ? | ? |")
            continue
        values = item["observed"]
        active = sum(bool(row.get("commits")) for row in item["rows"].values()) if values["read"] else None
        exclusive = sum(copies[pair] == 1 for pair in observed_commits(item)) if values["read"] else None
        counts = [active, values["commits"], exclusive, values["outside_main"], values["opened_prs"],
                  values["unmatched"], values["since_site"], values.get("unpublished_tips")]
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
    print("\nUnpublished tips count distinct local branch and detached HEAD commits of any age "
          "outside observed remote-tracking history and absent from the public GitHub repository. "
          "Tracking refs can be stale. A question mark means the check was unavailable.")
    for name, row in report["rows"].items():
        if "machine_warning" in row:
            print(f"\n- {name} — {row['machine_warning']}")
    for label, item in report["machines"].items():
        for name, row in item.get("rows", {}).items():
            for note, count in Counter(row.get("notes", [])).items():
                suffix = f" ({count})" if count > 1 else ""
                print(f"\n- {label} {name} — {note}{suffix}")
            if row.get("shallow"):
                print(f"\n- {label} {name} has a shallow boundary in the reporting window. Counts cover available commits.")
            for warning in set(row.get("warnings", [])):
                print(f"\n- {label} {name} — {warning}")


if __name__ == "__main__":
    print(json.dumps(collect(json.loads(sys.argv[1]))))
