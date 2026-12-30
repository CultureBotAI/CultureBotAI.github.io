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
from project_sites import reviewed_site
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
    # Before #782 only EdgeMech was outside the census. Distinguish an
    # absent file at that revision from malformed or incomplete modern data.
    if git("ls-tree", "--name-only", revision, "--", "_fleet/data/project_sites.json"):
        projects = read("data/project_sites.json")
    else:
        edge = read("infrastructure.json")["members"]["EdgeMech"]
        projects = {"EdgeMech": {"repository": "https://github.com/" + edge["repository"],
                                 "site": edge["site"]}}
    pins = {p["repo"].lower(): sha(p["sha"]) for p in read("data/site_audit.json")["repositories"]}
    result = {}
    for name, entry in sorted(snapshot["mechs"].items()):
        repo = entry["github"]
        if repo.lower() != f"culturebotai/{name.lower()}" or not re.fullmatch(r"[A-Za-z0-9]+Mech", name):
            raise ValueError(f"Unexpected repository for {name}")
        if name in sites:
            site, pin = sites[name]["site"], pins[name.lower()]
        elif (name in projects and name == "RNATraitsMech"
              and projects[name].get("site") == "https://culturebotai.github.io/RNATraitsMech/"
              and projects[name].get("repository") == "https://github.com/" + repo):
            # The pre-census release listed the RNA browser without a record pin.
            site, pin = projects[name]["site"], None
        elif name in projects and reviewed_site(name, projects[name]):
            site, pin = projects[name]["site"], pins.get(name.lower())
        else:
            raise ValueError(f"{name}: missing reviewed website for public member")
        result[name] = {"repo": repo, "site": site, "pin": pin}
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


def table_row(*cells):
    print("| " + " | ".join("?" if c is None else str(c) for c in cells) + " |")


def header(*cells):
    table_row(*cells)
    table_row("---", *(["---:"] * (len(cells) - 1)))


def activity_cells(row, view):
    return [row.get(view, {}).get(k) for k in ("opened", "merged", "to_default", "commits")]


def local_count(item, name, field):
    values = item.get("rows", {}).get(name, {}).get(field)
    return len(values) if values is not None else None


def markdown(report):
    total = report["total"]
    hosts = report.get("machines", {})
    union = report.get("machine_union", {})
    observed = union.get("observed", {})
    print("# X-Mech activity\n")
    print(f"After the [hub refresh](https://github.com/{SITE_REPO}/commit/{report['refresh']}) "
          f"at {report['since']} through {report['end']} (UTC).")
    print(f"\nGitHub and Pages checks · {total['verified']}/{total['members']} verified "
          f"(fleet size {report['fleet_size']})")
    if hosts:
        reachable = sum("observed" in host for host in hosts.values())
        print(f"\nMacBooks reached · {reachable}/{len(hosts)}. "
              f"Readable local histories · {observed['read']}/{len(report['rows'])} Mechs.")

    print("\n## Overall\n")
    fields = ["PRs opened", "PRs merged", "To default", "Default commits"]
    header("Since", *fields, *(["Distinct local commits"] if hosts else []))
    for label, view, key in (("Hub refresh", "hub", "commits"), ("Each site's deployment", "native", "since_site")):
        table_row(label, *activity_cells(total, view), *([observed[key]] if hosts else []))
    print("\nOpened and merged PRs can overlap. A question mark means unavailable or unverified.")
    print("Hub counts use default-branch committer dates, including merges. For each site, the default "
          "column counts commits ahead of its deployed SHA. Site windows start at different times.")

    print("\n## By Mech since the hub refresh\n")
    local_fields = [*hosts, "Distinct local", "Outside default"] if hosts else []
    header("Mech", *fields, *local_fields)
    for name, row in report["rows"].items():
        local = [local_count(host, name, "commits") for host in hosts.values()]
        if hosts:
            local.extend(local_count(union, name, key) for key in ("commits", "outside_main"))
        table_row(f"[{name}](https://github.com/{row['repo']})", *activity_cells(row, "hub"), *local)
    local = [host.get("observed", {}).get("commits") for host in hosts.values()]
    if hosts:
        local.extend([observed["commits"], observed["outside_main"]])
    table_row("**Total**", *activity_cells(total, "hub"), *local)
    if hosts:
        print("\nMacBook columns count local commits. Distinct counts use each repository and SHA once "
              "across readable histories. Local and default-branch commits can overlap.")
        machines.markdown(report)

    print("\n## Individual Pages deployments\n")
    header("Mech", "Published (UTC)", *fields[:-1], "Ahead", *(["Distinct local"] if hosts else []))
    for name, row in report["rows"].items():
        when = row.get("deployment", {}).get("since")
        local = [local_count(union, name, "since_site")] if hosts else []
        table_row(f"[{name}]({row['site']})" if row.get("site") else name, when,
                  *activity_cells(row, "native"), *local)
    table_row("**Total**", "—", *activity_cells(total, "native"), *([observed["since_site"]] if hosts else []))
    for name, row in report["rows"].items():
        for key, reason in row["errors"].items():
            print(f"\n- {name} ({key}) {reason}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="One public manifest member for a canary")
    parser.add_argument("--plan", action="store_true", help="List the local HEAD scope offline")
    parser.add_argument("--json", action="store_true", help="Include PR numbers and commit IDs")
    parser.add_argument("--github-only", action="store_true", help="Skip all configured machine checks")
    parser.add_argument("--from-json", type=Path, help="Render a saved activity report offline")
    args = parser.parse_args()
    if args.from_json:
        if args.plan or args.only or args.json or args.github_only:
            parser.error("--from-json renders the saved selection and must be used alone")
        report = json.loads(args.from_json.read_text())
        markdown(report)
        return 1 if any(row["errors"] for row in report["rows"].values()) else 0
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
