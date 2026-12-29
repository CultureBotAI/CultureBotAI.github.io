"""December 20, 2026 X-Mech website re-audit. Compare two independent
browser records and explicit editorial decisions to the prior 24 criteria.
Default is a dry run. --write replaces site_features.json and the delta report
only after all 16 catalogues and both sets of evidence have been validated.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/fleet"))
from assemble_page import validate_site_features
from roots import ORDER

BASE = "039e1672dd4d60f015b0307c4f216e39a7289522"
REVIEWS = ROOT / "_fleet/reviews/site-features-20261220"
TARGET = "_fleet/data/site_features.json"
DAY = "2026-12-20"
NEW = {
    "catalogue_tree": {
        "label": "Record tree",
        "definition": "Explore a category, choose an entry and open its full record from the tree.",
        "criteria": "Present when the tree reaches a full record. Partial when only some categories are available or a step fails.",
    },
    "content_profile": {
        "label": "Card features",
        "definition": "A compact strip shows which sections each record contains. Filters select records with or without those sections.",
        "criteria": "Present when both filter states agree with the strip and unassessed content stays distinct where supplied. Partial when only some of these controls work.",
    },
    "causal_diagrams": {
        "label": "Causal diagrams",
        "definition": "At least one record shows a directed mechanism and a route to its supporting evidence.",
        "criteria": "The marker records availability. Check the evidence note for scope. A table alone does not qualify. Partial means a diagram lacks a usable evidence path. Inapplicable when the catalogue explicitly excludes causal mechanisms.",
    },
    "shared_map": {
        "label": "CLAW maps",
        "definition": "The public corpus maps use the shared CLAW viewer and let readers open records from the map.",
        "criteria": "Present for all applicable modes. Partial for a preview, mixed viewers or incomplete record navigation. Missing means a map uses only a local viewer. Inapplicable means there is no corpus map.",
    },
}


def read(path):
    return json.loads((REVIEWS / path).read_text())


def validate_evidence(name, audit, skeptic, keys):
    sha = audit["deployed_revision"]
    for review in audit, skeptic:
        if (review["name"] != name or review["deployed_revision"] != sha
                or review["checked_on"] != DAY or set(review["features"]) != keys):
            raise ValueError(f"{name} has missing or inconsistent observations")
        for key, row in review["features"].items():
            if not row["url"].startswith("https://") or not row["note"].strip():
                raise ValueError(f"Missing source for {name} {key}")
    for entry in [audit["before"], audit["after"]]:
        if (entry["id"] != skeptic["deployment"]["id"] or entry["sha"] != sha
                or not entry["success"] or not entry["request"]
                or parsedate_to_datetime(entry["served"]) < datetime.fromisoformat(entry["created"])):
            raise ValueError(f"{name} changed deployment or had stale HTML")
    dep = skeptic["deployment"]
    if (dep["state"] != "success" or dep["revision"] != sha or
            parsedate_to_datetime(skeptic["last_modified"]) < datetime.fromisoformat(dep["created_at"])):
        raise ValueError(f"{name} second browser session could not confirm deployment")


def build(names):
    document = json.loads(subprocess.check_output(["git", "show", BASE + ":" + TARGET], cwd=ROOT))
    # Add the original four columns only when replaying the 24-feature baseline.
    if not set(NEW).intersection(document["catalogue"]):
        document["catalogue"] = {**NEW, **document["catalogue"]}
        document["groups"].insert(0, {"title": "Explore", "features": list(NEW)})
    if len(document["catalogue"]) != 28 or not set(NEW) <= document["catalogue"].keys():
        raise ValueError("Expected the complete 28-feature rubric")
    document["checked_on"] = DAY
    document["scope"] = (
        "Two independent Chrome reviews examined 28 features on each of 16 corpus sites. "
        "We checked the served revision against GitHub Pages and compared findings across sites. "
        "The evidence describes the controls and example records tested. A working diagram on one "
        "record does not establish coverage across a catalogue. The map column measures adoption "
        "of the shared CLAW viewer. Each map keeps its own scientific inputs."
    )
    decisions = read("decisions.json")
    changes, unresolved = {}, []
    for name in names:
        audit, skeptic = (read(f"{role}/{name}.json") for role in ("audit", "skeptic"))
        validate_evidence(name, audit, skeptic, set(document["catalogue"]))
        old = document["mechs"][name]
        if old["site"] != audit["site"]:
            raise ValueError(f"Verify changed site for {name}")
        features = {}
        delta = {}
        for key in document["catalogue"]:
            first, second = audit["features"][key], skeptic["features"][key]
            decision = decisions.get(name, {}).get(key)
            if not decision and first["status"] != second["status"]:
                unresolved.append((name, key, first["status"], second["status"]))
            if decision:
                if not decision["reason"].strip():
                    raise ValueError(f"Missing decision for {name} {key}")
                row = {"audit": first, "skeptic": second, "editor": decision.get("verdict")}[decision["use"]]
            else:
                row = first
            features[key] = {field: row[field] for field in ("status", "note", "url")}
            previous = old["features"].get(key, {}).get("status")
            if previous != row["status"]:
                delta[key] = [previous, row["status"]]
        changes[name] = delta
        document["mechs"][name] = dict(site=old["site"], repository=old["repository"],
                                        deployed_revision=audit["deployed_revision"], features=features)
    return document, changes, unresolved


def main():
    global BASE, DAY, REVIEWS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="Pre-refresh hub commit, together with --date")
    parser.add_argument("--date", type=date.fromisoformat, help="UTC review date")
    parser.add_argument("--only", choices=ORDER, action="append")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if bool(args.date) != bool(args.base):
        parser.error("Specify both --date and --base for a new review")
    if args.date:
        BASE = args.base
        DAY = args.date.isoformat()
        REVIEWS = ROOT / f"_fleet/reviews/site-features-{args.date:%Y%m%d}"
    names = args.only or ORDER
    doc, changes, unresolved = build(names)
    for item in unresolved:
        print(*item)
    print(len(names), "sites,", len(doc["catalogue"]), "criteria,", len(unresolved), "unresolved")
    if args.only:
        if args.write:
            raise ValueError("Partial reviews cannot advance the baseline")
        return
    if unresolved:
        raise SystemExit("Resolve all conflicting findings before publishing")
    validate_site_features(doc, ORDER)
    for name, rows in read("decisions.json").items():
        if name not in ORDER or set(rows) - set(doc["catalogue"]):
            raise ValueError("Unknown catalogue or criterion in decisions")
    for key in doc["catalogue"]:
        print(key, dict(Counter(v["features"][key]["status"] for v in doc["mechs"].values())))
    if args.write:
        for path, data in [(ROOT / TARGET, doc), (REVIEWS / "changes.json", changes)]:
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
            if json.loads(path.read_text()) != data:
                raise ValueError(f"Failed to persist {path}")


if __name__ == "__main__":
    main()
