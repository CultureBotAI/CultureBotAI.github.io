"""Where the Mech checkouts are, and which files in each one are its records.

One directory holds every Mech as a direct child, so a single `MECHS_ROOT`
locates all of them:

    MECHS_ROOT=/path/to/Mechs python3 scripts/fleet/prefix_census.py

The scripts used to carry two roots and a per-Mech path each, which encoded the
layout the checkouts happened to have; when they moved, every script needed
editing (CultureBotAI.github.io#40). A missing root or a glob that matches
nothing raises here rather than producing an empty census, because both scripts
write numbers the page then states as fact, and zero records is indistinguishable
from a corpus that shrank unless somebody is told.
"""

from __future__ import annotations

import glob
import json
from pathlib import Path
import os
import re
import subprocess
import unicodedata

MECHS_ROOT = os.environ.get(
    "MECHS_ROOT", "/Users/marcin/Documents/VIMSS/ontology/Mechs"
)

# Record globs are relative to each Mech's checkout: the canonical corpus the
# page counts, not everything the repository stores.
RECORD_GLOBS: dict[str, list[str]] = {
    "HabitatMech": ["data/habitats/**/*.yaml"],
    "CommunityMech": ["kb/communities/*.yaml", "data/isolates/*.yaml"],
    "TraitMech": ["data/traits/**/*.yaml"],
    "PathwayMech": ["data/pathways/**/*.yaml"],
    "CellStructureMech": ["data/structures/**/*.yaml"],
    "ProteinTraitsMech": ["data/traits/**/*.yaml"],
    # Keep all physical snapshots in revision checks; the logical-record
    # adapter selects only the newest manifest and its verified JSON payload.
    "DUFMech": ["data/worklists/interpro-pfam-duf-*.json"],
    "NaturalProductMech": ["data/natural_products/**/*.yaml"],
    "AntibioticMech": ["data/antibiotics/**/*.yaml"],
    "CMMMech": ["data/records/**/*.yaml", "data/records/**/*.yml"],
    "MediaIngredientMech": ["data/ingredients/**/*.yaml"],
    "CultureMech": ["data/merge_yaml/merged/*.yaml"],
    # Species-level and infraspecific taxon records, keyed by NCBI Taxonomy id;
    # each carries its lineage, so higher taxa are counted once per record under
    # them. Measured since #87; before that only mech_stats.py read it.
    "TaxonMech": ["data/taxa/**/*.yaml"],
    # Imported AIO classes and separately maintained AIMech-native concepts.
    # Source ontology exports, review/history sidecars and reference downloads
    # are not additional concept records.
    "AIMech": ["data/aio/*.yaml", "data/curated/*.yaml"],
    "CofactorMech": ["data/cofactors/*.yaml"],
    "AssayMech": ["data/assays/*.yaml"],
}

# Paths a record glob sweeps up that are not records. A `**` glob cannot say
# "but not this subtree", and MediaIngredientMech keeps timestamped copies of
# edited records under data/ingredients/mapped/backups/. Counting those six made
# the census report 2,957 ingredient records where the Mech's own site, its
# published data/ingredients.json and its tracked tree all say 2,951
# (CultureBotAI.github.io#88). Matched against the path relative to the checkout.
EXCLUDE_DIRS: dict[str, list[str]] = {
    "MediaIngredientMech": ["data/ingredients/mapped/backups/"],
}

# The canonical public snapshot is an allowlist, never a private-name denylist.
# It contains no excluded identities. Refuse stale/unlisted Mech inputs at every
# consumer boundary; refreshing it requires CLAW's shared public projection.
PUBLIC_SNAPSHOT = Path(__file__).resolve().parents[2] / "_fleet/data/manifest.json"


def public_members():
    return json.loads(PUBLIC_SNAPSHOT.read_text())["mechs"]


def public_names():
    return frozenset(
        token.lower() for name, mech in public_members().items()
        for token in (name, mech["key"], mech["github"], mech["github"].rsplit("/", 1)[-1])
    )


def contains_unlisted_mech(value: str) -> bool:
    """Additional prose check; structured identities use the exact guard below."""
    candidates = re.findall(r"(?<![a-z0-9])[a-z][a-z0-9]*mech(?![a-z0-9])", value.lower())
    return bool(set(candidates) - public_names())


def is_withheld(value: str | None) -> bool:
    """Refuse any identity or repository locator outside public membership.

    Arbitrary keys and display names are supported; a Mech suffix is not the
    authority. The two support repositories do not contribute scientific data.
    """
    if value is None or value == "":
        return False
    if not isinstance(value, str):
        return True
    allowed = public_names() | {"culturebotai-claw", "culturebotai.github.io"}
    lowered = value.strip().lower()
    if lowered in allowed:
        return False
    from urllib.parse import urlsplit
    if "://" in lowered:
        url = urlsplit(lowered)
        parts = url.path.strip("/").split("/")
        if url.hostname in {"github.com", "raw.githubusercontent.com"}:
            return "/".join(parts[:2]) not in allowed
        if url.hostname == "api.github.com" and parts[:1] == ["repos"]:
            return "/".join(parts[1:3]) not in allowed
        if url.hostname == "culturebotai.github.io":
            return parts[0] not in allowed
        return True
    parts = lowered.split("/")
    if len(parts) > 1:
        return "/".join(parts[:2]) not in allowed
    return True


