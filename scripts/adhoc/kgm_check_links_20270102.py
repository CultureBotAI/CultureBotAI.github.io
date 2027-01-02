"""2027-01-02 KGM rollout. Check each filtered native link at mobile and desktop widths, collect PR checks."""

import argparse
import json
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from kgm_link_sites_20270102 import TARGETS, BASE


def check(work, names):
    query, projects = [], {}
    for name in names:
        link = (work / f"{name}-pr").read_text().strip()
        _, owner, repo, _, number = urlsplit(link).path.split("/")
        if owner != "CultureBotAI" or not number.isdigit() or not repo.replace(".", "").isalnum():
            raise ValueError(link)
        projects[name] = link
        query.append(
            f'{name}:repository(owner:"CultureBotAI",name:"{repo}")'
            + "{pullRequest(number:"
            + number
            + "){isDraft headRefOid mergeable state commits(last:1){nodes{commit{statusCheckRollup{state "
            + "contexts(first:60){nodes{... on CheckRun{name status conclusion databaseId}"
            + "... on StatusContext{context state}}}}}}}}}"
        )
    response = json.loads(
        subprocess.check_output(["gh", "api", "graphql", "-f", "query=query {" + " ".join(query) + "}"])
    )["data"]
    for name, link in projects.items():
        pr = response[name]["pullRequest"]
        roll = pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"] or {}
        checks = roll.get("contexts", {}).get("nodes", [])
        problems = [
            row
            for row in checks
            if row.get("conclusion", row.get("state")) not in ("SUCCESS", "SKIPPED", "NEUTRAL")
        ]
        local = work / "sites-src" / name if name != "hub" else Path(__file__).resolve().parents[2]
        status = subprocess.check_output(["git", "-C", local, "rev-parse", "HEAD"], text=True).strip()
        print(
            name,
            link.split("/")[-1],
            pr["state"],
            "draft" if pr["isDraft"] else "ready",
            pr["mergeable"],
            roll.get("state", "none"),
            len(checks),
            "head changed" if pr["headRefOid"] != status else "",
            json.dumps(problems),
            flush=True,
        )


def browser(work, names, live=False):
    from kgm_browser_20270102 import hosted
    from playwright.sync_api import sync_playwright, expect

    problems = []
    with sync_playwright() as engine:
        chrome = engine.chromium.launch(channel="chrome")
        for name in names:
            _, _, _, output = TARGETS[name]
            path = work / "sites-src" / name / output
            if not live and not path.is_file():
                raise ValueError(path)
            with hosted(None if live else path.parent) as base:
                route = "/index.html"
                if live:
                    project = name.lower() if name == "ProteinTraitsMech" else name
                    subdir = output if output.startswith(("pages/", "app/")) else ""
                    route = "/" + project + "/" + subdir
                for width in [320, 1360]:
                    page = chrome.new_page(viewport={"width": width, "height": 900})
                    page.route(
                        "**/*",
                        lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort(),
                    )
                    assert page.goto(base + route, wait_until="domcontentloaded").ok
                    link = page.locator(f'a[href="{BASE}{name}"]')
                    expect(link).to_have_count(1)
                    expect(link).to_be_visible()
                    link.scroll_into_view_if_needed()
                    link.focus()
                    expect(link).to_be_focused()
                    box = link.bounding_box()
                    rects = link.evaluate("""a=>Array.from(a.getClientRects(), b=>{
                        const hit=document.elementFromPoint(b.left+b.width/2,b.top+b.height/2)
                        return [b.x,b.y,b.width,b.height,a.contains(hit),hit?.tagName,hit?.className]
                    })""")
                    if (
                        box["x"] < -1
                        or box["x"] + box["width"] > width + 1
                        or not all(rect[4] for rect in rects if rect[2] > 0)
                    ):
                        problems.append((name, width, rects))
                        print("Check layout", problems[-1], flush=True)
                        page.screenshot(path=work / f"{name}-{width}.png")
                    else:
                        if live:
                            link.press("Enter")
                            expect(page).to_have_url(BASE + name)
                            expect(page.locator("#map-lede")).to_contain_text(name + " · ")
                            expect(page.locator("#rows button").first).to_be_visible()
                        print(name, width, "link visible and focusable", rects, flush=True)
                    page.close()
        chrome.close()
    if problems:
        raise ValueError(problems)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("names", nargs="+", choices=[*TARGETS, "hub"])
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--live", action="store_true", help="Follow deployed links to the filtered map")
    args = parser.parse_args()
    if args.browser or args.live:
        if "hub" in args.names:
            parser.error("Use kgm_browser_20270102.py for hub browser checks.")
        browser(args.work, args.names, args.live)
    else:
        check(args.work, args.names)
