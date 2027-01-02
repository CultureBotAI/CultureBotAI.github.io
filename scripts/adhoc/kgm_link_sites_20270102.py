"""2027-01-02 KGM rollout. Insert one filtered link in each reviewed native source and run its builder."""

import argparse
import json
import os
from pathlib import Path
import subprocess

from kgm_link_workspaces_20270102 import BRANCH

BASE = "https://culturebotai.github.io/mechs/kgm/?mech="
NAV = '<a href="https://culturebotai.github.io/mechs/">All Mech projects</a>'
TEXT = '<a href="text_map.html">Text Map</a>'
TARGETS = {
    "TaxonMech": (
        "src/taxonmech/templates/index.html",
        '<a href="map.html">Text map</a>',
        "render",
        "pages/index.html",
    ),
    "ProteinTraitsMech": (
        "docs/index.html",
        '<a href="trait-tree.html">Trait tree</a>',
        "",
        "docs/index.html",
    ),
    # source, adjacent existing link, generator, generated landing file
    "HabitatMech": (
        "src/habitatmech/templates/index.html",
        "Browse the habitat tree</a>",
        "render",
        "pages/index.html",
    ),
    "CellStructureMech": (
        "src/cellstructuremech/templates/index.html",
        "Explore the structure tree</a>",
        "render",
        "pages/index.html",
    ),
    "NaturalProductMech": (
        "src/naturalproductmech/templates/index.html",
        "Explore the natural product tree</a>",
        "render",
        "pages/index.html",
    ),
    "AntibioticMech": (
        "src/antibioticmech/templates/index.html",
        "Explore the compound tree</a>",
        "render",
        "pages/index.html",
    ),
    "CMMMech": (
        "src/cmmmech/templates/index.html",
        "Explore the material tree</a>",
        "render",
        "pages/index.html",
    ),
    "TraitMech": (
        "src/traitmech/templates/index.html",
        '<a href="map.html">Text map</a>',
        "gen-pages",
        "pages/index.html",
    ),
    "PathwayMech": (
        "src/pathwaymech/cli.py",
        '          <p><a href="pathway-tree.html">Explore the pathway tree</a>',
        "render-pages",
        "pages/index.html",
    ),
    "CommunityMech": ("src/communitymech/templates/landing.html", TEXT, "gen-html", "docs/index.html"),
    "AssayMech": ("src/assaymech/site_templates/base.html", NAV, "build-site", "build/site/index.html"),
    "CofactorMech": (
        "src/cofactormech/site_templates/base.html",
        NAV,
        "build-site",
        "build/site/index.html",
    ),
    "CultureMech": ("app/index.html", TEXT, "", "app/index.html"),
    "MediaIngredientMech": ("docs/index.html", TEXT, "", "docs/index.html"),
    "EdgeMech": (
        "src/edgemech/site_assets/index.html",
        '<a href="https://github.com/CultureBotAI/EdgeMech">',
        "edge",
        "build/pages/index.html",
    ),
}


def run(repo, *args):
    subprocess.run(args, cwd=repo, check=True)


def update(work, name, apply):
    repo = work / "sites-src" / name
    if not json.loads((work / "matched" / (name + ".json")).read_text())["included"]:
        raise ValueError(name)
    if (
        subprocess.check_output(["git", "branch", "--show-current"], cwd=repo, text=True).strip()
        != BRANCH
    ):
        raise ValueError("Unexpected branch")
    source, anchor, build, output = TARGETS[name]
    if name == "PathwayMech":
        for folder in ("data/pathways", "history"):
            paths = (
                subprocess.check_output(
                    ["git", "ls-tree", "-r", "-z", "--name-only", "HEAD", folder], cwd=repo
                )
                .decode()
                .split("\0")[:-1]
            )
            if not paths or not all((repo / path).is_file() for path in paths):
                raise ValueError(f"Rendering requires the complete {folder} tree")
            run(repo, "git", "diff", "--exit-code", "HEAD", "--", folder)
    page = repo / source
    text = page.read_text()
    original = text
    link = f'<a href="{BASE}{name}">KG-Microbe map</a>'
    if name == "NaturalProductMech":
        # Keep the first word away from the floating theme button on phones (#1313).
        together = link.replace("<a ", '<a style="display:inline-block" ')
        text = text.replace(link, together)
        link = together
    if text.count(anchor) != 1:
        raise ValueError(f"Ambiguous anchor for {name}")
    if link not in text:
        if anchor.startswith("<a "):
            indent = text[: text.index(anchor)].rsplit("\n", 1)[-1]
            new = link + ("" if indent.strip() else "\n" + indent) + anchor
        else:
            # Mirror the generator's line continuations without changing rendered bytes.
            continuation = "\\" + "\n" if name == "PathwayMech" else ""
            new = anchor + " · " + continuation + link
        text = text.replace(anchor, new)
    if text.count(link) != 1:
        raise ValueError("Duplicate map link")
    print(name, source, build, flush=True)
    if not apply:
        return
    already_linked = text == original
    if not already_linked:
        page.write_text(text)
    if build == "edge":
        run(repo, "node", "--test", "tests/browser.test.cjs")
        os.environ["PYTHONPATH"] = "src"
        for mode in (["--plan"], ["--canary", "--output", "build/canary"], ["--output", "build/pages"]):
            run(repo, "python3", "-m", "edgemech.site", *mode)
        del os.environ["PYTHONPATH"]
    elif build:
        run(repo, "just", build)
    if (repo / output).read_text().count(link) != 1:
        raise ValueError("Link missing from rendered page")
    run(repo, "git", "diff", "--check")
    changes = set(
        subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD"], cwd=repo, text=True
        ).splitlines()
    )
    expected = {source}
    if output.startswith(("pages/", "docs/")):
        expected.add(output)
    if changes != expected and not (already_linked and not changes):
        raise ValueError(f"{name}: expected changes only to {expected}, found {len(changes)} files")
    run(repo, "git", "diff", "--stat")
    print(name, "link verified", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("repos", nargs="+", choices=TARGETS)
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    for member in args.repos:
        update(args.work, member, args.apply)
