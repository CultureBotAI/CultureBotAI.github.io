"""Project offline MiniLM vectors and package the X-Mech map, 2026-12-30.

Input is map_inputs.py's private cache. Only point positions, public identities,
destinations, neighbours and provenance leave the cache. No model runs on Pages.
"""

import argparse
import gzip
import hashlib
from itertools import islice
import json
import re
import time
from urllib.parse import quote

import aggregate_only

from map_inputs import (
    CACHE,
    CENSUS,
    MAX_TOKENS,
    MODEL,
    PINS,
    PROFILE,
    REV,
    ROOT,
    WEIGHTS,
    metadata,
    profiles,
    records,
)
from participation import eligible

OUT = ROOT / "assets/mech-map"
LIMIT = 1536
SEED = 20261230
SHARD = 8192
COMPACT = {"TaxonMech", "ProteinTraitsMech"}


def public_label(name, label):
    # HAMAP templates sometimes repeat the bracketed symbol inside a macro.
    # Keep the symbol once in the display name. The model sees the native text.
    if name == "ProteinTraitsMech":
        label = re.sub(r"\s+\x40gn\(([\w.-]+)\)(?= \[\1\])", "", label)
    return label


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def vectors(name):
    import numpy as np

    source = CACHE / (name + ".npy")
    meta = metadata(name)
    audit = json.loads(source.with_suffix(".embedded").read_text())
    with source.open("rb") as f:
        if (
            any(audit[key] != meta[key] for key in meta)
            or audit["model"] != REV
            or audit["tokens"] != MAX_TOKENS
            or hashlib.file_digest(f, "sha256").hexdigest() != audit["vectors"]
        ):
            raise ValueError(f"{name}: invalid vectors")
    matrix = np.load(source, mmap_mode="r")
    if matrix.shape != (audit["count"], 384) or matrix.dtype != np.dtype("float32"):
        raise ValueError(f"{name}: stale vector count or model")
    return matrix, audit


def quantize(xy):
    import numpy as np

    span = np.ptp(xy, axis=0).max()
    if not np.isfinite(xy).all() or not span > 0:
        raise ValueError("Degenerate map")
    center = (xy.max(0) + xy.min(0)) / 2
    return np.round((xy - center) / span * 64000 + 32768).astype("<u2")


def schema_notes():
    """Use the graph's reviewed schema evidence. Similarity cannot infer a link."""
    fragment = (ROOT / "_fleet/fleet_fragment.html").read_text()
    body = fragment.split("var XREFS = [", 1)[1].split("\n  ];", 1)[0]
    notes = []
    for line in body.splitlines():
        if not re.search(r'\brelationship:\s*"schema"', line):
            continue
        fields = {
            k: json.loads(v) for k, v in re.findall(r'\b(from|to|summary|url):\s*("(?:[^"\\]|\\.)*")', line)
        }
        if (
            not {fields["from"], fields["to"]} <= set(PINS)
            or not fields["url"].startswith("https://github.com/CultureBotAI/")
            or not fields["summary"].strip()
        ):
            raise ValueError("Incomplete schema link")
        notes.append(fields)
    if not notes or len(notes) != len(re.findall(r'\brelationship:\s*"schema"', body)):
        raise ValueError("Check the schema comparison format")
    return notes


def project_profiles():
    import numpy as np

    data, audit = vectors(PROFILE)
    rows = profiles()
    if rows != [json.loads(line) for line in (CACHE / "projects.jsonl").read_text().splitlines()]:
        raise ValueError("Rebuild project vectors from current cards")
    u, s, _ = np.linalg.svd(data - data.mean(axis=0), full_matrices=False)
    xy = quantize(u[:, :2] * s[:2]).tolist()
    return [
        {"name": row[0], "summary": row[1], "url": row[2], "point": point}
        for row, point in zip(rows, xy, strict=True)
    ], audit


def project_landmarks(matrix):
    import pacmap
    import numpy as np

    # Euclidean distances between unit vectors have the same ordering as cosine.
    fit = pacmap.PaCMAP(
        n_neighbors=10, distance="euclidean", apply_pca=False, random_state=SEED, knn_backend="faiss"
    )
    result = fit.fit_transform(np.array(matrix, copy=True), init="pca")
    if result.shape != (len(matrix), 2) or not np.isfinite(result).all():
        raise ValueError("Projection failed")
    return result


def place(matrix, source, indices, xy, anchors, ids):
    """Interpolate with eight neighbours. Retain two different outside sources."""
    import numpy as np

    points = np.empty((len(matrix), 2), dtype=np.float32)
    links = np.empty((len(matrix), min(2, len(indices) - 1), 2), dtype=np.int32)
    for start in range(0, len(matrix), 4096):
        batch = matrix[start : start + 4096]
        scores, neighbors, other_scores, others = [], [], [], []
        for name, (index, offset) in indices.items():
            d, i = index.search(batch, min(8, index.ntotal))
            scores.append(d)
            neighbors.append(i + offset)
            if source != name:
                other_scores.append(d[:, 0])
                others.append(i[:, 0] + offset)
        s = np.hstack(scores)
        j = np.argsort(-s, axis=1, kind="stable")[:, :8]
        best = np.take_along_axis(s, j, axis=1)
        nearest = np.take_along_axis(np.hstack(neighbors), j, axis=1)
        weights = np.exp(32 * (best - best[:, :1]))
        weights /= weights.sum(1, keepdims=True)
        points[start : start + len(batch)] = (xy[nearest] * weights[:, :, None]).sum(axis=1)
        if others:
            quality = np.column_stack(other_scores)
            chosen = np.argsort(-quality, axis=1, kind="stable")[:, :2]
            take = np.take_along_axis(np.column_stack(others), chosen, axis=1)
            scores = np.take_along_axis(quality, chosen, axis=1)
            links[start : start + len(batch), :, 0] = ids[take]
            links[start : start + len(batch), :, 1] = np.rint(scores * 1000)
    points[anchors] = xy[indices[source][1] : indices[source][1] + len(anchors)]
    return points, links