def is_withheld_source_path(value: str) -> bool:
    """Check a Pages-relative source path separately from repository identity."""
    if not isinstance(value, str) or not value:
        return True
    if "://" in value:
        return is_withheld(value)
    parts = value.strip().lower().split("/")
    return parts[0] not in public_names() or any(part in {".", ".."} for part in parts)


def validate_public_sources(sources):
    """Bind each scientific source name to its exact canonical public repository.

    Retained configuration and snapshot digests prove consistency, not public
    membership. Apply this before acquisition and again at offline publication.
    """
    members = public_members()
    for source in sources:
        name, repository = source.get("name"), source.get("repository")
        member = members.get(name) if isinstance(name, str) else None
        if (member is None or not isinstance(repository, str)
                or repository.lower() != member["github"].lower()):
            raise ValueError("Non-public source must match its canonical public repository")


def validate_infrastructure_site(repository, site):
    """Allow a reviewed project Pages root or browser path for a validated repository."""
    if site is None:
        return
    owner, project = repository.rstrip("/").split("/")
    pages_root = f"https://{owner.lower()}.github.io/{project}"
    path = r"(?:/(?!\.{1,2}(?:/|$))[\w.~-]+)*/?"
    if not isinstance(site, str) or not re.fullmatch(re.escape(pages_root) + path, site, re.ASCII):
        raise ValueError("Infrastructure site must be a GitHub Pages URL for its repository")


if any(is_withheld(name) for name in RECORD_GLOBS):
    raise RuntimeError("RECORD_GLOBS includes a Mech absent from public membership; refresh the census scope")

ORDER = list(RECORD_GLOBS)

# What the vocabulary census counts (#84, decided 2026-09-28): every external
# identifier namespace a record cites -- ontologies, databases and registries --
# folded to one name per registry, with every culture collection counted as one
# entry. A Mech's own ids, other Mechs' ids, kg-microbe's ids, metamodel
# prefixes, curator attribution and provenance are never counted.
# prefix_census.ADDED lists the namespaces this rule brought in.
#
# Prefixes that identify a piece of literature or another citable work rather
# than a concept. The census counts them, but every Mech cites papers, so
# treating them as shared vocabulary would say only that, which is why
# build_subsets.py writes no overlaps for them. The heatmap still counts their
# occurrences, with DOI and PMID shown first, and build_cells.py includes their
# record lists using the census's exact prefix pattern and normalization.
CITATION = ["PMID", "DOI", "PMCID", "ISBN", "ISSN", "JSTOR", "OSTI", "patent",
            "GO_REF", "PO_REF", "WB_REF", "FB", "USGS", "Wikipedia", "Zenodo", "GitHub",
            "PNNLDH", "CELEX", "arXiv"]

# A website feature table site: https, then printable ASCII with no spaces, so
# that http.client can encode its request line (#439, #456). It does not prove
# the URL well formed; the update check reports one urllib cannot request as not
# answering (#483). The validator and the check share it, so they cannot drift
# (#459).
SITE_URL = re.compile(r"https://[!-~]+")


def mech_root(name: str) -> str:
    """The checkout for one Mech, verified to exist."""
    if is_withheld(name):
        raise SystemExit(f"{name}: withheld from public view and statistics.")
    root = os.path.join(MECHS_ROOT, name)
    if not os.path.isdir(root):
        raise SystemExit(
            f"{name}: no checkout at {root}. Set MECHS_ROOT to the directory "
            f"holding the Mech checkouts (currently {MECHS_ROOT})."
        )
    return root


def record_paths(name: str) -> list[str]:
    """Every record file for one Mech. Empty is an error, not a result."""
    root = mech_root(name)
    paths: list[str] = []
    for pattern in RECORD_GLOBS[name]:
        paths.extend(glob.glob(os.path.join(root, pattern), recursive=True))
    for prefix in EXCLUDE_DIRS.get(name, []):
        excluded = os.path.join(root, prefix)
        paths = [p for p in paths if not p.startswith(excluded)]
    if not paths:
        raise SystemExit(
            f"{name}: {', '.join(RECORD_GLOBS[name])} matched no files under {root}. "
            "Either the checkout is empty or the corpus moved; both need a look "
            "before the page states a number derived from it."
        )
    return sorted(paths)


def _git(root: str, *args: str) -> str:
    # --no-optional-locks: plain `git status` takes index.lock and may rewrite
    # the index, and the default checkouts are shared with other work (#123).
    return subprocess.run(["git", "--no-optional-locks", "-C", root, *args],
                          capture_output=True, text=True, check=True).stdout


