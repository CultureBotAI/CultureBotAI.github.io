"""X-Mech refresh, 2026-12-20. Audit pinned claims without modifying hub inputs.

Input: --snapshot with revisions.json and detached sparse checkouts. While a
checkout runs, --object-stores may point to read-only repositories providing
the same Git objects. No worktree files are used for record counts. Output:
_fleet/reviews/refresh-20261220/claims.json for the original edition.
For another --base supply --output in a new directory. Run --plan and --only AssayMech
before the complete comparison. With --current, check the updated hub sources and allow a new inventory.
"""
from __future__ import annotations

import argparse
import collections
import io
import json
from pathlib import Path
import re
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[2]
BASE = "039e1672dd4d60f015b0307c4f216e39a7289522"
sys.path.insert(0, str(ROOT / "scripts/fleet"))
import roots

OUTPUT = ROOT / "_fleet/reviews/refresh-20261220/claims.json"
SOURCES = [
    "_fleet/fleet_fragment.html", "_fleet/mechs_template.md", "resources.md",
    "index.md", "research.md", "microgrowagents.md", "culturemech.md",
    "mediaingredientmech.md", "communitymech.md", "kg-microbe.md",
]
GITHUB = re.compile(r'https://github\.com/CultureBotAI/([\w.-]+)/(?:blob|tree)/([0-9a-f]{40})/([^\s<>"()#]+)(?:#L(\d+(?:-L\d+)?))?')
CAPTION = re.compile(r'([\w./-]+)@([0-9a-f]{40})(?::(\d+))?')


def git(repo, *args, data=None):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-C", repo, *args], input=data, text=True
    )


def read(repo, sha, path):
    return git(repo, "show", f"{sha}:{path}")


def trees(repo, sha, paths):
    """Batch exact Git path lookups and separate missing paths from empty blobs."""
    ordered = sorted(set(paths))
    query = "".join(f"{sha}:{p}\n" for p in ordered)
    result = git(repo, "cat-file", "--batch-check=%(objectname)", data=query).splitlines()
    return {p: None if h.endswith(" missing") else h
            for p, h in zip(ordered, result, strict=True)}


def reference_rows(fragment, variable):
    body = fragment.split(f"var {variable} = [", 1)[1].split("\n  ];", 1)[0]
    return [{k: json.loads(v) for k, v in
             re.findall(r'(\w+):\s*("(?:[^"\\]|\\.)*"|true|false|\d+)', line)}
            for line in body.splitlines() if "{ " in line]


