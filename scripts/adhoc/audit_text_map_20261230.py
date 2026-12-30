"""2026-12-30 X-Mech map release checks. Inputs: map cache, assets and pins.
Print link, model and neighbour checks. Contact only public Pages for --routes.
"""

import argparse
import gzip
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fleet"))
import check_text_map as check
from map_assets import CACHE, OUT, PINS, SEED, LIMIT, SHARD, vectors, public_label
from map_inputs import profiles, CENSUS
from roots import mech_root


def verify_input(name):
    meta = json.loads((CACHE / (name + ".meta")).read_text())
    count = 0
    with (CACHE / (name + ".jsonl")).open() as source:
        for line in source:
            key, label, url, _ = json.loads(line)
            label = public_label(name, label)
            if check.UNSAFE.search(" ".join([key, label, url])):
                raise ValueError(f"{name}: disclosure check failed at row {count + 1}")
            if name in check.COMPACT and (not key or not unquote(url).endswith("=" + key)):
                raise ValueError(f"{name}: cannot deduce URL at row {count + 1}")
            if not label.strip():
                raise ValueError(f"{name}: empty label at row {count + 1}")
            count += 1
    assert count == meta["count"] == CENSUS[name]["files"] - (26 if name == "TraitMech" else 0)
    print(name, count, "label and route checks", flush=True)


def routes(name):
    profile = next(url for item, _, url, _ in profiles() if item == name)
    examples = [profile]
    if name in PINS:
        with (CACHE / (name + ".jsonl")).open() as f:
            examples.append(json.loads(next(f))[2])
            if name == "RNATraitsMech":
                examples += [json.loads(line)[2] for line in f]
    for url in examples:
        assert not check.UNSAFE.search(url)
        if url.startswith("https://culturebotai.github.io/"):
            result = subprocess.check_output(
                [
                    "curl",
                    "--retry",
                    "2",
                    "--max-time",
                    "30",
                    "-fLsS",
                    "--proto",
                    "=https",
                    "-o",
                    "/dev/null",
                    "-w",
                    "%{response_code} %{size_download}",
                    url,
                ],
                text=True,
            )
            status, size = result.split()
            assert status == "200" and int(size) > 100
            print(name, "Pages", status, size, flush=True)
        else:
            prefix = "https://github.com/CultureBotAI/" + name + "/blob/" + PINS[name] + "/"
            assert url.startswith(prefix)
            item = PINS[name] + ":" + unquote(url[len(prefix) :])
            size = int(subprocess.check_output(["git", "-C", mech_root(name), "cat-file", "-s", item]))
            assert size > 0
            print(name, "pinned Git source", size, flush=True)


def matches(only):
    # Use NumPy, independent of the Faiss search used in the projection.
    import numpy as np

    index = json.loads((OUT / "index.json").read_text())
    rng = np.random.default_rng(SEED)
    refs, examples = {}, {}
    for name, source in index["sources"].items():
        data, _ = vectors(name)
        picked = np.sort(rng.choice(len(data), min(LIMIT, len(data)), replace=False))
        refs[name] = (data[picked], picked + source["start"])
        rows = range(len(data)) if name == "RNATraitsMech" else [0, len(data) // 2, len(data) - 1]
        examples[name] = [(i, data[i].copy()) for i in rows]
    for name, rows in examples.items():
        if only and name != only:
            continue
        for i, query in rows:
            item = index["sources"][name]["shards"][i // SHARD]
            row = json.loads(gzip.decompress(check.checked_bytes(OUT, item)))[i % SHARD]
            scores = [(np.sum(ref * query, axis=1), ids) for key, (ref, ids) in refs.items() if key != name]
            ranked = sorted([float(np.max(s)) for s, _ in scores], reverse=True)
            for j, (match, score) in enumerate(zip(row[-4::2], row[-3::2])):
                exact = next(float(s[ids == match][0]) for s, ids in scores if match in ids)
                assert abs(exact - ranked[j]) < 1e-5 and abs(exact - score / 1000) < 0.00051, (
                    name,
                    i,
                    match,
                )
        print(name, len(rows) * 2, "cosine matches checked", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("check", choices=["input", "routes", "matches"])
    parser.add_argument("--only")
    parser.add_argument("--skip", nargs="+", default=[])
    args = parser.parse_args()
    if args.check == "matches":
        matches(args.only)
    else:
        names = sorted(PINS) if args.check == "input" else [r[0] for r in profiles()]
        for name in [args.only] if args.only else names:
            if name not in args.skip:
                (routes if args.check == "routes" else verify_input)(name)
