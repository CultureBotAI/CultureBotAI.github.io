"""Advance verified source links for the December 2026 X-Mech refresh PR.

Inputs are the old site audit in Git, the new frozen checkouts and pins, and
the maintained reader-facing pages. Output is an inspected link-change plan
or, with --apply, those same edits. December 4, 2026.
"""
import argparse
from difflib import SequenceMatcher
from functools import lru_cache
import json
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[2]
BASE = "8effb4aac3dbac2561c11677aba3285a332b1f92"
FILES = [
    "_fleet/fleet_fragment.html", "_fleet/mechs_template.md", "resources.md",
    "index.md", "research.md", "microgrowagents.md", "culturemech.md",
    "mediaingredientmech.md", "communitymech.md", "kg-microbe.md",
]
LINK = re.compile(r'https://github\.com/CultureBotAI/([\w.-]+)/(blob|tree)/([0-9a-f]{40})/([^\s<>"()#]+)(#L[^\s<>"()]*)?')
CAPTION = re.compile(r'([\w./-]+)@([0-9a-f]{40})(?::(\d+))?')


def line_numbers(fragment):
    """Reject a partial match before moving or verifying a line reference (#863)."""
    if fragment is None:
        return None
    if not re.fullmatch(r"#L[1-9][0-9]*(?:-L[1-9][0-9]*)?", fragment):
        raise ValueError(f"Unsupported GitHub line anchor: {fragment}")
    return fragment[2:]


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


@lru_cache(maxsize=None)
def translated_line(repo, path, old, new, line):
    old_lines = git(repo, "show", f"{old}:{path}").splitlines()
    new_lines = git(repo, "show", f"{new}:{path}").splitlines()
    for a, b, size in SequenceMatcher(None, old_lines, new_lines, autojunk=False).get_matching_blocks():
        if a <= line - 1 < a + size:
            return line - a + b
    raise ValueError(f"Evidence line changed: {repo.name}/{path}:{line}")


def advance_link(match, planned):
    """Translate a complete source URL, including both endpoints of a range (#858)."""
    repo, kind, old, path, fragment = match.groups()
    if old not in planned:
        return match[0]
    expected, new, clone = planned[old]
    if repo.lower() != expected:
        raise ValueError(f"Repository and revision disagree: {match[0]}")
    anchor = line_numbers(fragment)
    git(clone, "cat-file", "-e", f"{new}:{path}")
    url = f"https://github.com/CultureBotAI/{repo}/{kind}/{new}/{path}"
    if not anchor:
        return url
    first, _, last = anchor.partition("-L")
    start = translated_line(clone, path, old, new, int(first))
    url += f"#L{start}"
    if last:
        end = translated_line(clone, path, old, new, int(last))
        if int(last) < int(first) or end < start:
            raise ValueError(f"Reversed evidence range: {match[0]}")
        url += f"-L{end}"
    return url


def advance_caption(match, planned):
    """Only replace the matched token, even if another shares a prefix (#862)."""
    path, old, line = match.groups()
    if old not in planned:
        return match[0]
    _, new, clone = planned[old]
    git(clone, "cat-file", "-e", f"{new}:{path}")
    replacement = path + "@" + new
    if line:
        replacement += ":" + str(translated_line(clone, path, old, new, int(line)))
    return replacement


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--base", default=BASE, help="Hub commit containing the prior site audit")
    parser.add_argument("--only", choices=FILES)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    pins = json.loads((args.snapshot / "revisions.json").read_text())["mechs"]
    old_rows = json.loads(git(ROOT, "show", args.base + ":_fleet/data/site_audit.json"))["repositories"]
    old_by_repo = {row["repo"].lower(): row["sha"] for row in old_rows}
    planned = {}
    for name, row in pins.items():
        # A newly participating catalogue has no earlier census links.
        old = old_by_repo.get(row["repo"].lower())
        if old is None:
            continue
        planned[old] = (row["repo"].lower(), row["sha"], args.snapshot / "mechs" / name)
    changes = {}
    for rel in [args.only] if args.only else FILES:
        original = (ROOT / rel).read_text()
        result = LINK.sub(lambda match: advance_link(match, planned), original)
        # Some evidence captions cite additional path@hash:line pairs.
        result = CAPTION.sub(lambda match: advance_caption(match, planned), result)
        for old, (_, new, _) in planned.items():
            if old in result:
                result = result.replace(old, new)
            result = result.replace(f"[`{old[:7]}`]", f"[`{new[:7]}`]")
        if result != original:
            changes[rel] = result
    for rel, result in changes.items():
        print(rel)
        if args.apply:
            (ROOT / rel).write_text(result)


if __name__ == "__main__":
    main()
