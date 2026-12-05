#!/usr/bin/env python3
"""Check public browser routes and controls for the December 4 hub refresh.

Inputs: the November 19 site feature audit and live GitHub Pages deployments.
Output: per-site JSON receipts with aggregate UI measurements for the refresh PR.
The raw scientific records are outside this audit.
"""
import argparse
import datetime as dt
import json
import subprocess
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from audit_browser_group_b_20261104 import PROFILES, SELECT_FACETS, deployment

ROOT = Path(__file__).resolve().parents[2]
HUB_BASELINE = "8effb4aac3dbac2561c11677aba3285a332b1f92"
PROBES = dict(PROFILES, TraitMech=("#record-query", ["METPO:1004002"], "#record-sort", "#facet-clear-btn"))
FACETS = dict(SELECT_FACETS, TraitMech=["#record-category", "#record-kind"])
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SNAPSHOT = r"""() => {
  const visible = el => el.getClientRects().length > 0;
  const counts = [...document.querySelectorAll('[role=status],[aria-live],[id*=count i],[id*=stats],.stat,.metric')]
    .filter(el => visible(el) && el.innerText && el.innerText.length < 180)
    .map(el => el.innerText.trim().replace(/\s+/g,' ')).filter(Boolean);
  const footer = [...document.querySelectorAll('footer')].map(el=>el.innerText.trim().replace(/\s+/g,' ')).join(' ');
  const main = document.querySelector('main') || document.body;
  return {title:document.title, body_length:main.innerText.length,
    counts:[...new Set(counts)].slice(0,18), document_width:document.documentElement.scrollWidth,
    viewport_width:innerWidth, footer:footer.slice(0,1500), links:main.querySelectorAll('a[href]').length,
    visible_rows:[...main.querySelectorAll('tbody tr')].filter(visible).length,
    svg_shapes:main.querySelectorAll('svg path,svg line,svg circle').length, canvases:main.querySelectorAll('canvas').length,
    suite_links:document.querySelectorAll('a[href="https://culturebotai.github.io/mechs/"]').length,
    selects:[...document.querySelectorAll('select')].map(el=>el.id), theme:document.documentElement.dataset.theme || null};
}"""


def current_deployment(name, site):
    dep = deployment(name, site)
    published = parsedate_to_datetime(dep["last_modified"])
    requested = dt.datetime.fromisoformat(dep["created_at"].replace("Z", "+00:00"))
    if dep["state"] != "success" or dep["http_status"] != 200 or published < requested:
        raise RuntimeError(f"Live deployment could not be verified for {name}")
    return dep


def snapshot(page):
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(650)
    return page.evaluate(SNAPSHOT)


def actions(page, mech):
    query, values, sort, reset = PROBES[mech]
    field = page.locator(query)
    field.wait_for()
    if mech == "MediaIngredientMech":
        page.wait_for_function("document.querySelectorAll('tbody tr').length || document.body.innerText.includes('2,956')")
    report = {}
    def details(label):
        state = snapshot(page)
        report[label] = {k: state[k] for k in ("counts", "visible_rows")}
    details("initial")
    for value in (values[0], "zzzzzz-nonmatching-audit"):
        field.fill(value)
        details("known_identifier" if value == values[0] else "no_match")
    field.fill("")
    for selector in FACETS.get(mech, [])[:1]:
        control = page.locator(selector)
        if control.count():
            options = control.locator("option").evaluate_all("xs=>xs.filter(x=>!x.disabled && x.value).map(x=>x.value)")
            if options:
                control.select_option(options[-1])
                details("filter")
    if sort and page.locator(sort).count():
        options = page.locator(sort).locator("option").evaluate_all("xs=>xs.filter(x=>!x.disabled).map(x=>x.value)")
        page.locator(sort).select_option(options[-1])
        details("sort")
    if reset and page.locator(reset).count() and page.locator(reset).first.is_visible():
        page.locator(reset).first.click()
        details("reset")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mech", choices=sorted(PROBES))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    initial = subprocess.check_output(
        ["git", "show", f"{HUB_BASELINE}:_fleet/data/site_features.json"], cwd=ROOT
    )
    config = json.loads(initial)["mechs"][args.mech]
    site, features = config["site"], config["features"]
    routes = dict.fromkeys([site, *(v["url"] for v in features.values())])
    routes = [url for url in routes if urlsplit(url).netloc == urlsplit(site).netloc
              and not urlsplit(url).path.endswith((".json", ".csv", ".tsv", ".gz", ".yaml"))]
    if args.plan:
        print(f"{args.mech}: {len(routes)} evidence URLs and browser action checks -> {args.output}")
        return
    if args.output.exists():
        raise FileExistsError(args.output)
    before = current_deployment(args.mech, site)
    result = {"mech": args.mech, "baseline_revision": config["deployed_revision"], "deployment_before": before,
              "routes": {}, "observed_at_utc": dt.datetime.now(dt.timezone.utc).isoformat()}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=CHROME)
        context = browser.new_context(viewport={"width":1280,"height":800}, color_scheme="light")
        page = context.new_page()
        for url in routes:
            page.set_viewport_size({"width":1280,"height":800})
            response = page.goto(url, wait_until="domcontentloaded", timeout=90000)
            if not response or not response.ok:
                raise ValueError(f"{url} returned {response.status if response else None}")
            desktop = snapshot(page)
            if desktop["body_length"] < 80:
                raise ValueError(f"No populated content at {url}")
            page.set_viewport_size({"width":390,"height":844})
            narrow = snapshot(page)
            result["routes"][url] = {"http": response.status, **desktop, "width_at_390": narrow["document_width"]}
        page.set_viewport_size({"width":1280,"height":800})
        page.goto(features["search"]["url"], wait_until="domcontentloaded")
        result["actions"] = actions(page, args.mech)
        browser.close()
    after = current_deployment(args.mech, site)
    if (after["id"], after["sha"]) != (before["id"], before["sha"]):
        raise RuntimeError("Deployment changed during browser checks")
    result["deployment_after"] = after
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as dest:
        json.dump(result, dest, indent=2)
        dest.write("\n")
    if json.loads(args.output.read_text()) != result:
        raise ValueError("Receipt verification failed")
    print(f"{args.mech}: {len(routes)} URLs, {len(result['actions'])} actions, {before['sha'][:9]}")


if __name__ == "__main__":
    main()