def summarize_records(repo, sha, folder, name):
    """Inspect only the three small changed inventories, and report aggregates."""
    rows = []
    paths = git(repo, "ls-tree", "-r", "--name-only", sha, folder).splitlines()
    files = sorted(p for p in paths if p.endswith(".yaml"))
    objects = subprocess.check_output(["git", "--no-optional-locks", "-C", repo,
                                       "cat-file", "--batch"],
                                      input="".join(f"{sha}:{p}\n" for p in files).encode())
    stream = io.BytesIO(objects)
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    for path in files:
        _, kind, size = stream.readline().split()
        text = stream.read(int(size)).decode()
        if kind != b"blob" or stream.read(1) != b"\n":
            raise ValueError(f"Expected record blob at {sha}:{path}")
        rows.append(json.loads(text) if text.lstrip().startswith("{")
                    else yaml.load(text, Loader=loader))
    if stream.read() or not rows:
        raise ValueError(f"Unexpected record count for {name}")
    counts = dict(records=len(rows))
    if name == "HabitatMech":
        grounding = collections.Counter(r["grounding_status"] for r in rows)
        counts["grounding_status"] = grounding
        counts["ontology_grounded"] = len(rows) - grounding["UNGROUNDED"] - grounding["NOT_APPLICABLE"]
        counts["mapping_status"] = collections.Counter(r["mapping_status"] for r in rows)
        counts["multiple_distinct_sources"] = sum(
            len({a["source"] for a in r["source_attestations"] if a.get("source")}) >= 2
            for r in rows)
        return counts
    counts["categories"] = collections.Counter(c for r in rows for c in r["categories"])
    if name == "AssayMech":
        counts["record_kinds"] = collections.Counter(r["record_kind"] for r in rows)
        counts["with_METPO_grounding"] = sum(
            any(g["term_id"].startswith("METPO:") for g in r.get("ontology_groundings", []))
            for r in rows)
    if name == "CofactorMech":
        counts["multiple_categories"] = sum(len(r["categories"]) > 1 for r in rows)
        counts["primary_CHEBI_ids"] = sum(r["chemical_id"].startswith("CHEBI:") for r in rows)
        counts["graph_records"] = sum(bool(r.get("causal_graphs")) for r in rows)
        counts["graphs"] = sum(len(r.get("causal_graphs", [])) for r in rows)
    links = collections.defaultdict(list)
    for r in rows:
        for link in r.get("related_records", []):
            links[link["corpus"]].append((r["id"], link))
    counts["cross_references"] = {}
    for target, pairs in links.items():
        counts["cross_references"][target] = {
            "links": len(pairs), "owners": len({r for r, _ in pairs}),
            "targets": len({l["identifier"] for _, l in pairs}),
            "distinct_source_paths": len({l["source_path"] for _, l in pairs if l.get("source_path")}),
            "relations": collections.Counter(l["relation"] for _, l in pairs),
            "status": collections.Counter(l["status"] for _, l in pairs if l.get("status")),
            "with_evidence": sum(bool(l.get("evidence")) for _, l in pairs),
        }
    return counts


def check_anchor(repo, path, cited, new, anchor):
    """Map both endpoints from the cited version, even for --current (#859)."""
    after = read(repo, new, path).splitlines()
    source = after if cited == new else read(repo, cited, path).splitlines()
    lines = [int(i) for i in anchor.split("-L")]
    if not 1 <= lines[0] <= lines[-1] <= len(source):
        raise ValueError(f"Invalid anchor {path}#L{anchor} at {cited}")
    moved = {}
    for line in lines:
        before = source[line - 1]
        if line <= len(after) and after[line - 1] == before:
            moved[line] = line
        elif after.count(before) == 1:
            moved[line] = after.index(before) + 1
        else:
            raise ValueError(f"Changed anchor {path} line {line}")
    if moved[lines[0]] > moved[lines[-1]]:
        raise ValueError(f"Reversed anchor {path}#L{anchor} at {new}")
    return moved


