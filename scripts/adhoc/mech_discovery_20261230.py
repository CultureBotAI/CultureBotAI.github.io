"""X-Mech #846 rollout on 2026-12-30. From the private audit & source inventory,
prepare isolated member branches, generate native landing metadata, validate
the staged HTML and optionally publish draft PRs. Never merge or change main.
Run from the hub worktree with --only RNATraitsMech for each phase first.
"""

import argparse
from html import escape
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".claude/skills/xmech-search-visibility/scripts"))
from audit import examine  # noqa: E402

PROFILES = {
    r["name"]: r for r in json.loads((ROOT / "_data/mech_discovery.json").read_text())
}
BRANCH = "xmech-search-20261230"
JUST = {"RNATraitsMech", "GapMech"}
STANDALONE = {
    "MediaIngredientMech": "docs/index.html",
    "ProteinTraitsMech": "docs/index.html",
    "ScaleupMech": "site/index.html",
    "CultureMech": "app/index.html",
    "EdgeMech": "src/edgemech/site_assets/index.html",
}
SPECIAL = {
    "PathwayMech": "cli.py",
    "DUFMech": "site.py",
    "CommunityMech": "templates/landing.html",
    "GapMech": "templates/explorer.html",
    "AssayMech": "site_templates/catalogue.html",
    "CofactorMech": "site_templates/catalogue.html",
}
BASE = {"AssayMech", "CofactorMech", "AIMech", "CMMMech"}
GENERATED = {
    k
    for k in PROFILES
    if k not in (set(STANDALONE) | JUST | {"AssayMech", "CofactorMech"})
}


def run(*args, cwd):
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


def git(folder, *args):
    return run("git", *args, cwd=folder)


def source(name):
    return Path(
        STANDALONE.get(
            name,
            "src/" + name.lower() + "/" + SPECIAL.get(name, "templates/index.html"),
        )
    )


def output(name):
    return Path("docs/index.html" if name == "CommunityMech" else "pages/index.html")


def home_tags(profile, info):
    url, name = profile["url"], profile["name"]
    title = {
        "PathwayMech": "PathwayMech — microbial pathways and proteins",
        "NaturalProductMech": "NaturalProductMech — natural products and their producers",
    }.get(name, info["title"])
    desc = info["description"] or profile["description"]
    if (
        info["canonical"]
        or info["types"]
        or info["blocked"]
        or info["og"]
        or info["url"] != url
    ):
        raise ValueError("Reconcile existing metadata for " + name)
    meta = {
        "@context": "https://schema.org",
        "@type": "WebPage"
        if name in ("ScaleupMech", "GapMech", "EdgeMech")
        else "CollectionPage",
        "name": title,
        "url": url,
        "description": desc,
        "isPartOf": {"@type": "WebSite", "name": name, "url": url},
    }
    ld = json.dumps(meta, ensure_ascii=False, indent=2).replace("<", r"\u003c")
    lines = [f'<link rel="canonical" href="{escape(url)}">']
    if not info["description"]:
        lines.append(f'<meta name="description" content="{escape(desc)}">')
    for k, v in (
        ("type", "website"),
        ("url", url),
        ("title", title),
        ("description", desc),
    ):
        lines.append(f'<meta property="og:{k}" content="{escape(v)}">')
    return "\n".join(
        [*lines, '<script type="application/ld+json">', ld, "</script>"]
    ), title