def _record_dirs(name: str) -> list[str]:
    """The fixed directory prefix of each record glob, e.g. data/traits."""
    dirs = []
    for pattern in RECORD_GLOBS[name]:
        parts = []
        for part in pattern.split("/"):
            if any(ch in part for ch in "*?["):
                break
            parts.append(part)
        dirs.append("/".join(parts))
    return dirs


def head(name: str) -> str | None:
    """The checkout's HEAD commit, or None if the directory is not a repository.

    A directory that is not itself a repository's top level returns None rather
    than the HEAD of whatever repository encloses it (#124).
    """
    root = mech_root(name)
    try:
        top = _git(root, "rev-parse", "--show-toplevel").strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    if os.path.realpath(top) != os.path.realpath(root):
        return None
    return _git(root, "rev-parse", "HEAD").strip()


def revision(name: str, paths: list[str] | None = None) -> str | None:
    """The commit a checkout's records are, or None outside git.

    Recorded by prefix_census.py, build_subsets.py and mech_stats.py so the
    committed outputs say which revision each number came from, and a test can
    check they were taken from the same one. The census and the stats had
    drifted to different checkouts before anything recorded that: 364
    CommunityMech records in one and 396 in the other (#85).

    "+dirty" is appended unless the records counted are exactly that commit's.
    `git status` alone cannot say so: it never lists ignored files, hides
    untracked ones under status.showUntrackedFiles=no, and says nothing about
    paths a sparse checkout leaves out, while record_paths() globs the disk. So
    the counted paths are compared with the files git tracks under the same
    globs, and status is consulted only for modified tracked files, scoped to
    the record directories and src/ (the schemas mech_stats.py reads), so an
    unrelated scratch file does not mark a checkout dirty (#121).

    Pass `paths` when record_paths(name) is already in hand.
    """
    sha = head(name)
    if sha is None:
        return None
    root = mech_root(name)
    if paths is None:
        paths = record_paths(name)
    counted = {unicodedata.normalize("NFC", os.path.relpath(p, root)) for p in paths}
    specs = [f":(glob){pattern}" for pattern in RECORD_GLOBS[name]]
    tracked = {unicodedata.normalize("NFC", p)
               for p in _git(root, "ls-files", "-z", "--", *specs).split("\0") if p}
    # Match glob.glob's semantics, which skip hidden files and directories.
    tracked = {p for p in tracked if not any(part.startswith(".") for part in p.split("/"))}
    for prefix in EXCLUDE_DIRS.get(name, []):
        tracked = {p for p in tracked if not p.startswith(prefix)}
    scope = [d for d in _record_dirs(name) + ["src"] if os.path.exists(os.path.join(root, d))]
    modified = _git(root, "status", "--porcelain", "--untracked-files=all", "--", *scope).strip()
    return sha + ("+dirty" if counted != tracked or modified else "")


def read_record(path: str, errors: str = "ignore") -> str:
    """One record's text. An unreadable record stops the run.

    The scans used to skip a file they could not open and still report the full
    glob count, so a partial read looked like a complete one (#127). The handle
    is closed, too: a bare open().read() per record left ~450,000 handles to the
    garbage collector, and each one warns under -W error::ResourceWarning (#135).
    """
    try:
        with open(path, encoding="utf-8", errors=errors) as handle:
            return handle.read()
    except OSError as error:
        raise SystemExit(f"could not read record {path}: {error}")


def record_documents(name: str, paths: list[str] | None = None):
    """Yield (physical path, text) for each logical record in the corpus.

    YAML corpora have one record per file; DUFMech has many seed-family
    records inside its newest frozen JSON worklist. Keep physical paths for
    provenance and expand records only while reading their contents.
    """
    if paths is None:
        paths = record_paths(name)
    if name == "DUFMech":
        from duf_records import documents
        yield from documents(paths)
    else:
        for path in paths:
            yield path, read_record(path)


def record_count(name: str, paths: list[str] | None = None) -> int:
    """Count logical records without reading every YAML merely to count it."""
    if paths is None:
        paths = record_paths(name)
    if name == "DUFMech":
        from duf_records import snapshot
        return len(snapshot(paths)[1])
    return len(paths)


def unchanged(name: str, before: str | None) -> None:
    """Stop if a checkout's HEAD moved while its records were being read (#122)."""
    if before is None:
        return
    now = head(name)
    if now != before.split("+", 1)[0]:
        raise SystemExit(f"{name}: HEAD moved from {before[:12]} to {str(now)[:12]} during the scan; "
                         "rerun against a checkout nothing is updating, such as a pinned snapshot.")


def summary() -> str:
    return "\n".join(f"{name:22s} {record_count(name):>7,} records" for name in ORDER)


if __name__ == "__main__":
    print(f"MECHS_ROOT={MECHS_ROOT}")
    print(summary())