def source_check(repo, name, old, new, locators, *, current=False):
    if git(repo, "rev-parse", "--verify", new + "^{commit}").strip() != new:
        raise ValueError(f"{name} pin unavailable")
    directories = set(roots._record_dirs(name))
    tracked = set(directories) | {p for p, _ in locators}
    for rev in (old, new):
        tracked.update(p for p in git(repo, "ls-tree", "--name-only", rev).splitlines()
                       if p.startswith("LICENSE"))
        tracked.update(p for p in git(repo, "ls-tree", "-r", "--name-only", rev, "src").splitlines()
                       if "/schema/" in p and p.endswith(".yaml"))
    compared = [trees(repo, rev, tracked) for rev in (old, new)]
    a, b = compared
    missing = sorted(p for p in tracked if b[p] is None and (p in directories or p in dict(locators)))
    if missing:
        raise ValueError(f"{name} missing sources {missing}")
    changed = sorted(p for p in tracked if a[p] != b[p])
    anchors = {}
    for p, idx in locators:
        if idx is None:
            continue
        moved = check_anchor(repo, p, new if current else old, new, idx)
        anchors.update({(p, line): target for line, target in moved.items()})
    result = {
        "previous": old, "sha": new,
        "record_trees": {p: b[p] for p in directories},
        "changed_record_trees": sorted(directories.intersection(changed)),
        "source_locators": len(locators), "anchored_locators": sum(bool(i) for _, i in locators),
        "moved_lines": {f"{p}#L{line}": n for (p, line), n in anchors.items() if line != n},
        "changed_locator_sources": sorted(set(dict(locators)).intersection(changed)),
        "changed_licenses": [p for p in changed if p.startswith("LICENSE")],
        "changed_schema_files": [p for p in changed if "/schema/" in p],
    }
    if name in {"AssayMech", "HabitatMech", "CofactorMech"}:
        folder, = directories
        result["recount"] = summarize_records(repo, new, folder, name)
    print(name, result["source_locators"], "locators", result["changed_record_trees"],
          result["changed_locator_sources"], flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=BASE, help="Hub revision before the refresh")
    parser.add_argument("--output", type=Path, help="New review's claims.json")
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--object-stores", type=Path)
    parser.add_argument("--only", choices=roots.ORDER)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--current", action="store_true", help="Audit the revised hub at the new pins")
    args = parser.parse_args()
    if args.base != BASE and (args.output is None or
                              args.output.resolve().is_relative_to(OUTPUT.parent.resolve())):
        parser.error("A new --base requires --output outside the December 20 review")
    output = args.output or OUTPUT
    dest = output if not args.only else output.with_name(f"claims-{args.only}.json")
    pins = json.loads((args.snapshot / "revisions.json").read_text())["mechs"]
    old = {r["mech"]: r["source_revision"] for r in
           json.loads(read(ROOT, args.base, "_fleet/data/mech_stats.json"))["mechs"]}
    if set(pins) != set(roots.ORDER) or not set(old) <= set(pins):
        raise ValueError("Corpus sources do not match the planned inventory")
    if args.current:
        if output.resolve().is_relative_to(OUTPUT.parent.resolve()):
            parser.error("Use a new output directory for current sources")
        by_sha = {row["sha"]: name for name, row in pins.items()}
        sources = {p: (ROOT / p).read_text() for p in SOURCES}
    else:
        if set(old) != set(pins):
            raise ValueError("Corpus scope changed. Audit new sources with --current")
        by_sha = {v: k for k, v in old.items()}
        sources = {p: read(ROOT, args.base, p) for p in SOURCES}
    fragment = sources["_fleet/fleet_fragment.html"]
    pairs = re.findall(r'<div class="pair"><b>([^<]+)</b><i>→</i><b class="to">([^<]+)</b>',
                       sources["_fleet/mechs_template.md"])
    arrows = reference_rows(fragment, "XREFS")
    hub = reference_rows(fragment, "HUB")
    if sorted((row["from"], row["to"]) for row in arrows) != sorted(pairs) or not pairs:
        raise ValueError("Disagreement between directed XREFS lists")
    evidence = {"hub_base": args.base, "directed_pairs": len(pairs),
                "hub_relationships": len(hub), "projects": {}}
    citations = collections.defaultdict(list)
    for text in sources.values():
        for repo, sha, path, line in GITHUB.findall(text):
            if sha in by_sha:
                if repo.lower() != pins[by_sha[sha]]["repo"].lower():
                    raise ValueError("Source repository mismatch")
                citations[by_sha[sha]].append((path.rstrip(".,"), line or None))
        for path, sha, line in CAPTION.findall(text):
            if sha in by_sha:
                citations[by_sha[sha]].append((path, line or None))
    print(len(pairs), "matching pairs;", len(hub), "hub relationships;",
          sum(len(v) for v in citations.values()), "source citations")
    if args.plan:
        return
    stores = args.object_stores or args.snapshot / "mechs"
    for name in [args.only] if args.only else sorted(pins):
        current = pins[name]["sha"]
        row = source_check(stores / name, name, old.get(name, current), current, citations[name],
                           current=args.current)
        if name not in old:
            row.update(previous=None, changed_record_trees=None, changed_locator_sources=None)
        evidence["projects"][name] = row
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    print(dest, dest.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
