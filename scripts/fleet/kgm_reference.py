"""2027-01-02, X-Mech KGM map. Index the private CommunityMech release in a private build directory."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

# CommunityMech #3037, conf/embedding_references.json, public release d3050469
SOURCE = "b178b977ccfe00192e7a18fc1708dae19fbbd62e4efecb3539570c6f7a553457"
SIZE = 5849378172
DIM = 512
MODEL = "KG-Microbe DeepWalk SkipGram Ensmallen degree-normalized v3"
RELEASE = "d30504698ae9665889461d0af4299b878c230fb9"


class Reader:
    def __init__(self, f):
        self.f = f
        self.sha = hashlib.sha256()

    def read(self, size=-1):
        chunk = self.f.read(size)
        self.sha.update(chunk)
        return chunk


def index(path, cache):
    """Decompress once. Retain offsets for random reads of only the required IDs."""
    if path.stat().st_size != SIZE:
        raise ValueError("Unexpected reference size")
    cache.mkdir(parents=True, exist_ok=False)
    groups = Counter()
    checksum = hashlib.sha256()
    with (
        path.open("rb") as raw,
        gzip.GzipFile(fileobj=(reader := Reader(raw))) as stream,
        (cache / "rows.tsv").open("xb") as out,
        (cache / "keys.tsv").open("xb") as keys,
    ):
        if stream.readline().rstrip().split(b"\t") != [b""] + [str(i).encode() for i in range(DIM)]:
            raise ValueError("Unexpected columns")
        for line in stream:
            key, sep, values = line.partition(b"\t")
            if not key or not sep:
                raise ValueError("Bad node identifier")
            groups[key.partition(b":")[0]] += 1
            entry = key + b"\t%d\t%d\n" % (out.tell(), len(line))
            keys.write(entry)
            checksum.update(entry)
            out.write(line)
    if reader.sha.hexdigest() != SOURCE:
        raise ValueError("Unrecognized KG-Microbe source")
    receipt = dict(source=SOURCE, keys=checksum.hexdigest(), count=groups.total())
    (cache / "verified.json").write_text(json.dumps(receipt))
    print(receipt, groups.most_common(55))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    index(args.reference, args.cache)

# Independent byte checks for the decompressed cache. Never trust a receipt alone.
KEY_SHA = "dece27d3390e9a1dd8b5fd1b352633fd678444584fd986cb2299b067e0404068"
ROWS_SHA = "784cc5bf8f3dfc605d3b0ff8d015b68a00649ef0ab1fb68d30e5463f0a8b543d"


def verified_keys(cache):
    path = cache / "keys.tsv"
    info = json.loads((cache / "verified.json").read_text())
    with path.open("rb") as f:
        if info["source"] != SOURCE or hashlib.file_digest(f, "sha256").hexdigest() != KEY_SHA:
            raise ValueError("Unverified KG-Microbe index")
    with path.open(encoding="utf-8", newline="\n") as f:
        for line in f:
            yield line.split("\t")


def load_vectors(cache, wanted):
    import numpy as np

    wanted = set(wanted)
    result = {}
    with (cache / "rows.tsv").open("rb") as raw:
        if hashlib.file_digest(raw, "sha256").hexdigest() != ROWS_SHA:
            raise ValueError("Unverified KG-Microbe rows")
        for key, start, length in verified_keys(cache):
            if key not in wanted:
                continue
            raw.seek(int(start))
            row, values = raw.read(int(length)).split(b"\t", 1)
            vector = np.fromstring(values, sep="\t", dtype=np.float32)
            if (
                key in result
                or row.decode() != key
                or vector.shape != (DIM,)
                or not np.isfinite(vector).all()
                or not np.any(vector)
            ):
                raise ValueError(f"Invalid source vector {key}")
            result[key] = vector
    if result.keys() != wanted:
        raise ValueError("Missing KG-Microbe IDs")
    return result
