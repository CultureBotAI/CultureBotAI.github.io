#!/usr/bin/env python3
"""Verify current counts and permanent-ID links used in the December 4 hub PR.

Inputs are the published site and its deployment status. Output is compact JSON
with browser measurements, public URLs and download cardinalities.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

from check_feature_routes_20261204 import CHROME, ROOT, current_deployment, snapshot


def public_json(context, url):
    response = context.request.get(url)
    if not response.ok:
        raise ValueError(f"HTTP {response.status} for {url}")
    return response.json()


def measure(context, mech, data):
    page = context.new_page()
    url = data["site"]
    page.goto(url)
    result = {"landing": url, "download_counts": {}}
    if mech == "DUFMech":
        sort = page.locator("#family-sort")
        choices = sort.locator("option").evaluate_all("xs => xs.map(o => o.value)")
        first_rows = {}
        for choice in choices:
            sort.select_option(choice)
            page.wait_for_timeout(350)
            first_rows[choice] = page.locator("#family-table tbody tr a").first.inner_text()
        if len(set(first_rows.values())) < 2:
            raise ValueError("Sorting did not change the order in the family table")
        result["first_family_by_sort"] = first_rows
        return result
    if mech == "MediaIngredientMech":
        record = data["features"]["record_pages"]["url"]
        page.goto(record)
        permanent = page.locator('link[rel="canonical"]').get_attribute("href")
        if not permanent.startswith("https://culturebotai.github.io/MediaIngredientMech/"):
            raise ValueError("Unexpected canonical record host")
        response = page.goto(permanent)
        page.wait_for_url(record)
        if not response or not response.ok:
            raise ValueError("The permanent record link failed")
        result.update(record=record, permanent=permanent, resolved_to=page.url)
        return result
    result["tiles"] = page.locator(".stat-card,.home-stat").all_inner_texts()
    listing_path = "index.json" if mech == "AIMech" else "pathway_index.json"
    listing_url = urljoin(url, listing_path)
    listing = public_json(context, listing_url)
    rows = listing if mech == "AIMech" else listing["records"]
    result["download_counts"][listing_url] = {"rows": len(rows), "unique_ids": len({r["id"] for r in rows})}
    if mech == "AIMech":
        map_url = urljoin(url, "corpus_map.json")
        result["download_counts"][map_url] = {"points": len(public_json(context, map_url)["points"])}
        result["record_pages"] = len({row["page"] for row in rows})
        result["counts_by_origin"] = {tag:sum(row["origin"] == tag for row in rows) for tag in ("curated","aio")}
        result["algorithm_count"] = sum(row["kind"] == "algorithm" for row in rows)
        tag, term = "#searchInput", "Adam"
    else:
        manifest_url = urljoin(url, "downloads/manifest.json")
        manifest = public_json(context, manifest_url)
        result["download_counts"][manifest_url] = {k:v["rows"] for k,v in manifest["files"].items()}
        tag, term = "#pathway-query", "trehalose"
    page.goto(data["features"]["search"]["url"])
    page.locator(tag).fill(term)
    result["search"] = {"term":term, "counts": snapshot(page)["counts"]}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mech", choices=["AIMech", "PathwayMech", "MediaIngredientMech", "DUFMech"])
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.plan:
        print(f"Check {args.mech} catalogue and changed feature notes -> {args.output}")
        return
    data = json.loads((ROOT / "_fleet/data/site_features.json").read_text())["mechs"][args.mech]
    before = current_deployment(args.mech, data["site"])
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME)
        result = measure(browser.new_context(), args.mech, data)
        browser.close()
    after = current_deployment(args.mech, data["site"])
    if (before["id"], before["sha"]) != (after["id"], after["sha"]):
        raise RuntimeError("Deployment changed during checks")
    result.update(mech=args.mech, revision=after["sha"], deployment=after["id"], checked_at_utc=after["header_date"])
    with args.output.open("x") as dest:
        json.dump(result, dest, indent=2)
        dest.write("\n")
    assert json.loads(args.output.read_text()) == result
    print(f"{args.mech}: {args.output}")


if __name__ == "__main__":
    main()
