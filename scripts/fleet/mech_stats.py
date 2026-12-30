"""Count reviewed records per Mech and merged pull requests across the suite.

Run from the site root: `python3 scripts/fleet/mech_stats.py`. Writes
_fleet/data/mech_stats.json, which assemble_page.py substitutes into the stat
strip and the Mech cards. Needs the checkouts (see roots.py) and a `gh` that
can read the CultureBotAI repositories; pass --no-prs to recount records only
and keep the pull-request numbers already on file. A records-only recount
requires cached counts for every Mech, CLAW and the website.

Two facts per Mech, and they come from different places:

- Reviewed records are counted here, from the same record files the rest of the
  pipeline reads. Whether a Mech tracks review at all is decided by its LinkML
  schema, not by the values its records happen to carry: where a status slot's
  enum permits REVIEWED, a count of zero is a real zero. MediaIngredientMech
  and CultureMech do have a mapping_status, but its
  enum runs UNMAPPED to AMBIGUOUS and never reaches REVIEWED, so it grades
  mapping completeness rather than review; CommunityMech has no such slot.
  Mechs without a REVIEWED-bearing status slot are recorded as null rather
  than zero, because "nobody has reviewed one" and "this Mech does not track
  review" are different claims and the page should not make the second look
  like the first. AIMech's imported and maintained concepts allow only
  NOT_REVIEWED and DRAFT respectively; its separate scientific-review
  observations do not promote the record status, so its count is also null.
- Merged pull requests are asked of GitHub, since the local checkout knows only
  the branch it is on. The count is every merged pull request in the
  repository's history, curation and automation alike: seeding runs,
  regeneration and dependency updates land the same way human curation does.
  It measures repository development activity, not how much of it was human.
  CLAW and the website contribute to the total in separate repository rows;
  they do not add scientific records or change any Mech card's PR count.
"""
from __future__ import annotations

import datetime as _dt
import glob
import json
import os
import re
import subprocess
import sys

try:
    import yaml
except ModuleNotFoundError:  # the only pipeline script that needs it; see #68
    raise SystemExit(
        "mech_stats.py needs PyYAML to read each Mech's schema and find the slot "
        "that records review. Install it with `pip install pyyaml`."
    )

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from participation import eligible
from roots import ORDER, RECORD_GLOBS, is_withheld, mech_root, record_documents, record_paths, revision, unchanged

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "_fleet", "data", "mech_stats.json")

# The repository name is not always the Mech name: ProteinTraitsMech publishes
# from a lowercase repo, and GitHub redirects the mixed-case form, which the
# search API does not follow.
GH_REPO = {"ProteinTraitsMech": "proteintraitsmech"}

# Count infrastructure and empty registries once even when outside the census.
SERVICE_REPOS = ("culturebotai-claw", "CultureBotAI.github.io")
ADDITIONAL_REPOS = SERVICE_REPOS + tuple(name for name in eligible("activity") if name not in ORDER)

# Site coverage and canonical CLAW admission are separate facts.
MEMBERS = ORDER

# Record globs for members the census has not reached yet. Counting reviewed
# records needs only a corpus, not a vocabulary scan, so these can be reported
# before prefix_census.py and build_subsets.py are rerun to include them.
EXTRA_GLOBS: dict[str, list[str]] = {}  # TaxonMech moved into roots.RECORD_GLOBS (#87)
RECORD_GLOBS.update({m: g for m, g in EXTRA_GLOBS.items() if m not in RECORD_GLOBS})

# Top-level only. A nested entry_status or a reviewed: true deeper in the file
# describes one entry inside a record, not the record, and counting those would
# report more reviewed records than a Mech has records.
STATUS = re.compile(
    r"^(?:(mapping_status|curation_status|status)\s*:\s*[\"']?([A-Z_]+)[\"']?"
    r"|  \"(mapping_status|curation_status|status)\"\s*:\s*\"([A-Z_]+)\"\s*,?)\s*$",
    re.M,
)


def review_slot(mech: str) -> str | None:
    """The record field whose schema enum permits REVIEWED, if the Mech has one.

    Asking the schema rather than the records is what separates a Mech with
    nothing reviewed yet from a Mech that grades something else entirely.
    MediaIngredientMech and CultureMech would otherwise report zero reviewed
    off a mapping_status that cannot take the value.
    """
    if is_withheld(mech):
        raise SystemExit(f"{mech}: withheld Mech must not contribute to suite statistics")
    # The fleet still measures DUFMech's frozen seed worklist, not its newer
    # native FamilyRecord corpus. That worklist has no review-status field;
    # adopting a native schema must not turn unknown review coverage into zero.
    if mech == "DUFMech":
        return None
    root = mech_root(mech)
    slots: dict = {}
    enums: dict = {}
    for path in sorted(glob.glob(os.path.join(root, "src", "**", "schema", "*.yaml"), recursive=True)):
        try:
            with open(path, encoding="utf-8") as handle:
                doc = yaml.safe_load(handle) or {}
        except yaml.YAMLError:
            continue
        slots.update(doc.get("slots") or {})
        enums.update(doc.get("enums") or {})
        for cls in (doc.get("classes") or {}).values():
            for name, defn in (cls.get("attributes") or {}).items():
                slots.setdefault(name, defn)
    candidates = ("status",) if mech in {"RNATraitsMech", "GapMech"} else ("mapping_status", "curation_status")
    for field in candidates:
        defn = slots.get(field)
        rng = defn.get("range") if isinstance(defn, dict) else None
        allowed = (enums.get(rng) or {}).get("permissible_values") or {}
        if "REVIEWED" in allowed:
            return field
    return None


