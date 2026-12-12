#!/usr/bin/env python3
"""Check keyboard/touch access to the X-Mech matrix for hub #701, 2026-12-12.

The input is the live hub page or an explicit snapshot URL. Write one JSON receipt per device for the
repository-support audit. Run desktop first, inspect the receipt, then touch.
The probe only navigates, reads, scrolls and selects an existing status icon.
"""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import re

from playwright.sync_api import sync_playwright


BASE = "https://culturebotai.github.io/mechs/"
SUPPORT = "mech-repository-support-matrix"
RECENT = "recent-additions"
SUPPLIED = "recent-additionsj"
FOCUSABLE = (
    "a[href], button, input, select, textarea, summary, "
    "[contenteditable=true], [tabindex]:not([tabindex='-1'])"
)


def focus(page):
    return page.evaluate("""() => {
        const e = document.activeElement;
        return {tag: e.tagName, id: e.id, text: (e.innerText || '').slice(0, 80),
                inMatrix: !!e.closest('table.fleet-caps')};
    }""")


def inspect(browser, device, url):
    touch = device == "touch"
    context = browser.new_context(
        viewport={"width": 390 if touch else 1280, "height": 844 if touch else 900},
        is_mobile=touch, has_touch=touch, device_scale_factor=3 if touch else 1,
    )
    page = context.new_page()
    response = page.goto(url, wait_until="domcontentloaded")
    headings = {
        key: page.locator('[id="' + key + '"]').all_inner_texts()
        for key in (SUPPLIED, RECENT, SUPPORT)
    }
    navigation = {
        key: page.locator('a[href="#' + key + '"]').evaluate_all(
            "links => links.map(e => ({text: e.innerText, label: e.getAttribute('aria-label')}))"
        ) for key in (SUPPLIED, RECENT, SUPPORT)
    }
    region = page.get_by_role("region", name="Fleet capability adoption, one column per capability")
    table = region.locator("table")
    repository, capability = "DUFMech", "Causal-graph coverage"
    row = table.get_by_role("rowheader", name=repository, exact=True).locator("..")
    heading = table.get_by_role("columnheader", name=re.compile(f"^{re.escape(capability)}$", re.I))
    column = heading.evaluate("header => header.cellIndex")
    icon = row.locator(":scope > :is(th,td)").nth(column).get_by_role("img")
    title = icon.get_attribute("title") or ""
    accessible = icon.get_attribute("aria-label") or ""
    # A promoted cell can give only its state and no explanation.
    _, _, description = (title or accessible).partition(": ")
    status, _, reason = description.partition(". ")
    # Count renderable cell content separately from DOM metadata and the accessibility tree.
    visible_cells = table.locator("tbody td").evaluate_all(
        "cells => cells.filter(cell => cell.innerText.trim().length > 0).length"
    )

    def visible_explanation():
        if not reason:
            return None
        text = " ".join(page.locator("body").inner_text().split())
        return " ".join(reason.split()) in text

    result = {
        "date": datetime.now(timezone.utc).isoformat(), "device": device,
        "chrome": browser.version, "playwright": version("playwright"),
        "url": page.url, "status": response.status if response else None,
        "headings": headings, "in_page_links": navigation,
        "region_label": region.get_attribute("aria-label"), "region_tabindex": region.get_attribute("tabindex"),
        "rows": table.locator("tbody tr").count(), "cells": table.locator("tbody td").count(),
        "nonempty_visible_cells": visible_cells,
        "descendant_focus_targets": region.locator(FOCUSABLE).count(),
        "native_disclosures": region.locator("details, [aria-expanded], [popover]").count(),
        "manifest_links": page.locator('a[href*="/src/kg_microbe_fleet/fleet.yaml"]').evaluate_all(
            "links => links.map(e => ({text: e.innerText, href: e.href}))"
        ),
        "sample_cell": {"repo": repository, "capability": capability, "declared_state": status,
                        "has_explanation": bool(reason), "role": icon.get_attribute("role"),
                        "title_equals_accessible_name": title == accessible,
                        "name_in_chrome_accessibility_tree": bool(accessible) and accessible in icon.aria_snapshot()},
        "reason_visible_before": visible_explanation(),
    }
    if touch:
        icon.tap()
        result["focus_after_tap"] = focus(page)
    else:
        region.focus()
        result["focus_before_tab"] = focus(page)
        page.keyboard.press("Tab")
        result["focus_after_tab"] = focus(page)
    result["reason_visible_after"] = visible_explanation()
    result["open_popovers_or_dialogs"] = page.locator("dialog[open], :popover-open, [role=tooltip]:visible").count()
    result["displayed_legend"] = region.locator("xpath=following-sibling::*[1]").inner_text()
    context.close()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("desktop", "touch"), required=True)
    parser.add_argument("--url", default=BASE + "#" + SUPPLIED,
                        help="Absolute URL to inspect, including any fragment (defaults to the reported hub URL)")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        receipt = inspect(browser, args.device, args.url)
        browser.close()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Verified {receipt['status']} for {receipt['rows']} rows and {receipt['cells']} cells on {args.device}.")


if __name__ == "__main__":
    main()
