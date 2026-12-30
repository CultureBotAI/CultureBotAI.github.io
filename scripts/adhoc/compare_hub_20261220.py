"""December 20, 2026 X-Mech refresh. Compare hub inputs with the prior commit.
Print a Markdown report or write the dated review counts.md with --write.
For later editions specify both --base and --date.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/fleet"))
from card_markup import card_figures

BASE = "039e1672dd4d60f015b0307c4f216e39a7289522"


def snapshot(base=None):
    def read(path):
        if base:
            return subprocess.check_output(["git", "show", f"{base}:_fleet/{path}"],
                                           cwd=ROOT, text=True)
        return (ROOT / "_fleet" / path).read_text()
    cards = card_figures(read("mechs_template.md"))
    stats = json.loads(read("data/mech_stats.json"))
    mechs = {m["mech"]: m for m in stats["mechs"]}
    prs = {m.get("mech", m["repo"]): m["merged_prs"]
           for m in stats["mechs"] + stats["additional_repositories"]}
    graph = json.loads(read("data/fleet_data.json"))
    edges = {row["a"] + "|" + row["b"]: row["n"] for row in graph["vocab_edges"]}
    terms = json.loads(read("data/recent_terms.json"))
    if set(mechs) != set(cards) or sum(prs.values()) != stats["merged_prs_total"]:
        raise ValueError("Inconsistent project totals")
    if any(r["source_revision"] != mechs[r["mech"]]["source_revision"] for r in terms["mechs"]):
        raise ValueError("Recent additions use different pins")
    return dict(cards=cards, stats=mechs, prs=prs, edges=edges, terms=terms,
                voc=set(graph["voc"]), heat=graph["heat"], records=graph["cells"])


def number(value):
    return "—" if value is None else f"{value:,}"


def pair(a, b):
    return number(b) if a == b else f"{number(a)} → {number(b)}"


def edge_changes(only=None):
    def terms(raw):
        return {t["id"]: t for t in json.loads(raw)["terms"]}

    out = []
    updated = repinned = 0
    existed = set(subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", BASE, "--", "assets/fleet/edges"],
        cwd=ROOT, text=True).splitlines())
    for asset in sorted((ROOT / "assets/fleet/edges").glob("*.json")):
        if only and asset.stem != only:
            continue
        if str(asset.relative_to(ROOT)) not in existed:
            continue  # New pairs have no historical examples to compare.
        raw = subprocess.check_output(["git", "show", f"{BASE}:{asset.relative_to(ROOT)}"], cwd=ROOT)
        current = asset.read_bytes()
        if raw == current:
            continue
        before, after = terms(raw), terms(current)
        if before == after:
            repinned += 1
            continue
        updated += 1
        added, removed = after.keys() - before.keys(), before.keys() - after.keys()
        revised = sum(before[k] != after[k] for k in before.keys() & after.keys())
        def ids(keys):
            return ", ".join(sorted(keys)) or "—"
        out.append(f'| {asset.stem.replace("--", " and ")} | {ids(added)} | {ids(removed)} | {revised:,} |')
    lines = ["", "## Overlap files", ""]
    if repinned:
        lines.append(f"{repinned} {'file changed its references' if repinned == 1 else 'files changed references'} "
                     "while keeping the same term data.")
    if not updated:
        return [*lines, "All shared identifiers and their examples stayed the same."]
    return [*lines, f"Shared identifiers or examples changed in {updated} overlap "
            f"{'file' if updated == 1 else 'files'}.", "",
            "| Pair | Added | Removed | Existing terms with changed details |",
            "|---|---|---|---:|", *out]


def comparison(a, b, day):
    out = [f"# Directory changes on {day:%B %d, %Y}", "",
           f"Compared with [the previous hub](https://github.com/CultureBotAI/CultureBotAI.github.io/commit/{BASE}). "
           "An arrow shows the previous and current values. A dash marks a count that was not collected or does not apply. "
           "The cards follow each catalogue’s publication rules. The census counts the underlying logical records.", "",
           "| Project | Card | Census | Reviewed | Merged PRs | Changed prefix counts |",
           "|---|---:|---:|---:|---:|---:|"]
    for name in b["prs"]:
        prs = pair(a["prs"].get(name), b["prs"][name])
        if name not in b["cards"]:
            out.append(f"| {name} | — | — | — | {prs} | — |")
            continue
        old, new = a["stats"].get(name, {}), b["stats"][name]
        card = pair(a["cards"].get(name), b["cards"][name])
        cells = sum(a["heat"].get(name, {}).get(v, 0) != b["heat"][name].get(v, 0)
                    for v in a["voc"] | b["voc"])
        out.append(f'| {name} | {card} | {pair(old.get("records"), new["records"])} | '
                   f'{pair(old.get("reviewed"), new["reviewed"])} | {prs} | {cells} |')
    for key, label in [("cards", "Card entries"), ("prs", "Merged pull requests")]:
        out.extend(["", f'{label} total {pair(sum(a[key].values()), sum(b[key].values()))}.'])
    totals = [sum(row["records"] for row in s["stats"].values()) for s in (a, b)]
    out.extend(["", f'Census total {pair(*totals)}.'])
    out.extend(["", f'Vocabulary count {pair(len(a["voc"]), len(b["voc"]))}. '
                f'Overlap count {pair(len(a["edges"]), len(b["edges"]))}.'])
    if a["voc"] == b["voc"] and a["edges"].keys() == b["edges"].keys():
        out.extend(["", "The same vocabularies and pairs appear in both snapshots."])
    for label, left, right in [("Added", a, b), ("Removed", b, a)]:
        for key in ("voc", "edges"):
            names = sorted(set(right[key]) - set(left[key]))
            kind = "vocabularies" if key == "voc" else "overlaps"
            if names:
                out.extend(["", f'{label} {kind} include {", ".join(names)}.'])
    out.extend(["", "## Changed heatmap values", "",
                "A record can contain more than one occurrence of the same prefix.", "",
                "| Catalogue | Prefix | Occurrences | Matching records |", "|---|---|---:|---:|"])
    first_value = len(out)
    for name in sorted(a["heat"].keys() | b["heat"].keys()):
        for voc in sorted(a["voc"] | b["voc"]):
            key = name + "--" + voc
            occurrences = [s["heat"].get(name, {}).get(voc, 0) for s in (a, b)]
            records = [s["records"].get(key, 0) for s in (a, b)]
            if occurrences[0] != occurrences[1] or records[0] != records[1]:
                if name not in a["heat"]:
                    occurrences[0] = records[0] = None
                out.append(f"| {name} | {voc} | {pair(*occurrences)} | {pair(*records)} |")
    if first_value == len(out):
        out[-2:] = ["Occurrence and matching record counts stayed the same throughout the heatmap."]
    out.extend(["", "## Changes in the number of shared identifiers", "",
                "| Pair | Distinct shared identifiers |", "|---|---:|"])
    for edge in sorted(set(a["edges"]) | set(b["edges"])):
        old, new = a["edges"].get(edge, 0), b["edges"].get(edge, 0)
        if old != new:
            out.append(f'| {edge.replace("|", " and ")} | {pair(old, new)} |')
    if a["edges"] == b["edges"]:
        out[-2:] = ["Shared identifier totals stayed the same for every pair."]
    out.extend(edge_changes())
    count = sum(len(row["records"]) for row in b["terms"]["mechs"])
    highlights = b["terms"]["latest_across_suite"]
    newest = [dict(row["records"][0], mech=row["mech"]) for row in b["terms"]["mechs"]]
    newest.sort(key=lambda r: (datetime.fromisoformat(r["added_at"]), r["mech"], r["id"]),
                reverse=True)
    if highlights != newest[:5]:
        raise ValueError("The five highlights must draw one latest addition per catalogue")
    out.extend(["", "## Recent additions", "",
                f'The page lists {count} recent entries across the catalogues. '
                'The highlights show one entry from each of the five catalogues with the most recent additions.', ""])
    for item in highlights:
        out.append(f'- {item["added_date"]} · {item["mech"]} · [{item["label"]}]({item["url"]})')
    if "latest_updates" in b["terms"]:
        out.extend(["", "## Latest record edits", ""])
        for item in b["terms"]["latest_updates"]:
            out.append(f'- {item["updated_date"]} · {item["mech"]} · [{item["label"]}]({item["url"]})')
    return "\n".join(out) + "\n"


def save_report(day, report):
    target = ROOT / f"_fleet/reviews/refresh-{day:%Y%m%d}/counts.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(report)
    if target.read_text() != report:
        raise ValueError("Incomplete comparison report")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=BASE, help="Hub revision before the refresh")
    parser.add_argument("--date", type=datetime.fromisoformat, help="Review date (YYYY-MM-DD)")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--edges", action="store_true", help="Preview only the overlap comparison")
    parser.add_argument("--pilot", action="store_true", help="Preview the TraitMech and AssayMech overlap")
    args = parser.parse_args()
    original_day = datetime(2026, 12, 20)
    if args.base != BASE and (args.date is None or args.date.date() == original_day.date()):
        parser.error("A new --base requires --date outside the December 20 review")
    if args.base == BASE and args.date and args.date.date() != original_day.date():
        parser.error("Specify the corresponding --base for a new review date")
    day = args.date or original_day
    BASE = args.base
    if args.edges or args.pilot:
        print("\n".join(edge_changes("TraitMech--AssayMech" if args.pilot else None)))
        sys.exit(0)
    report = comparison(snapshot(BASE), snapshot(), day)
    if args.write:
        save_report(day, report)
    print(report, end="")