def review_census(mech: str) -> tuple[int, int | None, str | None, str | None]:
    """Records, reviewed records, the field that said so, and the revision read."""
    if is_withheld(mech):
        raise SystemExit(f"{mech}: withheld Mech must not contribute to suite statistics")
    paths = record_paths(mech)
    # Taken before the reads and checked after, as in prefix_census.py (#122).
    rev = revision(mech, paths)
    field = review_slot(mech)
    records, reviewed = 0, 0 if field is not None else None
    for _, text in record_documents(mech, paths):
        records += 1
        if field is not None:
            if text.lstrip().startswith("{"):
                try:
                    doc = json.loads(text)
                except ValueError:
                    doc = None
                if isinstance(doc, dict):
                    reviewed += doc.get(field) == "REVIEWED"
                    continue
            for m_y, v_y, m_j, v_j in STATUS.findall(text):
                key, value = (m_y, v_y) if m_y else (m_j, v_j)
                if key == field:
                    reviewed += value == "REVIEWED"
                    break
    unchanged(mech, rev)
    return records, reviewed, field, rev


def merged_prs(mech: str) -> int:
    repo = GH_REPO.get(mech, mech)
    if is_withheld(mech) or is_withheld(repo):
        raise SystemExit(f"{mech}: withheld Mech must not contribute to suite statistics")
    out = subprocess.run(
        ["gh", "api", "-X", "GET", "search/issues", "-f",
         f"q=repo:CultureBotAI/{repo} is:pr is:merged"],
        capture_output=True, text=True,
    )
    if out.returncode != 0:
        raise SystemExit(f"{mech}: gh could not count merged PRs for {repo}: {out.stderr.strip()}")
    result = json.loads(out.stdout)
    if (not isinstance(result, dict) or result.get("incomplete_results") is not False
            or type(result.get("total_count")) is not int or result["total_count"] < 0):
        raise SystemExit(f"{mech}: incomplete GitHub PR count")
    return result["total_count"]


def cached_prs() -> dict[str, int]:
    """Read every required cached PR count without falling back to GitHub."""
    try:
        with open(OUT, encoding="utf-8") as handle:
            cached = json.load(handle)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"--no-prs requires cached PR counts in {OUT}: {exc}") from exc
    if not isinstance(cached, dict):
        raise SystemExit("--no-prs requires a statistics object with cached PR counts")

    counts = {}
    for field, key, required in (("mechs", "mech", MEMBERS),
                                 ("additional_repositories", "repo", ADDITIONAL_REPOS)):
        rows = cached.get(field, [])
        if not isinstance(rows, list):
            raise SystemExit(f"--no-prs requires a cached {field} list")
        for row in rows:
            if not isinstance(row, dict):
                raise SystemExit(f"--no-prs found an invalid cached {field} row")
            name = row.get(key)
            if is_withheld(name) or is_withheld(row.get("repo")):
                raise SystemExit(f"--no-prs found withheld Mech {name or row.get('repo')} in {OUT}")
            if name not in required:
                continue
            expected_repo = GH_REPO.get(name, name)
            if row.get("repo") != expected_repo:
                raise SystemExit(
                    f"--no-prs requires cached repository {expected_repo} for {name}"
                )
            if name in counts:
                raise SystemExit(f"--no-prs found duplicate cached PR counts for {name}")
            value = row.get("merged_prs")
            if type(value) is not int or value < 0:
                raise SystemExit(f"--no-prs requires a nonnegative cached merged_prs integer for {name}")
            counts[name] = value
    missing = [name for name in (*MEMBERS, *ADDITIONAL_REPOS) if name not in counts]
    if missing:
        raise SystemExit(
            "--no-prs is missing cached PR counts for " + ", ".join(missing)
            + "; run mech_stats.py without --no-prs to collect them"
        )
    return counts


def main() -> None:
    keep_prs = "--no-prs" in sys.argv
    old = cached_prs() if keep_prs else {}

    mechs = []
    for name in MEMBERS:
        records, reviewed, field, rev = review_census(name)
        prs = old[name] if keep_prs else merged_prs(name)
        # The revision is derived here rather than typed into the output: the
        # previous refresh added source_revision by hand, so rerunning this
        # script would have silently dropped it.
        mechs.append({"mech": name, "repo": GH_REPO.get(name, name), "records": records,
                      "reviewed": reviewed, "status_field": field, "merged_prs": prs,
                      "source_revision": rev})
        shown = "not tracked" if reviewed is None else f"{reviewed:,} reviewed"
        print(f"{name:<22} {records:>8,} records  {shown:<16} {prs:>5,} merged PRs")

    additional = []
    for repo in ADDITIONAL_REPOS:
        prs = old[repo] if keep_prs else merged_prs(repo)
        additional.append({"repo": repo, "merged_prs": prs})
        print(f"{repo:<22} {'development activity only':<34} {prs:>5,} merged PRs")

    blob = {
        "as_of": _dt.datetime.now(_dt.timezone.utc).date().isoformat(),
        "merged_prs_total": sum(m["merged_prs"] for m in mechs + additional),
        "mechs": mechs,
        "additional_repositories": additional,
    }
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(blob, handle, indent=1, ensure_ascii=False)
    print(f"\n{blob['merged_prs_total']:,} merged PRs across {len(mechs) + len(additional)} repositories -> {OUT}")


if __name__ == "__main__":
    main()
