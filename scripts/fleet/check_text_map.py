"""Validate the complete static X-Mech map against the census without ML dependencies."""

import argparse
from bisect import bisect_right
import gzip
import json
from pathlib import Path
import re
import struct
from urllib.parse import quote

from map_assets import OUT, COMPACT, LIMIT, SEED, SHARD, ROOT, digest, encoded, public_label, schema_notes
from map_inputs import CENSUS, MAX_TOKENS, MODEL, PINS, REV, WEIGHTS, CACHE, profiles
from participation import eligible
import aggregate_only
import build_subsets

HEX = re.compile(r"[0-9a-f]{64}")
UNSAFE = re.compile(r"[\x00-\x1f]|@[\w.-]+\.\w+|(?:^|\s)@[a-z0-9]|/Users/|mailto:", re.I)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_bytes(folder, item):
    path = item["path"]
    check(re.fullmatch(r"[a-zA-Z0-9-]+\.[a-f0-9]{16}\.bin", path), "Unsafe asset path")
    b = (folder / path).read_bytes()
    check(
        len(b) == item["bytes"] > 0
        and digest(b) == item["sha256"]
        and digest(b)[:16] == path.split(".")[1],
        f"{path} changed",
    )
    return b


def group_rank(group, total, starts, raw):
    neighbors = raw[2:] if group["base"] else raw[3:]
    check(len(neighbors) == 4 and all(type(i) is int for i in neighbors), "Invalid suggestions")
    a, s, b, t = neighbors
    check(0 <= a < total and 0 <= b < total and -1000 <= t <= s <= 1000, "Match outside range")
    check(len({bisect_right(starts, i) for i in (group["start"], a, b)}) == 3, "Wrong match project")


def check_profiles(meta, rows):
    check(
        meta["count"] == len(rows)
        and meta["model"] == REV
        and meta["tokens"] == MAX_TOKENS
        and meta["source"] is None
        and meta["sha256"] == digest(b"".join(encoded(row) + b"\n" for row in rows))
        and HEX.fullmatch(meta["vectors"]),
        "Stale profile inputs or model",
    )


def check_examples(folder, index, latest):
    check(len(index["examples"]) == len(latest), "Missing recent example")
    for example, row in zip(index["examples"], latest, strict=True):
        g = index["sources"][row["mech"]]
        local = example["local"]
        check(example["mech"] == row["mech"] and type(local) is int and 0 <= local < g["count"],
              "Invalid recent example")
        shard, offset = divmod(local, SHARD)
        blob = checked_bytes(folder, g["shards"][shard])
        item = json.loads(gzip.decompress(blob))[offset]
        url = g["base"] + quote(item[0], safe="") if g["base"] else item[2]
        check(item[1] == example["label"] and url == row["url"], "Stale recent example")


