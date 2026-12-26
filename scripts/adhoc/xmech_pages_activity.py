"""2026-12-25, X-Mech activity skill PR. Read the published fleet and GitHub
history, print PR and commit counts as Markdown or JSON. No repository writes.
Run from the root of the CultureBotAI.github.io checkout with gh authenticated.
"""

import argparse
import datetime as dt
import functools
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote

import xmech_machine_activity as machines

sys.path.insert(0, str(Path.cwd() / "scripts/fleet"))
from check_updates import SITE_REPO, Unchecked, gh, site_feature_check, timestamp
from refresh_manifest import validate

ERRORS = (Unchecked, OSError, ValueError, TypeError, KeyError, IndexError, subprocess.CalledProcessError)


def utc(value):
    when = timestamp(value)
    if when is None:
        raise ValueError(f"Invalid timestamp {value!r}")
    return when.astimezone(dt.UTC).isoformat().replace("+00:00", "Z")


def sha(value):
    if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{40}", value):
        raise ValueError("Expected a full commit ID")
    return value


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def release(api=gh):
    """Walk the uninterrupted run of successful builds containing the same refresh."""
    if git("rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Use a full hub checkout to locate the published refresh")

    @functools.cache
    def refresh_at(commit):
        return sha(git("log", "-1", "--first-parent", "--format=%H", commit, "--",
                       "mechs.md", "_fleet/data/site_audit.json"))

    result = {}
    for batch in pages(f"repos/{SITE_REPO}/pages/builds", api):
        for build in batch:
            if build["status"] != "built":
                continue
            rev = sha(build["commit"])
            refresh = refresh_at(rev)
            if not result:
                result = {"live": rev, "refresh": refresh}
            elif refresh != result["refresh"]:
                return result
            when = utc(build["updated_at"])
            if "since" not in result or when < result["since"]:
                result.update(since=when, first_build=rev)
    if not result or result["first_build"] != result["refresh"]:
        raise ValueError("Cannot verify the publication time from available Pages history")
    return result


def members(revision):
    def read(path):
        return json.loads(git("show", f"{revision}:_fleet/{path}"))

    snapshot = read("data/manifest.json")
    validate(snapshot)
    sites = read("data/site_features.json")["mechs"]
    infra = read("infrastructure.json")["members"]
    pins = {p["repo"].lower(): sha(p["sha"]) for p in read("data/site_audit.json")["repositories"]}
    result = {}
    for name, entry in sorted(snapshot["mechs"].items()):
        repo = entry["github"]
        if repo.lower() != f"culturebotai/{name.lower()}" or not re.fullmatch(r"[A-Za-z0-9]+Mech", name):
            raise ValueError(f"Unexpected repository for {name}")
        corpus = name not in infra
        result[name] = {"repo": repo, "site": (sites if corpus else infra)[name]["site"],
                        "pin": pins[name.lower()] if corpus else None}
    return result


def deployment(name, member, api):
    repo, site = member["repo"], member["site"]
    latest = api(f"repos/{repo}/deployments?environment=github-pages&per_page=1")
    if not latest:
        raise ValueError("No Pages deployment")
    rev = sha(latest[0]["sha"])
    entry = {"site": site, "repository": f"https://github.com/{repo}", "deployed_revision": rev}
    state, _, detail = site_feature_check({"mechs": {name: entry}}, api=api)[0]
    if state != "same":
        raise ValueError(detail)
    statuses = api(f"repos/{repo}/deployments/{latest[0]['id']}/statuses?per_page=1")
    return {"sha": rev, "since": utc(statuses[0]["created_at"]), "id": latest[0]["id"]}


def ahead(repo, base, head, api):
    if base == head:
        return 0
    diff = api(f"repos/{repo}/compare/{base}...{head}?per_page=1")
    count = diff["ahead_by"]
    if diff["status"] != "ahead" or type(count) is not int or count < 1:
        raise ValueError(f"Cannot establish linear ancestry from {base} to {head}")
    return count


def pages(path, api):
    page = 1
    separator = "&" if "?" in path else "?"
    while True:
        items = api(f"{path}{separator}per_page=100&page={page}")
        if not isinstance(items, list) or len(items) > 100:
            raise ValueError("Unexpected GitHub page")
        if items:
            yield items
        if len(items) < 100:
            return
        page += 1


def pull_events(repo, branch, since, end, api, heads=None):
    """Updated order also finds PRs created before the window and merged inside it."""
    events = {}
    path = f"repos/{repo}/pulls?state=all&sort=updated&direction=desc"
    for batch in pages(path, api):
        for pr in batch:
            if utc(pr["updated_at"]) <= since:
                return events
            created = utc(pr["created_at"])
            merged = utc(pr["merged_at"]) if pr["merged_at"] is not None else None
            if heads is not None and created <= end:
                try:
                    heads[str(pr["number"])] = sha(pr["head"]["sha"])
                except (KeyError, TypeError, ValueError):
                    heads[str(pr["number"])] = None
            if since < created <= end or (merged and since < merged <= end):
                events[pr["number"]] = (created, merged, pr["base"]["ref"] == branch)
    return events


def counts(events, since, end):
    opened = sorted(n for n, (created, _, _) in events.items() if since < created <= end)
    merged = sorted(n for n, (_, date, _) in events.items() if date and since < date <= end)
    direct = [n for n in merged if events[n][2]]
    return {"opened": len(opened), "merged": len(merged), "both": len(set(opened) & set(merged)),
            "to_default": len(direct), "opened_prs": opened, "merged_prs": merged, "default_prs": direct}


