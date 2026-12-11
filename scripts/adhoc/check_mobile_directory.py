"""Check #533 and #572 on a rendered Mech directory, 2026-12-10.

Input: a Pages URL (optionally with the local fleet stylesheet). Output: viewport
widths plus the results of real pointer and keyboard activation of a census cell.
"""
import argparse
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
CELL = '#fleet-heat button[data-mech="CofactorMech"][data-voc="CHEBI"]'


def check_layout(page, width):
    window_width, viewport, document = page.evaluate(
        "[innerWidth, document.documentElement.clientWidth, document.documentElement.scrollWidth]"
    )
    for selector in (".fleet-recent-card", ".mech-card"):
        cards = page.locator(selector)
        expect(cards.first).to_be_visible()
        offenders = cards.evaluate_all("""(cards, width) => cards.filter(card => {
            const box = card.getBoundingClientRect();
            const css = getComputedStyle(card);
            const left = box.left + parseFloat(css.borderLeftWidth) + parseFloat(css.paddingLeft);
            const right = box.right - parseFloat(css.borderRightWidth) - parseFloat(css.paddingRight);
            const outside = rect => rect.left < left - 0.5 || rect.right > right + 0.5;
            if (box.left < -0.5 || box.right > width + 0.5) return true;
            const items = card.querySelectorAll('*');
            if ([...items].some(item => [...item.getClientRects()].some(outside))) return true;
            const walker = document.createTreeWalker(card, NodeFilter.SHOW_TEXT);
            const range = document.createRange();
            while (walker.nextNode()) {
                range.selectNodeContents(walker.currentNode);
                if ([...range.getClientRects()].some(outside)) return true;
            }
            return false;
        }).map(card => card.querySelector('h3')?.textContent || card.className)""", viewport)
        if offenders:
            raise AssertionError(f"{width}px viewport, {document}px document: overflow in {offenders}")
    if window_width != width or document != viewport:
        raise AssertionError(f"Expected {width}px, measured {viewport}px viewport, {document}px document")


def scroll_to_census_cell(cell):
    # Scroll across the table, then bring the cell into the visible area beside the sticky row label.
    start, end, hit = cell.evaluate("""button => {
        const wrap = button.closest('.fleet-heat-wrap');
        wrap.scrollTo({left: wrap.scrollWidth, behavior: 'instant'});
        const start = wrap.scrollLeft;
        const box = button.getBoundingClientRect();
        const visibleLeft = button.closest('tr').querySelector('th').getBoundingClientRect().right;
        const visibleRight = wrap.getBoundingClientRect().right;
        wrap.scrollBy({left: box.x + box.width / 2 - (visibleLeft + visibleRight) / 2, behavior: 'instant'});
        window.scrollBy({top: box.y + box.height / 2 - innerHeight / 2, behavior: 'instant'});
        const target = button.getBoundingClientRect();
        const hit = document.elementFromPoint(target.x + target.width / 2, target.y + target.height / 2);
        return [start, wrap.scrollLeft, button.contains(hit)];
    }""")
    print(f"Heatmap scrollLeft {start} → {end}; target center hit: {hit}", flush=True)
    if not hit:
        raise AssertionError("Census cell is not exposed after horizontal scrolling")


def check(browser, url, width, css):
    portable = width < 600
    page = browser.new_page(viewport={"width": width, "height": 900}, is_mobile=portable, has_touch=portable)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    try:
        response = page.goto(url)
        if not response or not response.ok:
            raise RuntimeError(f"HTTP error at {url}")
        page.locator("#fleet-nodes a").first.wait_for()
        if css is not None:
            page.locator("style").evaluate_all("""(styles, css) => {
                const matches = styles.filter(style => style.textContent.includes('.fleet-recent-grid'));
                if (matches.length !== 1) throw Error('Expected a single directory stylesheet');
                matches[0].textContent = css;
            }""", css)
        page.evaluate("document.fonts.ready")
        check_layout(page, width)

        # Retrace the two graph-detail selections before moving to the census.
        for mech in ("CofactorMech", "AssayMech"):
            page.locator(f'#fleet-nodes a[aria-label^="Open {mech},"]').focus()
            expect(page.locator("#fleet-detail h3")).to_have_text(mech)
            check_layout(page, width)
        cell = page.locator(CELL)
        records = page.locator('#fleet-cell-panel[data-mech="CofactorMech"][data-voc="CHEBI"] ol.reclist a')
        other_cell = page.locator('#fleet-heat button[data-mech="CofactorMech"]:not([data-voc="CHEBI"])').first
        label = cell.get_attribute("aria-label") or ""
        record_count = re.search(r"([\d,]+) matching records", label)
        expected = int(record_count[1].replace(",", "")) if record_count else 0
        if expected == 0:
            raise AssertionError(f"Expected a populated census cell, got {label!r}")
        actions = ["click", "tap", "Enter"] if portable else ["click", "Enter"]
        for action in actions:
            other_cell.press("Enter")
            expect(other_cell).to_have_attribute("aria-pressed", "true")
            expect(cell).to_have_attribute("aria-pressed", "false")
            expect(records).to_have_count(0)
            if portable:
                scroll_to_census_cell(cell)
            if action == "Enter":
                cell.evaluate("button => button.closest('td').previousElementSibling.querySelector('button, a[href]').focus()")
                page.keyboard.press("Tab")
                expect(cell).to_be_focused()
                page.keyboard.press("Enter")
            elif action == "tap":
                cell.tap(timeout=5000)
            else:
                cell.click(timeout=5000)
            expect(cell).to_have_attribute("aria-pressed", "true")
            expect(records).to_have_count(expected, timeout=10000)
            expect(records.first).to_be_visible()
            check_layout(page, width)
            print(f"{width}px: {action} activated {expected} links; cards and page fit", flush=True)
        if errors:
            raise RuntimeError(errors)
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--local-styles", action="store_true",
                        help="replace the directory's inline stylesheet with the checked-out source")
    parser.add_argument("--width", type=int, nargs="+", default=[320, 390, 599, 720, 721, 1440])
    parser.add_argument("--channel", help="installed Chromium channel, e.g. chrome")
    args = parser.parse_args()
    css = None
    if args.local_styles:
        fragment = (ROOT / "_fleet/fleet_fragment.html").read_text()
        style = re.search(r"<style>(.*?)</style>", fragment, re.S)
        assembled = (ROOT / "mechs.md").read_text()
        if not style or assembled.count(style[0]) != 1:
            raise RuntimeError("Directory CSS differs from the assembled mechs.md; regenerate the page")
        css = style[1]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel)
        try:
            for width in args.width:
                check(browser, args.url, width, css)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
