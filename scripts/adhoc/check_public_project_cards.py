"""Check the rendered X-Mech project cards for PR #715 (2026-12-15).

Input is the built or published /mechs/ URL. Report section order, keyboard
links, sticky-header clearance, and computed light/dark theme contrast. Pass
--screenshots DIR to save phone and desktop views of the section.
"""
import argparse
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from check_mobile_directory import check_layout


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
    ratios = [contrast(ink, surface) for _, ink, surface, _, _ in swatches[:3]]
    ratios += [contrast(label, fill) for _, _, _, label, fill in swatches[:3]]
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


def check(page, url, width, theme, screenshots):
    page.goto(url, wait_until="domcontentloaded")
    page.evaluate("document.fonts.ready")
    cards = page.locator(".mech-cards > article")
    names = cards.locator("h3").all_text_contents()
    assert len(names) == len(set(names)) == 19, names
    assert names[:3] == ["GapMech", "ScaleupMech", "EdgeMech"], names[:3]
    sections = [".fleet-stats", ".fleet-section-nav", "#project-cards",
                ".mech-cards", "#shared-vocabulary", "#fleet-graph"]
    tops = [page.locator(selector).bounding_box()["y"] for selector in sections]
    assert all(a < b for a, b in zip(tops, tops[1:])), list(zip(sections, tops))
    check_layout(page, width)
    section_link = page.locator('.fleet-section-nav a[href="#project-cards"]')
    expect(section_link).to_be_visible()
    section_link.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"#project-cards$"))
    check_bookmark(page, "#project-cards")
    ratio = check_theme(cards)
    if screenshots:
        page.screenshot(path=screenshots / f"cards-{width}-{theme}.png")
    for card in cards.all()[:3]:
        expect(card.locator('[data-show], a[href="#fleet-graph"], .num')).to_have_count(0)
        expect(card.locator("a.primary[href]")).to_have_count(1)
        for link in card.get_by_role("link").all():
            page.keyboard.press("Tab")
            expect(link).to_be_focused()
    page.goto(f"{url}#the-sixteen-mechs", wait_until="domcontentloaded")
    check_bookmark(page, "#the-sixteen-mechs")
    expect(page.locator("#the-sixteen-mechs h3")).to_have_text(names[3])
    print(f"{width}px {theme}: 19 colored cards, both bookmarks and keyboard links passed. "
          f"Lowest new-card title or primary-link contrast {ratio:.2f}:1.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--channel", help="Installed Chromium channel, e.g. chrome")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel)
        for width, height in ((320, 800), (1280, 900)):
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
