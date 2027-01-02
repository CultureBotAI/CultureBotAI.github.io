"""2027-01-02, X-Mech KGM map. Extract structured identifiers from pinned records into private JSONL."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import yaml

import aggregate_only
import roots
from map_inputs import PINS, CENSUS, records

CURIE = re.compile(r"[A-Za-z][A-Za-z0-9_./-]*:[^\s<>\[\]{}]+")
OBO = re.compile(r"https?://purl.obolibrary.org/obo/([A-Za-z]+)_(\d+)")


def terms(obj, path=""):
    if isinstance(obj, dict):
        for k, value in obj.items():
            yield from terms(value, path + "." + str(k) if path else str(k))
    elif isinstance(obj, list):
        for row in obj:
            yield from terms(row, path)
    elif isinstance(obj, str):
        key = obj.strip()
        if m := OBO.fullmatch(key):
            key = ":".join(m.groups())
        if len(key) <= 150 and CURIE.fullmatch(key) and "://" not in key:
            yield path, key


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def receipt(name, path):
    return dict(source=PINS[name], file=digest(path), reader=digest(Path(__file__)))


def verify_input(name, path):
    expected = json.loads(path.with_suffix(".receipt").read_text())
    if expected != receipt(name, path):
        raise ValueError(f"{name}: stale KG input, extract again")


def extract(name, directory):
    files = roots.record_paths(name)
    if roots.revision(name, files) != PINS[name]:
        raise ValueError(f"Unexpected {name} revision")
    keys = Counter()
    n = hidden = 0
    directory.mkdir(parents=True, exist_ok=True)
    result = directory / (name + ".jsonl")
    with result.with_suffix(".tmp").open("w") as f:
        for path, text in roots.record_documents(name, files):
            n += 1
            if aggregate_only.counts_only(name, text):
                hidden += 1
                continue
            key = records.record_identity(path, text, name)[0]
            if name == "TaxonMech":
                # The focal taxon alone is informative. Never backfill an absent species
                # from a widely shared parent, lineage ancestor or citation.
                if not re.fullmatch(r"NCBITaxon:[0-9]+", key):
                    raise ValueError("Unexpected TaxonMech identity")
                doc = {"identifier": key}
            elif text.lstrip().startswith("{"):
                doc = json.loads(text)
            else:
                doc = yaml.load(text, Loader=yaml.CSafeLoader)
            pairs = sorted(set(terms(doc)))
            keys.update({(p, v.partition(":")[0]) for p, v in pairs})
            print(json.dumps([key, pairs], separators=(",", ":")), file=f)
    roots.unchanged(name, PINS[name])
    if n != CENSUS[name]["files"]:
        raise ValueError(f"Expected {CENSUS[name]['files']} {name} records, found {n}")
    result.with_suffix(".tmp").replace(result)
    result.with_suffix(".receipt").write_text(json.dumps(receipt(name, result)))
    result.with_suffix(".paths").write_text(
        "".join(f"{p} {v} {n}\n" for (p, v), n in keys.most_common())
    )
    print(name, n, hidden, result.stat().st_size, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("names", choices=sorted(PINS), nargs="+")
    args = parser.parse_args()
    for member in args.names:
        extract(member, args.directory)
