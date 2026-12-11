"""Check #533 and #572 on a rendered Mech directory, 2026-12-10.

Input: a Pages URL (optionally with the local fleet stylesheet). Output: viewport
widths plus the results of real pointer and keyboard activation of a census cell.
"""
import argparse
from pathlib import Path
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
CELL = '#fleet-heat button[data-mech="CofactorMech"][data-voc="CHEBI"]'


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
    assert 0 < end < start and hit, "Census cell is not exposed after horizontal scrolling"


def check(browser, url, width, local_styles):
    portable = width < 600
    page = browser.new_page(viewport={"width": width, "height": 900}, has_touch=portable)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    try:
        response = page.goto(url)
        assert response and response.ok, f"HTTP error at {url}"
        page.locator("#fleet-nodes a").first.wait_for()
        if local_styles:
            css = re.search(r"<style>(.*?)</style>", (ROOT / "_fleet/fleet_fragment.html").read_text(), re.S)[1]
            page.locator("style").evaluate_all("""(styles, css) => {
                const matches = styles.filter(style => style.textContent.includes('.fleet-recent-grid'));
                if (matches.length !== 1) throw Error('Expected a single directory stylesheet');
                matches[0].textContent = css;
            }""", css)
        page.evaluate("document.fonts.ready")
        document_width = page.evaluate("document.documentElement.scrollWidth")
        cards = page.locator(".fleet-recent-card, .mech-card")
        assert cards.count() > 0
        offenders = cards.evaluate_all("""(cards, width) => cards.filter(card => {
            const box = card.getBoundingClientRect();
            return box.left < 0 || box.right > width || [...card.querySelectorAll('a, code, header span')].some(
                item => [...item.getClientRects()].some(rect => rect.left < box.left || rect.right > box.right));
        }).length""", width)
        print(f"{width}px viewport, {document_width}px document, {offenders} cards overflow", flush=True)

        # Retrace the two graph-detail selections before moving to the census.
        for mech in ("CofactorMech", "AssayMech"):
            page.locator(f'#fleet-nodes a[aria-label^="Open {mech},"]').focus()
            assert page.locator("#fleet-detail h3").inner_text() == mech
        cell = page.locator(CELL)
        records = page.locator('#fleet-cell-panel[data-mech="CofactorMech"][data-voc="CHEBI"] ol.reclist a')
        other_cell = page.locator('#fleet-heat button[data-mech="CofactorMech"]:not([data-voc="CHEBI"])').first
        pointer_ok = True
        for action in ([cell.click, cell.tap] if portable else [cell.click]):
            if portable:
                scroll_to_census_cell(cell)
            try:
                action(timeout=5000)
                records.first.wait_for(timeout=5000)
                print(f"{action.__name__} activated {records.count()} record links", flush=True)
            except PlaywrightTimeout as exc:
                pointer_ok = False
                print(str(exc)[-1200:], flush=True)
            other_cell.press("Enter")
            assert cell.get_attribute("aria-pressed") == "false"
        if portable:
            scroll_to_census_cell(cell)
        cell.press("Enter")
        assert cell.get_attribute("aria-pressed") == "true"
        records.first.wait_for(timeout=10000)
        print(f"Keyboard activated {records.count()} record links", flush=True)
        assert not errors, errors
        return document_width == width and not offenders and pointer_ok
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--local-styles", action="store_true",
                        help="replace the directory's inline stylesheet with the checked-out source")
    parser.add_argument("--width", type=int, nargs="+", default=[390, 1440])
    parser.add_argument("--channel", help="installed Chromium channel, e.g. chrome")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel)
        try:
            results = [check(browser, args.url, width, args.local_styles) for width in args.width]
        finally:
            browser.close()
    if not all(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
