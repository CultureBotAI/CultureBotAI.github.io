"""Build the X-Mech text map from pinned native records, December 30, 2026.

Run offline with MECHS_ROOT as for the census. Store transient texts and vectors
only under .temp. Do not publish the cache. map_assets.py publishes point metadata.
"""

import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import quote

import aggregate_only
import build_subsets as records
import roots
from participation import DATA, eligible

ROOT = DATA.parents[1]
CACHE = ROOT / ".temp/map-cache"
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REV = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
MODEL_DIR = (
    Path.home() / ".cache/huggingface/hub" / ("models--" + MODEL.replace("/", "--")) / "snapshots" / REV
)
WEIGHTS = "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"
MAX_TOKENS = 64
CENSUS = json.loads((DATA / "prefix_census.json").read_text())
PINS = CENSUS["_revisions"]
PROFILE = "projects"


def profiles():
    page = (ROOT / "mechs.md").read_text()
    rows = {}
    trees = {item["name"]: item for item in json.loads((ROOT / "_data/mech_trees.json").read_text())}
    for card in re.findall(r'<article class="mech-card[^"]*".*?</article>', page, re.S):
        name = re.search(r"<h3[^>]*>(\w+Mech)</h3>", card)[1]
        summary = re.search(r'<p class="tag">(.*?)</p>', card, re.S)[1]
        summary = html.unescape(re.sub(r"<span.*?</span>|<[^>]+>", "", summary)).strip()
        link = re.search(r'<a class="primary" href="([^"]+)"', card)[1]
        if link.startswith("/"):
            link = "https://culturebotai.github.io" + link
        if name in rows:
            raise ValueError("Duplicate profile")
        rows[name] = [name, summary, link, summary + " " + trees[name]["grouping"]]
    if set(rows) != set(eligible("map_profiles")):
        raise ValueError("Missing project profiles")
    return [rows[n] for n in sorted(rows)]


def context(text, name):
    """Read only the start of native top-level descriptive fields for encoding."""
    if name == "TaxonMech":
        lineage = re.findall(r"^  taxon_label: (.+)$", text, re.M)
        return " ".join(lineage[-3:])
    keys = ("definition", "description", "summary", "abstract", "function_description")
    if text.lstrip().startswith("{"):
        obj = json.loads(text)
        return next((obj[k] for k in keys if isinstance(obj.get(k), str)), "")
    match = re.search(
        r"^(?:definition|description|summary|abstract|function_description):[ \t]*(.*(?:\n[ \t]+[^\n]+)*)",
        text,
        re.M,
    )
    return match[1].strip(" \t\n>|+-'\"") if match else ""


def rows(name):
    if name == PROFILE:
        yield from profiles()
        return
    files = roots.record_paths(name)
    if roots.revision(name, files) != PINS[name]:
        raise ValueError(f"{name}: wrong source revision")
    count = omitted = 0
    for path, text in roots.record_documents(name, files):
        count += 1
        if aggregate_only.counts_only(name, text):
            omitted += 1
            continue
        identifier, label, _ = records.record_identity(path, text, name)
        slug = records.slug_for(name, path, identifier, label)
        if slug:
            link = records.MECHS[name]["base"] + slug
        else:
            rel = Path(path).relative_to(records.MECHS[name]["root"]).as_posix()
            link = f"https://github.com/CultureBotAI/{name}/blob/{PINS[name]}/{quote(rel)}"
        label = " ".join(label.split())
        if not label or not link or re.search(r"[\w.+-]+@[\w.-]+\.\w+", identifier + " " + label):
            raise ValueError(f"{name}: unsafe or empty label")
        aggregate_only.check_public_text(" ".join((identifier, label, link)))
        extra = " ".join(context(text, name).split())[:420]
        if not aggregate_only.public_text(extra):
            extra = ""
        yield [identifier, label, link, (label + ". " + extra) if extra else label]
    roots.unchanged(name, PINS[name])
    if count != CENSUS[name]["files"]:
        raise ValueError(f"{name}: input count mismatch")
    print(name, count, "source records,", omitted, "counts only", flush=True)


