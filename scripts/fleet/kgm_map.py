"""2027-01-02 KGM map. Private matches and checked reference -> public point and label shards."""

import argparse
import gzip
import json
from pathlib import Path
from urllib.parse import quote

import aggregate_only
from check_text_map import checked_bytes, UNSAFE
from kgm_coverage import EDGE, FIELDS, MAPPINGS, EDGE_FILE, EDGE_SHA, qualifies, verified_report
from kgm_reference import DIM, SOURCE, MODEL, RELEASE, load_vectors
from map_assets import OUT, ROOT, SHARD, SEED, encoded, project_landmarks, quantize, write_asset
from map_inputs import PINS, CENSUS, records, roots
from participation import eligible, registry_state

LIMIT = 512
DEST = ROOT / "assets/kgm-map"


def labels(name, descriptor):
    if descriptor["source"] != PINS[name]:
        raise ValueError("Label revision mismatch")
    for item in descriptor["shards"]:
        for row in json.loads(gzip.decompress(checked_bytes(OUT, item))):
            key, title = row[:2]
            base = descriptor["base"]
            yield [key, title, base + quote(key, safe="") if base else row[2]]


def selected(directory, name):
    with (directory / "matched" / (name + ".jsonl")).open() as stream:
        for line in stream:
            yield json.loads(line)


def rows(directory, name, index):
    if name == EDGE:
        for _, key, kind, hits, detail in selected(directory, name):
            if key != detail[0]:
                raise ValueError("Edge ID mismatch")
            yield [*detail, kind, hits]
        return
    matches = selected(directory, name)
    match = next(matches, None)
    for i, label in enumerate(labels(name, index["sources"][name])):
        if match is not None and match[0] == i:
            if match[1] != label[0]:
                raise ValueError(f"{name} label order changed at {i}")
            yield [*label, match[2], match[3]]
            match = next(matches, None)
    if match is not None:
        raise ValueError("Stale lookup")


def matrix(groups, vectors):
    import numpy as np

    result = np.empty((len(groups), DIM), dtype="f")
    for i, group in enumerate(groups):
        result[i] = (
            vectors[group[0]] if len(group) == 1 else np.mean([vectors[k] for k in group], axis=0)
        )
    norm = np.linalg.norm(result, axis=1, keepdims=True)
    if not np.isfinite(norm).all() or not (norm > 0).all():
        raise ValueError("Invalid record vector")
    return result / norm


def positions(directory, names):
    if not any(name != EDGE for name in names):
        raise ValueError("No catalogue qualifies for the map. At least 20% of records must match.")

    import faiss
    import numpy as np

    rng = np.random.default_rng(SEED)
    groups = {}
    refs = {}
    wanted = set()
    for name in names:
        unique = {}
        for _, _, _, hits, _ in selected(directory, name):
            key = tuple(hits)
            unique[key] = groups.setdefault(key, len(groups))
            wanted.update(hits)
        if name != EDGE:
            pool = list(unique)
            for i in rng.choice(len(pool), min(len(pool), LIMIT), replace=False):
                refs[pool[i]] = unique[pool[i]]
    print("Reading", len(wanted), "unique nodes for", len(groups), "sets", flush=True)
    vectors = load_vectors(directory / "kg", wanted)
    anchors = matrix(refs, vectors)
    print("Fitting", len(refs), "reference points", flush=True)
    xy = project_landmarks(anchors)
    neighbors = faiss.IndexFlatIP(DIM)
    neighbors.add(anchors)
    coords = np.empty((len(groups), 2), dtype="f")
    inputs = list(groups)
    for start in range(0, len(groups), 4096):
        batch = matrix(inputs[start : start + 4096], vectors)
        scores, ids = neighbors.search(batch, 8)
        if (ids < 0).any():
            raise ValueError("Too few distinct landmarks")
        weights = np.exp(32 * (scores - scores[:, :1]))
        weights /= weights.sum(1, keepdims=True)
        coords[start : start + len(batch)] = (xy[ids] * weights[:, :, None]).sum(1)
    coords[list(refs.values())] = xy
    return groups, quantize(coords), len(refs)


def publish(directory, folder, names, coverage, locations, labels_index):
    import numpy as np

    groups, coords, n_refs = locations
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise ValueError("Stage into a new directory")
    chunks = []
    sources = {}
    for name in names:
        start = len(chunks)
        parts = []
        batch = []

        def flush():
            blob = gzip.compress(encoded(batch), compresslevel=6, mtime=0)
            parts.append(write_asset(folder, f"{name}-{len(parts)}", blob))
            batch.clear()

        for row in rows(directory, name, labels_index):
            value = " ".join(row[:3] + row[4])
            aggregate_only.check_public_text(value)
            if UNSAFE.search(value):
                raise ValueError(f"Unsafe value in {name}")
            chunks.append(groups[tuple(row[4])])
            batch.append(row)
            if len(batch) == SHARD:
                flush()
        if batch:
            flush()
        count = len(chunks) - start
        if count != coverage[name]["matched"] or not qualifies(count, coverage[name]["total"]):
            raise ValueError(f"{name} coverage mismatch")
        sources[name] = dict(start=start, count=count, base="", shards=parts)
        print(name, count, "published", flush=True)
    spec = dict(
        version=1,
        asOf=CENSUS["_as_of"],
        encoder=MODEL,
        revision=RELEASE,
        weights=SOURCE,
        dimensions=DIM,
        seed=SEED,
        limit=LIMIT,
        landmarks=n_refs,
        chunk=SHARD,
        count=len(chunks),
        positions=write_asset(folder, "positions", coords[np.array(chunks)].tobytes()),
        sources=sources,
        coverage=coverage,
        minimumPercent=20,
        edgeSample=EDGE_FILE,
        edgeDigest=EDGE_SHA,
        fields=FIELDS,
        mappings=MAPPINGS,
    )
    (folder / "index.json").write_bytes(encoded(spec) + b"\n")


def build(directory, out, pilot=None):
    aggregate_only.prepare(
        roots.mech_root("TraitMech"), roots.record_documents("TraitMech"), records.record_identity
    )
    labels_index = json.loads((OUT / "index.json").read_text())
    scope = [pilot] if pilot else [*eligible("map_records"), EDGE]
    if not pilot and set(scope) != set(FIELDS):
        raise ValueError("Every catalogue requires explicit field decisions")
    coverage = {}
    for name in scope:
        row = verified_report(directory, name)
        if name != EDGE and (row["source"] != PINS[name] or row["total"] != CENSUS[name]["files"]):
            raise ValueError("Source revision mismatch")
        coverage[name] = row
    for name, state in registry_state().items():
        if state["records"] == 0:
            coverage[name] = dict(total=0, source=state["source_revision"], matched=0, included=False)
    names = [k for k in scope if coverage[k]["included"] and k != EDGE]
    include_edges = not pilot and coverage[EDGE]["included"]
    locations = positions(directory, names + ([EDGE] if include_edges else []))
    publish(directory, out, names, coverage, locations, labels_index)
    if include_edges:
        publish(directory, out / "edges", [EDGE], coverage, locations, labels_index)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--pilot", choices=sorted(PINS))
    args = parser.parse_args()
    build(args.directory, args.out, args.pilot)
