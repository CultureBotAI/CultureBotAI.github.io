"""2026-12-20 hub refresh. Run fleet stages on SNAP/mechs, re-open the
generated JSON and verify committed-input revisions, row counts and assets.
Logs and revisions live under SNAP. Use --plan, --canary, then --run after
freeze_hub_20261220.py has verified the complete checkout.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
snap = Path(os.environ["SNAP"]).resolve(strict=True)
os.environ["MECHS_ROOT"] = str(snap / "mechs")
fleet = root / "scripts/fleet"
sys.path.insert(0, str(fleet))
import roots

data = root / "_fleet/data"
assets = root / "assets/fleet"
pins = {m: row["sha"] for m, row in json.loads((snap / "revisions.json").read_text())["mechs"].items()}
outputs = dict(prefix_census="prefix_census", build_subsets="subsets_summary",
               build_cells="cells_summary", build_data="fleet_data",
               mech_stats="mech_stats", recent_terms="recent_terms")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_checkout(log):
    counts = {}
    for line in (snap / log).read_text().splitlines():
        if not line.endswith(" records verified"):
            continue
        name, sha, count, _, _ = line.split()
        require(sha == pins[name] == roots.head(name), name)
        counts[name] = int(count)
    return counts


def verify(stage, counts):
    doc = json.loads((data / (outputs[stage] + ".json")).read_text())
    if stage in ("prefix_census", "build_subsets", "build_cells"):
        require(doc["_revisions"] == pins, stage)
    if stage == "prefix_census":
        require({m: doc[m]["files"] for m in pins} == counts, "Record counts")
    if stage in ("build_cells", "build_subsets"):
        kind = "cells" if stage == "build_cells" else "edges"
        expected = {k.replace("|", "--") + ".json": v for k, v in doc[kind].items()}
        require(set(expected) == {p.name for p in (assets / kind).glob("*.json")}, kind)
        for file, meta in expected.items():
            raw = (assets / kind / file).read_bytes()
            payload = json.loads(raw)
            if kind == "cells":
                require(hashlib.sha256(raw).hexdigest() == meta["sha256"], file)
            else:
                require(meta["n"] == payload["n"] == len(payload["terms"]), file)
                require(meta["by"] == payload["by"], file)
        print(len(expected), "verified", kind)
    if stage == "build_data":
        require(set(doc["order"]) == set(pins), "Graph members")
        require(doc["vocab_edges"] and doc["cells"] and doc["heat"], "Incomplete hub data")
    if stage in ("mech_stats", "recent_terms"):
        require({r["mech"]: r["source_revision"] for r in doc["mechs"]} == pins, stage)
        if stage == "mech_stats":
            require({r["mech"]: r["records"] for r in doc["mechs"]} == counts, stage)
        else:
            require(len(doc["latest_across_suite"]) == 5, stage)
            for row in doc["mechs"]:
                require(len(row["records"]) == min(counts[row["mech"]], 5), row["mech"])
    print(stage, "verified", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--canary", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--verify", action="store_true")
    parser.add_argument("--start", choices=outputs, default="prefix_census")
    args = parser.parse_args()
    require(set(pins) == set(roots.ORDER), "Pin set")
    require(all((fleet / (s + ".py")).is_file() for s in outputs), "Pipeline scripts")
    if args.plan:
        print(len(pins), "projects", list(outputs))
        return
    if args.canary:
        import prefix_census
        counts = check_checkout("freeze-canary.log")
        require(list(counts) == ["AssayMech"], "Canary needs AssayMech")
        prefix_census.ORDER = list(counts)
        log = snap / "census-canary.log"
        log.write_text(json.dumps(prefix_census.census()))
        actual = json.loads(log.read_text())
        require(actual["_revisions"] == {"AssayMech": pins["AssayMech"]}, "Bad revision")
        require(actual["AssayMech"]["files"] == counts["AssayMech"] and
                actual["AssayMech"]["prefixes"], "Empty census")
        print(log, "verified")
        return
    counts = check_checkout("freeze.log")
    require(set(counts) == set(pins), "Incomplete checkout verification")
    for stage in outputs:
        if args.run and list(outputs).index(stage) >= list(outputs).index(args.start):
            print("Starting", stage, flush=True)
            with (snap / (stage + ".log")).open("w") as handle:
                subprocess.run([sys.executable, "-Bu", fleet / (stage + ".py")],
                               stdout=handle, stderr=subprocess.STDOUT, check=True, cwd=root)
        verify(stage, counts)


if __name__ == "__main__":
    main()
