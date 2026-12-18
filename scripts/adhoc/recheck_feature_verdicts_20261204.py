#!/usr/bin/env python3
"""Run the existing feature audit on changed browsers for the December 4 hub PR.

Input: one public corpus site. Output: a fresh ignored raw browser capture.
The verified historical captures remain at their original paths.
"""
import argparse
from pathlib import Path
import sys

import revalidate_group_a_20261119 as group_a
import revalidate_group_b_20261119 as group_b
import revalidate_root_sites_20261119 as root_sites

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mech", choices=["AIMech", "CellStructureMech", "DUFMech", "MediaIngredientMech", "PathwayMech"])
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    out = ROOT / ".temp/feature-verdicts-20261204" / f"attempt-{args.attempt}"
    capture = out / args.mech
    if args.plan:
        print(f"{args.mech}: full Chrome recheck under {capture}")
        return
    if capture.exists():
        raise FileExistsError(capture)
    capture.mkdir(parents=True)
    if args.mech in group_a.GROUP:
        group_a.OUT, group_a.CACHE = capture, capture / "downloads"
        group_a.run(args.mech, "audit")
    elif args.mech in group_b.GROUP:
        group_b.OUT, group_b.TEMP = capture, capture / "downloads"
        sys.argv = [sys.argv[0], "--mech", args.mech]
        group_b.main()
    else:
        sys.argv = [sys.argv[0], "--mech", args.mech, "--output", str(capture / "raw.json"),
                    "--screenshots", str(capture / "screenshots")]
        root_sites.main()


if __name__ == "__main__":
    main()
