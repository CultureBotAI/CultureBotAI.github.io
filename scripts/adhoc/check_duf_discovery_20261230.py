"""Verify the DUFMech #508 rebuild for #509 and hub #852 (2026-12-30).
Read a fully rendered DUFMech worktree and its base revision. Check every
artifact hash against the prior manifest after accounting for the landing
metadata and changed renderer fingerprint. Print counts. No edits or uploads.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess


def audit(wt, base):
    def prior(path):
        return subprocess.check_output(["git", "show", f"{base}:pages/{path}"], cwd=wt)

    site = wt / "pages"
    old = json.loads(prior("site-files.json"))
    fresh = json.loads((site / "site-files.json").read_bytes())
    if old.keys() != fresh.keys():
        raise ValueError("Published paths changed")
    before = json.loads(prior("index.json"))["provenance"]
    after = json.loads((site / "index.json").read_bytes())["provenance"]
    if (
        after["renderer_sha256"]
        != sha256((wt / "src/dufmech/site.py").read_bytes()).hexdigest()
    ):
        raise ValueError("Incorrect renderer fingerprint")
    if before["build_id"] == after["build_id"]:
        raise ValueError("Missing build ID change")
    count = 0
    for path, digest in fresh.items():
        if (site / path).is_symlink() or not (site / path).resolve().is_relative_to(
            site.resolve()
        ):
            raise ValueError("Nonlocal artifact")
        data = (site / path).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError("Stale artifact hash for " + path)
        if old[path] == digest:
            continue
        count += 1
        data = data.replace(after["build_id"].encode(), before["build_id"].encode())
        if path == "index.json":
            data = data.replace(
                after["renderer_sha256"].encode(), before["renderer_sha256"].encode()
            )
        if path == "index.html":
            data, n = re.subn(
                rb'<link rel="canonical" href="https://culturebotai\.github\.io/DUFMech/">.*?</script>',
                b"",
                data,
                flags=re.S,
            )
            if n != 1:
                raise ValueError("Expected exactly one landing metadata block")
        if sha256(data).hexdigest() != old[path]:
            raise ValueError("Unrelated change in " + path)
    print(
        f"Verified {len(fresh)} artifacts, including {count} changed hashes and one separate manifest"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("worktree", type=Path)
    p.add_argument("base")
    args = p.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.base):
        p.error("Use a full commit ID")
    audit(args.worktree.resolve(), args.base)