def commits(repo, head, since, end, api):
    path = f"repos/{repo}/commits?sha={head}&since={since}&until={end}"
    return sorted({sha(c["sha"]) for batch in pages(path, api) for c in batch
                   if since < utc(c["commit"]["committer"]["date"]) <= end})


def measure(name, member, since, end, fetch=gh, match_heads=False):
    api = functools.lru_cache(maxsize=8)(fetch)
    repo = member["repo"]
    row = dict(member, errors={})
    try:
        info = api(f"repos/{repo}")
        if info["private"] is not False or info["full_name"].lower() != repo.lower():
            raise ValueError("Expected the listed public repository")
        row["branch"] = info["default_branch"]
        branch = quote(row["branch"], safe="")
        head = api(f"repos/{repo}/commits/{branch}")
        row["head"] = sha(head["sha"])
        if utc(head["commit"]["committer"]["date"]) > end:
            raise ValueError("Head moved past the report cutoff, retry")
    except ERRORS as error:
        row["errors"]["head"] = str(error)
        return row
    start = since
    try:
        live = deployment(name, member, api)
        if live["since"] > end:
            raise ValueError("Deployment completed after the cutoff, retry")
        row["deployment"] = live
        start = min(since, live["since"])
    except ERRORS as error:
        row["errors"]["deployment"] = str(error)
    try:
        heads = {} if match_heads else None
        events = pull_events(repo, row["branch"], start, end, api, heads)
        row["hub"] = counts(events, since, end)
        if heads is not None and None in heads.values():
            row["machine_warning"] = "Incomplete PR heads. Local PR matches are unknown."
        elif heads is not None:
            row["pr_heads"] = heads
        if "deployment" in row:
            row["native"] = counts(events, live["since"], end)
    except ERRORS as error:
        row["errors"]["pulls"] = str(error)
    try:
        revisions = commits(repo, row["head"], since, end, api)
        row.setdefault("hub", {}).update(commits=len(revisions), revisions=revisions)
    except ERRORS as error:
        row["errors"]["commits"] = str(error)
    if "deployment" in row:
        try:
            row.setdefault("native", {})["commits"] = ahead(repo, live["sha"], row["head"], api)
        except ERRORS as error:
            row["errors"]["native"] = str(error)
    if member["pin"]:
        try:
            row["since_pin"] = ahead(repo, member["pin"], row["head"], api)
        except ERRORS as error:
            row["errors"]["pin"] = str(error)
    return row


def totals(rows):
    result = {"members": len(rows), "verified": sum(not r["errors"] for r in rows)}
    for view in ("hub", "native"):
        result[view] = {}
        for field in ("opened", "merged", "both", "to_default", "commits"):
            values = [r.get(view, {}).get(field) for r in rows]
            result[view][field] = None if None in values else sum(values)
    return result


def markdown(report):
    print(f"X-Mech activity after {report['since']} through {report['end']} (UTC)")
    print(f"\n[Published refresh](https://github.com/{SITE_REPO}/commit/{report['refresh']})\n")
    print("| Member | Opened | Merged | To default | Commits | Own Pages (UTC) | Opened | Merged | To default | Ahead |")
    print("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|")

    def cells(row, view):
        values = (row.get(view, {}).get(k) for k in ("opened", "merged", "to_default", "commits"))
        return " | ".join("?" if n is None else str(n) for n in values)

    for name, row in report["rows"].items():
        when = row.get("deployment", {}).get("since", "?")
        print(f"| [{name}](https://github.com/{row['repo']}) | {cells(row, 'hub')} | {when} | {cells(row, 'native')} |")
    total = report["total"]
    label = f"{total['verified']}/{total['members']} verified (fleet size {report['fleet_size']})"
    print(f"| {label} | {cells(total, 'hub')} | — | {cells(total, 'native')} |")
    print("\nLeft columns use the hub release and default-branch committer dates, including merges.")
    print("Right columns use each site's publication time for PRs and deployed SHA for commits.")
    print("Opened and merged can overlap. A question mark means unverified.")
    for name, row in report["rows"].items():
        for key, reason in row["errors"].items():
            print(f"\n- {name} ({key}) {reason}")
    if "machines" in report:
        machines.markdown(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="One public manifest member for a canary")
    parser.add_argument("--plan", action="store_true", help="List the local HEAD scope offline")
    parser.add_argument("--json", action="store_true", help="Include PR numbers and commit IDs")
    parser.add_argument("--github-only", action="store_true", help="Skip all configured machine checks")
    args = parser.parse_args()
    targets = {} if args.github_only else machines.settings()
    report = {} if args.plan else release()
    roster = members(report.get("live", "HEAD"))
    report["fleet_size"] = len(roster)
    if args.only:
        if args.only not in roster:
            parser.error("Choose one exact name from the public manifest")
        roster = {args.only: roster[args.only]}
    if args.plan:
        print(*roster, sep="\n")
        print("Machine checks", ", ".join(targets) or "disabled", file=sys.stderr)
        return 0
    end = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    if report["since"] >= end:
        parser.error("Hub publication must precede the cutoff")
    rows = {}
    for name, member in roster.items():
        print(name, file=sys.stderr, flush=True)
        rows[name] = measure(name, member, report["since"], end, match_heads=bool(targets))
    report.update(end=end, rows=rows, total=totals(list(rows.values())),
                  catalogues=totals([row for row in rows.values() if row["pin"]]))
    if targets:
        machines.check(report, targets)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        markdown(report)
    return 1 if any(row["errors"] for row in rows.values()) else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ERRORS as exc:
        sys.exit(f"Cannot verify the published fleet. Check gh access and local hub history. {exc}")