def encode_model(device):
    import torch
    from transformers import AutoModel, AutoTokenizer

    with (MODEL_DIR / "model.safetensors").open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != WEIGHTS:
            raise ValueError("Check local MiniLM snapshot")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, local_files_only=True, trust_remote_code=False)
    model = (
        AutoModel.from_pretrained(
            MODEL_DIR, local_files_only=True, trust_remote_code=False, use_safetensors=True
        )
        .to(device)
        .eval()
    )
    if device == "mps":
        model.half()

    @torch.inference_mode()
    def encode(texts):
        data = tokenizer(
            texts, padding=True, truncation=True, max_length=MAX_TOKENS, return_tensors="pt"
        ).to(device)
        hidden = model(**data).last_hidden_state.float()
        mask = data.attention_mask.unsqueeze(-1)
        vectors = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
        return torch.nn.functional.normalize(vectors).cpu().numpy()

    return encode


def extract(name):
    start = time.monotonic()
    path = CACHE / (name + ".jsonl")
    digest = hashlib.sha256()
    with path.with_suffix(".part").open("wb") as out:
        total = 0
        for row in rows(name):
            data = (json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
            out.write(data)
            digest.update(data)
            total += 1
    if not total:
        raise ValueError(name)
    path.with_suffix(".part").replace(path)
    meta = {"count": total, "source": PINS.get(name), "sha256": digest.hexdigest()}
    path.with_suffix(".meta").write_text(json.dumps(meta))
    print(name, total, "extracted", round(time.monotonic() - start, 1), "seconds", flush=True)


def embed(name, encode, device):
    import numpy as np

    start = time.monotonic()
    meta = metadata(name)
    result = np.empty((meta["count"], 384), dtype="float32")
    with (CACHE / (name + ".jsonl")).open() as stream:
        from itertools import islice

        for offset in range(0, len(result), 4096):
            chunk = [json.loads(line)[3] for line in islice(stream, 4096)]
            indices = sorted(range(len(chunk)), key=lambda i: len(chunk[i]))
            for j in range(0, len(indices), 128):
                idx = indices[j : j + 128]
                result[np.asarray(idx) + offset] = encode([chunk[i] for i in idx])
            if offset % 32768 == 0:
                print(
                    name,
                    offset + len(chunk),
                    "embedded",
                    round(time.monotonic() - start, 1),
                    "s",
                    flush=True,
                )
    if not np.allclose(np.linalg.norm(result, axis=1), 1, atol=1e-4):
        raise ValueError("Invalid text vectors")
    path = CACHE / (name + ".npy")
    np.save(path, result)
    meta.update(
        device=device, model=REV, tokens=MAX_TOKENS, vectors=hashlib.sha256(path.read_bytes()).hexdigest()
    )
    path.with_suffix(".embedded").write_text(json.dumps(meta))
    print(name, result.shape, "verified", round(time.monotonic() - start, 1), "s", flush=True)


def metadata(name):
    path = CACHE / (name + ".jsonl")
    meta = json.loads(path.with_suffix(".meta").read_text())
    with path.open("rb") as stream:
        if (
            meta["source"] != PINS.get(name)
            or meta["sha256"] != hashlib.file_digest(stream, "sha256").hexdigest()
        ):
            raise ValueError(f"{name}: stale map input")
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["plan", "extract", "embed"])
    names = [PROFILE] + sorted(roots.ORDER, key=lambda m: CENSUS[m]["files"])
    parser.add_argument("--only", choices=names)
    parser.add_argument("--skip", nargs="+", choices=names, default=[])
    parser.add_argument("--device", choices=["mps", "cpu"], default="mps")
    args = parser.parse_args()
    if set(PINS) != set(roots.ORDER) or set(PINS) != set(eligible("map_records")):
        parser.error("Mismatched census")
    CACHE.mkdir(exist_ok=True, parents=True)
    if args.stage == "extract":
        records.prepare(PINS)
    if args.stage == "embed":
        os.environ["HF_HUB_OFFLINE"] = "1"
        encode = encode_model(args.device)
    for name in [args.only] if args.only else names:
        if name in args.skip:
            continue
        if args.stage == "plan":
            print(name, len(profiles()) if name == PROFILE else CENSUS[name]["files"])
        elif args.stage == "extract":
            extract(name)
        else:
            embed(name, encode, args.device)