def validate(folder=OUT, compare_cache=False):
    """Check every shard, point and link. Optionally compare against the private inputs."""
    index = json.loads((folder / "index.json").read_text())
    check(index["schemas"] == schema_notes(), "Stale schema comparison")
    check(
        index["version"] == 1
        and index["asOf"] == CENSUS["_as_of"]
        and index["infrastructure"] == eligible("infrastructure")
        and index["chunk"] == SHARD
        and index["seed"] == SEED
        and index["limit"] == LIMIT
        and index["encoder"] == MODEL
        and index["revision"] == REV
        and index["weights"] == WEIGHTS,
        "Map version changed",
    )
    sources, projects = index["sources"], index["projects"]
    check(set(sources) == set(eligible("map_records")) == set(PINS), "Catalogue membership drift")
    rows = profiles()
    check_profiles(index["profiles"], rows)
    check(len(rows) == len(projects), "Missing project")
    if compare_cache:
        check(index["profiles"]["vectors"] == digest((CACHE / "projects.npy").read_bytes()),
              "Wrong profile vector checksum")
    for expected, row in zip(rows, projects):
        check([row["name"], row["summary"], row["url"]] == expected[:3], "Stale project profile")
        check(
            len(row["point"]) == 2 and all(type(x) is int and 0 < x < 65536 for x in row["point"]),
            "Invalid profile position",
        )
    check(len({tuple(p["point"]) for p in projects}) == len(projects), "Collapsed project profiles")
    count, start = index["count"], 0
    points = checked_bytes(folder, index["positions"])
    check(len(points) == 4 * count, "Positions truncated")
    files = {"index.json", index["positions"]["path"]}
    starts = [g["start"] for g in sources.values()]
    check(starts == sorted(starts), "Incorrect catalogue order")
    check(sum(g["landmarks"] for g in sources.values()) == index["landmarks"], "Wrong landmark count")
    for name, g in sources.items():
        n = g["count"]
        check(
            g["start"] == start
            and g["source"] == PINS[name]
            and g["model"] == REV
            and g["tokens"] == MAX_TOKENS
            and HEX.fullmatch(g["sha256"])
            and HEX.fullmatch(g["vectors"]),
            f"{name}: wrong revision, model or offset",
        )
        check(
            g["excluded"] == (aggregate_only.WIDTH if name == "TraitMech" else 0)
            and n + g["excluded"] == CENSUS[name]["files"]
            and n > 0
            and g["landmarks"] == min(LIMIT, n),
            f"{name}: wrong census",
        )
        check(len(g["shards"]) == (n + SHARD - 1) // SHARD, f"{name}: shard count")
        check(
            len(set(struct.iter_unpack("<HH", points[4 * start : 4 * (start + min(512, n))]))) > 1
            or n == 1,
            f"{name}: collapsed coordinates",
        )
        base = build_subsets.record_base(name, PINS[name])
        check(g["base"] == (base if name in COMPACT else ""), f"{name}: wrong URL base")
        fallback = f"https://github.com/CultureBotAI/{name}/blob/{PINS[name]}/"
        compared = 0
        if compare_cache:
            native = iter((CACHE / (name + ".jsonl")).read_text().splitlines())
        for item in g["shards"]:
            check(item["path"] not in files, "Repeated asset")
            files.add(item["path"])
            records = json.loads(gzip.decompress(checked_bytes(folder, item)))
            check(len(records) == min(n - compared, SHARD), f"{name}: missing label rows")
            for row in records:
                group_rank(g, count, starts, row)
                key, label = row[:2]
                check(
                    isinstance(key, str) and isinstance(label, str) and label.strip(),
                    f"{name}: missing label",
                )
                if g["base"]:
                    check(key and not UNSAFE.search(key + " " + label), f"{name}: invalid identity")
                else:
                    url = row[2]
                    check(
                        url.startswith((base, fallback))
                        and url not in {base, fallback}
                        and not UNSAFE.search(" ".join(row[:3])),
                        f"{name}: unsafe link or text",
                    )
                if name == "TraitMech":
                    aggregate_only.check_public_text(" ".join(row[:3]))
                if compare_cache:
                    link = base + quote(key, safe="") if g["base"] else row[2]
                    old_id, old_label, old_link, _ = json.loads(next(native))
                    check(
                        [key, label, link] == [old_id, public_label(name, old_label), old_link],
                        f"{name}: identity drift",
                    )
                compared += 1
        check(compared == n and (not compare_cache or next(native, None) is None), f"{name}: records lost")
        start += n
    check(start == count and files == {p.name for p in folder.iterdir()}, "Wrong total or orphaned asset")
    recent = json.loads((ROOT / "_fleet/data/recent_terms.json").read_text())
    check_examples(folder, index, recent["latest_across_suite"])
    return count, len(sources), len(projects), len(files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--compare-cache", action="store_true")
    parser.add_argument("--folder", type=Path, default=OUT)
    args = parser.parse_args()
    print("%d records, %d catalogues, %d profiles, %d files" % validate(args.folder, args.compare_cache))
