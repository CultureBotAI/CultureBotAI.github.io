"""Check rendered X-Mech cards and comparisons for #745, #746 and #785 (2026-12-28).

Input is the built or published /mechs/ URL. Report section order, keyboard
links, sticky-header clearance, and computed light/dark theme contrast. Pass
--screenshots DIR to save phone and desktop views of the section.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from check_mobile_directory import check_layout

PROJECTS = ["GapMech", "ScaleupMech", "EdgeMech", "RNATraitsMech"]


def luminance(color):
    channels = [int(value) / 255 for value in re.fullmatch(
        r"rgb\((\d+), (\d+), (\d+)\)", color
    ).groups()]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(foreground, background):
    darker, lighter = sorted((luminance(foreground), luminance(background)))
    return (lighter + 0.05) / (darker + 0.05)


def check_theme(cards):
    swatches = cards.evaluate_all("""cards => cards.map(card => {
        const heading = getComputedStyle(card.querySelector('h3'));
        const link = getComputedStyle(card.querySelector('a.primary'));
        return [getComputedStyle(card, '::before').backgroundColor, heading.color,
                getComputedStyle(card).backgroundColor, link.color, link.backgroundColor];
    })""")
    assert len({row[0] for row in swatches}) == len(swatches), "duplicate accent stripe"
    ratios = [contrast(ink, surface) for _, ink, surface, _, _ in swatches[:len(PROJECTS)]]
    ratios += [contrast(label, fill) for _, _, _, label, fill in swatches[:len(PROJECTS)]]
    assert min(ratios) >= 4.5, f"new card title or primary link contrast {min(ratios):.2f}"
    return min(ratios)


def check_bookmark(page, anchor):
    heading = page.locator(anchor)
    expect(heading).to_be_in_viewport()
    page.wait_for_function("""selector => {
        const top = document.querySelector(selector).getBoundingClientRect().top;
        return top >= document.querySelector('.site-header').getBoundingClientRect().bottom - 1
            && top < innerHeight;
    }""", arg=anchor, timeout=5000)


def check_directory(page, cards, names):
    accents = cards.evaluate_all("""cards => Object.fromEntries(cards.map(card =>
        [card.querySelector('h3').textContent, getComputedStyle(card, '::before').backgroundColor]))""")
    tiles = page.locator("#projects li")
    samples = tiles.evaluate_all("""tiles => {
        // Chrome serializes color-mix in an explicit color space. Sample in sRGB.
        const ctx = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
        function rgb(value) {
            ctx.fillStyle = value;
            ctx.fillRect(0, 0, 1, 1);
            return 'rgb(' + [...ctx.getImageData(0, 0, 1, 1).data].slice(0, 3).join(', ') + ')';
        }
        return tiles.map(tile => {
            const link = tile.querySelector('a'), style = getComputedStyle(tile);
            const box = tile.getBoundingClientRect();
            return [link.textContent, style.borderInlineStartColor, rgb(style.backgroundColor),
                    getComputedStyle(link).color, getComputedStyle(tile.querySelector('span')).color,
                    box.height, tile.scrollWidth - tile.clientWidth];
        });
    }""")
    assert [row[0] for row in samples] == sorted(names, key=str.casefold), samples
    ratios = []
    for name, accent, fill, title, caption, height, overflow in samples:
        assert accents[name] == accent and height >= 44 and overflow <= 1, name
        ratios.extend((contrast(title, fill), contrast(caption, fill)))
    assert min(ratios) >= 4.5, min(ratios)
    for table in (".fleet-site", ".fleet-caps"):
        rows = page.locator(f"{table} tbody th").all_text_contents()
        assert sorted(rows) == sorted(names), rows
    # Compare the build or deployment with the intended checkout, so stale
    # HTML cannot pass by reporting internally consistent old counts.
    manifest = json.loads((Path(__file__).resolve().parents[2] / "_fleet/data/manifest.json").read_text())
    members = manifest["mechs"]
    counter = page.locator(".fleet-stats > div").filter(has_text="public CLAW members").locator("b")
    expect(counter).to_have_text(str(len(members)))
    marks = page.locator(".fleet-caps tbody tr").evaluate_all("""rows => Object.fromEntries(
        rows.map(row => [row.querySelector('th').textContent,
                         [...row.querySelectorAll('td i')].map(icon => icon.className)]))""")
    classes = {"enabled": "e", "disabled": "d", "not_applicable": "n"}
    for i, name in enumerate(names):
        if name in members:
            expected = Counter(classes[c["status"]] for c in members[name]["capabilities"].values())
        else:
            expected = Counter({"u": len(manifest["capability_catalogue"])})
        assert Counter(marks[name]) == expected, name
        article = (page.locator('[data-infrastructure="EdgeMech"]') if name == "EdgeMech" else cards.nth(i))
        expect(article.locator(".badge").filter(has_text=re.compile("^in fleet manifest$"))).to_have_count(
            int(name in members))
    expect(page.locator(".fleet-site .outside-audit tr")).to_have_count(0)
    judgements = page.locator(".fleet-site tbody tr").evaluate_all(
        "rows => rows.map(row => row.querySelectorAll('td i[title]').length)")
    assert judgements == [28] * len(names), judgements
    expect(page.locator("#fleet-nodes a")).to_have_count(16)
    expect(page.locator(".fleet-recent-card")).to_have_count(16)
    return min(ratios)


def check(page, url, width, theme, screenshots):
    page.goto(url, wait_until="domcontentloaded")
    page.evaluate("document.fonts.ready")
    cards = page.locator(".mech-cards > article")
    names = cards.locator("h3").all_text_contents()
    assert len(names) == len(set(names)) == 20, names
    assert names[:len(PROJECTS)] == PROJECTS, names[:len(PROJECTS)]
    sections = ["#projects", ".fleet-stats", ".fleet-section-nav", "#shared-vocabulary",
                "#fleet-graph", "#project-cards", ".mech-cards", "#recent-additions"]
    tops = [page.locator(selector).bounding_box()["y"] for selector in sections]
    assert all(a < b for a, b in zip(tops, tops[1:])), list(zip(sections, tops))
    check_layout(page, width)
    tile_ratio = check_directory(page, cards, names)
    if screenshots:
        page.screenshot(path=screenshots / f"overview-{width}-{theme}.png")
        page.locator("#projects").screenshot(path=screenshots / f"directory-{width}-{theme}.png")
    tiles = page.locator("#projects li")
    tiles.first.locator("a").focus()
    for tile in tiles.all():
        expect(tile.locator("a")).to_be_focused()
        tile.evaluate("tile => tile.scrollIntoView({block: 'center', behavior: 'instant'})")
        assert tile.evaluate("""tile => {
            const box = tile.getBoundingClientRect();
            return tile.querySelector('a').contains(document.elementFromPoint(box.right - 12, box.bottom - 10));
        }"""), tile.text_content()
        page.keyboard.press("Tab")
    section_link = page.locator('.fleet-section-nav a[href="#project-cards"]')
    expect(section_link).to_be_visible()
    section_link.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"#project-cards$"))
    check_bookmark(page, "#project-cards")
    ratio = check_theme(cards)
    if screenshots:
        page.screenshot(path=screenshots / f"cards-{width}-{theme}.png")
    for card in cards.all()[:len(PROJECTS)]:
        expect(card.locator('[data-show], a[href="#fleet-graph"], .num')).to_have_count(0)
        expect(card.locator("a.primary[href]")).to_have_count(1)
        for link in card.get_by_role("link").all():
            page.keyboard.press("Tab")
            expect(link).to_be_focused()
    page.goto(f"{url}#the-sixteen-mechs", wait_until="domcontentloaded")
    check_bookmark(page, "#the-sixteen-mechs")
    expect(page.locator("#the-sixteen-mechs h3")).to_have_text(names[len(PROJECTS)])
    card_link = page.locator('.mech-card[data-mech="PathwayMech"] [data-show]')
    card_link.focus()
    page.keyboard.press("Enter")
    check_bookmark(page, "#fleet-graph")
    expect(page.locator("#fleet-detail h3")).to_have_text("PathwayMech")
    print(f"{width}px {theme}: {len(names)} tiles, cards and rows per table. Both bookmarks and keyboard links passed. "
          f"Minimum directory contrast {tile_ratio:.2f}:1. "
          f"Lowest new-card title or primary-link contrast {ratio:.2f}:1.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--channel", help="Installed Chromium channel, e.g. chrome")
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--width", type=int, nargs="+", default=[320, 390, 768, 1280])
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel)
        for width in args.width:
            height = 800 if width < 768 else 900
            for theme in ("light", "dark"):
                page = browser.new_page(viewport={"width": width, "height": height},
                                        color_scheme=theme, reduced_motion="reduce")
                try:
                    check(page, args.url.split("#")[0], width, theme, args.screenshots)
                finally:
                    page.close()
        browser.close()


if __name__ == "__main__":
    main()