def once(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError("Check anchor: " + old[:60])
    return raw.replace(old, new)


def after_title(raw, tags):
    return once(raw, "</title>", "</title>\n" + tags)


def modify(name, wt, info):
    file = wt / source(name)
    raw = file.read_text()
    tags, title = home_tags(PROFILES[name], info)
    if 'rel="canonical"' in raw:
        raise ValueError("Already has a canonical link")
    if name == "RNATraitsMech":
        raw = after_title(raw, "{% if home %}\n" + tags + "\n{% endif %}")
    elif name == "PathwayMech":
        marker = 'return _page("PathwayMech", body, homepage=True)'
        raw = once(
            raw,
            marker,
            "discovery = "
            + repr(tags)
            + '\n    return _page("'
            + title
            + '", body, homepage=True, extra_head=discovery)',
        )
    elif name == "DUFMech":
        raw = once(
            raw,
            "def page_shell(",
            "LANDING_METADATA = " + repr(tags) + "\n\n\ndef page_shell(",
        )
        raw = once(
            raw,
            "<title>{text(title)} | DUFMech</title>",
            "<title>{text(title)} | DUFMech</title>{metadata}",
        )
        raw = once(
            raw,
            "catalogue: bool = False) -> str:",
            'catalogue: bool = False, metadata: str = "") -> str:',
        )
        raw = once(
            raw,
            'page_shell("Family catalogue", body, provenance, root=root, catalogue=True)',
            'page_shell(\n            "Family catalogue", body, provenance, root=root, catalogue=True,\n            metadata=LANDING_METADATA if path == "index.html" else "",\n        )',
        )
    elif '{% extends "base.html" %}' in raw:
        block = "head"
        if name in BASE:
            base = file.with_name("base.html")
            block = "landing_metadata"
            base.write_text(
                once(
                    base.read_text(),
                    "</title>\n",
                    "</title>\n{% block landing_metadata %}{% endblock %}",
                )
            )
        if name == "NaturalProductMech":
            raw = once(
                raw,
                "{% block title %}NaturalProductMech{% endblock %}",
                "{% block title %}" + title + "{% endblock %}",
            )
        raw = once(
            raw,
            "{% block content %}",
            "{% block "
            + block
            + " %}\n"
            + tags
            + "\n{% endblock %}\n{% block content %}",
        )
    else:
        raw = after_title(raw, tags)
    file.write_text(raw)


def verify(name, raw, info):
    tags, title = home_tags(PROFILES[name], info)
    url = PROFILES[name]["url"]
    meta = examine(raw, url)
    if (
        meta["title"] != title
        or meta["canonical"] != [url]
        or meta["og"] != url
        or not meta["description"]
        or meta["blocked"]
        or meta["h1"] != 1
        or meta["types"] not in (["CollectionPage"], ["WebPage"])
        or meta["invalid"]
        or raw.count(b'name="description"') != 1
        or tags not in raw.decode()
    ):
        raise ValueError(f"Metadata mismatch: {meta}")


def render_head(name, wt, info):
    """Render only the native head, proving exact parity on the old revision first."""
    from jinja2 import DictLoader, Environment, StrictUndefined

    file = source(name)
    dest = wt / output(name)
    old = git(wt, "show", "HEAD:" + str(output(name)))
    start = old.index("<head>")
    end = old.index("</head>") + len("</head>")
    if old[start:end] != dest.read_text()[start:end] or git(
        wt, "diff", "--name-only", "--", output(name)
    ):
        raise ValueError("Landing output drift")

    def render(base):
        def read(path):
            return (
                git(wt, "show", "HEAD:" + str(path))
                if base
                else (wt / path).read_text()
            )

        template = read(file)
        trim = name not in {"CommunityMech", "TraitMech"}
        if '{% extends "base.html" %}' in template:
            templates = {
                "index.html": template.split("{% block content %}")[0],
                "base.html": read(file.with_name("base.html")).split("</head>")[0]
                + "</head>",
            }
        else:
            templates = {"index.html": template.split("</head>")[0] + "</head>"}
        env = Environment(
            loader=DictLoader(templates),
            autoescape=True,
            trim_blocks=trim,
            lstrip_blocks=trim,
            undefined=StrictUndefined,
        )
        html = env.get_template("index.html").render(root="")
        return html[html.index("<head>") :]

    before = render(True)
    if before != old[start:end]:
        import difflib

        raise ValueError(
            "\n".join(
                difflib.unified_diff(old[start:end].splitlines(), before.splitlines())
            )[:500]
        )
    fresh = once(dest.read_text(), before, render(False))
    verify(name, fresh.encode(), info)
    dest.write_text(fresh)


def verify_boundaries(name, wt):
    """Exercise another route whenever the landing uses a shared renderer."""
    examples = {
        "RNATraitsMech": "site/records/index.html",
        "GapMech": "site/records/index.html",
        "DUFMech": "pages/browse/2.html",
        "PathwayMech": "pages/browse.html",
        "AssayMech": "build/site/tree.html",
        "CofactorMech": "build/site/tree.html",
    }
    if name in examples:
        raw = (wt / examples[name]).read_bytes()
    elif name in {"AIMech", "CMMMech", "HabitatMech", "NaturalProductMech"}:
        from jinja2 import Environment, StrictUndefined

        # A minimal sibling inheriting the same native head without a landing override.
        text = (
            (wt / source(name)).with_name("base.html").read_text().split("</head>")[0]
        )
        env = Environment(
            trim_blocks=True, lstrip_blocks=True, undefined=StrictUndefined
        )
        raw = env.from_string(text + "</head>").render(root="../").encode()
    else:
        return  # A single standalone HTML file or a dedicated template without a parent.
    url = PROFILES[name]["url"]
    data = examine(raw, "")
    if (
        not data["title"]
        or url in data["canonical"]
        or data["og"] == url
        or (
            "application/ld+json" in raw.decode()
            and url in raw.decode().split("</head>")[0]
        )
    ):
        raise ValueError("Check sibling metadata in " + name)


def paths(name):
    out = [source(name)]
    if name in BASE:
        out.append(source(name).with_name("base.html"))
    if name in GENERATED:
        out.append(output(name))
    return sorted(map(str, out))


def process(name, a):
    primary = a.root / name
    repo_info = json.loads((ROOT / ".temp/sources" / name / "info.json").read_text())
    repo = repo_info["repo"]
    if repo.lower() != "culturebotai/" + name.lower():
        raise ValueError(repo)
    orig = git(primary, "remote", "get-url", "origin").lower().removesuffix(".git")
    if orig not in (
        "https://github.com/" + repo.lower(),
        "git@github.com:" + repo.lower(),
    ):
        raise ValueError("Origin mismatch")
    wt = (
        (Path.home() / "worktrees" if name in JUST else Path.home() / "agent-work")
        / name
        / BRANCH
    )
    out = ROOT / ".temp/rollout" / name
    info = json.loads((ROOT / ".temp/search-audit" / name / "audit.json").read_text())[
        "home"
    ]
    print(name, a.phase, wt, *paths(name), flush=True)
    if a.phase == "plan":
        home_tags(PROFILES[name], info)
        return
    out.mkdir(exist_ok=True, parents=True)
    if a.phase == "prepare":
        if wt.exists() or git(primary, "branch", "--list", BRANCH):
            raise ValueError("Existing checkout or branch")
        if name in JUST:
            run("just", "worktree", BRANCH, cwd=primary)
        else:
            git(primary, "fetch", "--quiet", "origin", "main")
            git(
                primary,
                "worktree",
                "add",
                "--no-track",
                "--no-checkout",
                "-b",
                BRANCH,
                wt,
                "origin/main",
            )
            # Avoid duplicating hundreds of thousands of record files and research archives.
            git(
                wt,
                "sparse-checkout",
                "set",
                "--no-cone",
                "/README.md",
                "/AGENTS.md",
                "/CLAUDE.md",
                "/justfile",
                "/pyproject.toml",
                "/uv.lock",
                "/src/" + name.lower() + "/templates/",
                "/src/" + name.lower() + "/site_templates/",
                "/scripts/render_pages.py",
                *["/" + p for p in paths(name)],
            )
            git(wt, "checkout", "--quiet")
    if a.phase == "boundaries":
        if git(wt, "branch", "--show-current") != BRANCH:
            raise ValueError("Review branch")
        verify_boundaries(name, wt)
        return
    if (
        git(wt, "branch", "--show-current") != BRANCH
        or git(wt, "rev-parse", "HEAD") != repo_info["head"]
    ):
        raise ValueError("Review updated base")
    if not (wt / source(name)).is_file() or (wt / source(name)).is_symlink():
        raise ValueError("Check source")
    if a.phase == "prepare":
        if git(wt, "status", "--porcelain"):
            raise ValueError("Unexpected local changes")
        return
    if a.phase == "edit":
        if git(wt, "status", "--porcelain"):
            raise ValueError("Unexpected local changes")
        modify(name, wt, info)
        return
    if a.phase == "render":
        if name not in GENERATED:
            raise ValueError("Native build or static source required")
        if name in {"DUFMech", "PathwayMech"}:
            git(wt, "sparse-checkout", "disable")
            run("uv", "run", "--locked", "python", "scripts/render_pages.py", cwd=wt)
        else:
            render_head(name, wt, info)
        return
    if a.phase == "check":
        path = wt / (output(name) if name in GENERATED else source(name))
        if name in JUST:
            path = wt / "site/index.html"
        elif name in {"AssayMech", "CofactorMech"}:
            path = wt / "build/site/index.html"
        # The two Python builders regenerate and byte-compare all outputs with
        # --check. Require the full native build, including non-landing pages.
        if name in {"DUFMech", "PathwayMech"}:
            run(
                "uv",
                "run",
                "--locked",
                "python",
                "scripts/render_pages.py",
                "--check",
                cwd=wt,
            )
        verify_boundaries(name, wt)
        verify(name, path.read_bytes(), info)
        git(wt, "diff", "--check")
        if name == "DUFMech":
            from check_duf_discovery_20261230 import audit as check_site

            check_site(wt, repo_info["head"])
            print("Inspect and stage the complete reviewed DUFMech diff separately.")
            return
        if sorted(git(wt, "diff", "--name-only").splitlines()) != paths(name):
            raise ValueError("Unexpected diff")
        (out / "checked.diff").write_text(git(wt, "diff", "--", *paths(name)) + "\n")
        return
    if a.phase == "publish":
        if name == "DUFMech":
            raise ValueError(
                "DUFMech requires the complete reviewed renderer fingerprint update"
            )
        if (out / "checked.diff").read_text() != git(
            wt, "diff", "--", *paths(name)
        ) + "\n":
            raise ValueError("Check again before publishing")
        if git(wt, "diff", "--cached", "--name-only"):
            raise ValueError("Already staged")
        if not git(wt, "config", "user.email").endswith("@users.noreply.github.com"):
            raise ValueError("Confirm private commit identity")
        title = f"Identify the {name} landing page for search and link previews"
        git(wt, "add", "--", *paths(name))
        git(wt, "commit", "-m", title)
        git(wt, "push", "--set-upstream", "origin", BRANCH)
        head = git(wt, "rev-parse", "HEAD")
        if not git(wt, "ls-remote", "origin", "refs/heads/" + BRANCH).startswith(
            head + "\t"
        ):
            raise ValueError("Remote mismatch")
        body = (
            "Part of CultureBotAI/CultureBotAI.github.io#846.\n\n"
            "Declare the public landing URL, description, Open Graph metadata and page-specific Schema.org JSON-LD in initial HTML. "
            "Keep record routes, scientific content and crawler permissions unchanged.\n\n"
            "Checked the page against the audited public route, including title, heading, description, canonical, preview URL, JSON syntax, schema type and index controls. "
            "Post-publication verification remains pending."
        )
        link = run(
            "gh",
            "pr",
            "create",
            "--draft",
            "--repo",
            repo,
            "--head",
            BRANCH,
            "--base",
            "main",
            "--title",
            title,
            "--body",
            body,
            cwd=wt,
        )
        (out / "pr.json").write_text(
            json.dumps(dict(url=link, sha=head, base=repo_info["head"])) + "\n"
        )
        print(link, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument(
        "--phase",
        choices=("plan", "prepare", "edit", "render", "check", "boundaries", "publish"),
        default="plan",
    )
    parser.add_argument("--only", choices=PROFILES, nargs="+")
    parser.add_argument("--skip", nargs="+", choices=PROFILES, default=[])
    args = parser.parse_args()
    for target in args.only or sorted(PROFILES):
        if target not in args.skip:
            process(target, args)