def write_asset(folder, stem, data):
    sha = digest(data)
    name = f"{stem}.{sha[:16]}.bin"
    path = folder / name
    path.write_bytes(data)
    if not data or digest(path.read_bytes()) != sha:
        raise ValueError("Asset did not persist")
    return {"path": name, "sha256": sha, "bytes": len(data)}


def write_shards(folder, name, links, examples):
    base = records.record_base(name, PINS[name])
    chunks = []
    with (CACHE / (name + ".jsonl")).open() as stream:
        for start in range(0, len(links), SHARD):
            items = []
            for offset, line in enumerate(islice(stream, SHARD)):
                key, label, url, _ = json.loads(line)
                label = public_label(name, label)
                if url in examples and examples[url]["mech"] == name:
                    examples[url].update(local=start + offset, label=label)
                if name in COMPACT:
                    if not key or url != base + quote(key, safe=""):
                        raise ValueError(f"{name}: cannot reconstruct native route")
                    row = [key, label]
                else:
                    row = [key, label, url]
                row.extend(links[start + offset].flatten().tolist())
                items.append(row)
            if len(items) != min(SHARD, len(links) - start):
                raise ValueError("Unexpected shard length")
            blob = gzip.compress(encoded(items), compresslevel=6, mtime=0)
            chunks.append(write_asset(folder, f"{name}-{len(chunks)}", blob))
        if stream.readline():
            raise ValueError("Unexpected trailing records")
    return {"base": base if name in COMPACT else "", "shards": chunks}


def build(names, folder):
    import numpy as np
    import faiss

    faiss.omp_set_num_threads(4)
    start = time.monotonic()
    folder.mkdir(exist_ok=True, parents=True)
    project_rows, project_audit = project_profiles()
    sources, samples, matrices, indices = {}, {}, {}, {}
    reference_ids, samples_x = [], []
    count = 0
    rng = np.random.default_rng(SEED)
    for name in names:
        matrix, audit = vectors(name)
        n = len(matrix)
        omitted = CENSUS[name]["files"] - n
        if omitted != (aggregate_only.WIDTH if name == "TraitMech" else 0):
            raise ValueError(f"{name}: unexpected coverage change")
        matrices[name] = matrix
        picked = np.sort(rng.choice(n, min(n, LIMIT), replace=False))
        samples[name] = picked
        anchors = matrix[picked]
        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(anchors)
        indices[name] = (index, len(reference_ids))
        reference_ids.extend((count + picked).tolist())
        samples_x.append(anchors)
        sources[name] = {"start": count, "landmarks": len(picked), "excluded": omitted, **audit}
        count += n
    print("Projecting", len(reference_ids), "landmarks for", count, "records", flush=True)
    coords = project_landmarks(np.vstack(samples_x))
    latest = json.loads((ROOT / "_fleet/data/recent_terms.json").read_text())["latest_across_suite"]
    examples = {row["url"]: {"mech": row["mech"]} for row in latest if row["mech"] in names}
    all_xy = []
    for name in names:
        xy, links = place(matrices[name], name, indices, coords, samples[name], np.asarray(reference_ids))
        all_xy.append(xy)
        sources[name].update(write_shards(folder, name, links, examples))
        print(
            name,
            len(xy),
            "points,",
            len(links) * links.shape[1],
            "matches,",
            round(time.monotonic() - start, 1),
            "s",
            flush=True,
        )
    positions = write_asset(folder, "positions", quantize(np.vstack(all_xy)).tobytes())
    result = {
        "version": 1,
        "asOf": CENSUS["_as_of"],
        "infrastructure": eligible("infrastructure"),
        "encoder": MODEL,
        "revision": REV,
        "weights": WEIGHTS,
        "limit": LIMIT,
        "seed": SEED,
        "landmarks": len(reference_ids),
        "chunk": SHARD,
        "count": count,
        "positions": positions,
        "sources": sources,
        "projects": project_rows,
        "profiles": project_audit,
        "schemas": schema_notes(),
        "examples": [row for row in examples.values() if "local" in row],
    }
    (folder / "index.json").write_bytes(encoded(result) + b"\n")
    print(folder.name, count, "records,", len(project_rows), "project profiles", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--pilot", nargs="+", choices=sorted(PINS))
    args = parser.parse_args()
    if set(eligible("map_records")) != set(PINS):
        parser.error("Census mismatch")
    if args.plan:
        for name in sorted(PINS):
            print(
                name,
                CENSUS[name]["files"],
                "ready" if (CACHE / (name + ".embedded")).exists() else "pending",
            )
    else:
        if OUT.exists() and any(OUT.iterdir()):
            parser.error("Move the previous map directory to .temp before building a new one")
        if args.pilot and sum(CENSUS[name]["files"] for name in set(args.pilot)) < 100:
            parser.error("Choose a larger pilot for PaCMAP")
        build(sorted(set(args.pilot or PINS)), OUT)
