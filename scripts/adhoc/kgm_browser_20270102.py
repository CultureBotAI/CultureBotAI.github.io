"""2027-01-02 X-Mech KGM acceptance. Exercise staged Jekyll output or the live site in Chrome."""

import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def hosted(directory):
    if not directory:
        yield "https://culturebotai.github.io"
        return
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(directory))) as http:
        Thread(target=http.serve_forever, daemon=True).start()
        try:
            yield "http://127.0.0.1:" + str(http.server_port)
        finally:
            http.shutdown()


def interact(page, base, name, count):
    route = base + "/mechs/kgm/?mech=" + name
    assert page.goto(route, wait_until="domcontentloaded").ok
    expect(page.locator("#rows button").first).to_be_visible()
    expect(page.locator("#map-lede")).to_contain_text(f"{name} · {count:,} of")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
    canvas = page.locator("#points")
    canvas.scroll_into_view_if_needed()
    page.wait_for_function("document.getElementById('magnification').textContent.length > 0")
    spot = canvas.evaluate("""c=>{
      const {width:w,height:h}=c, a=c.getContext("2d").getImageData(0,0,w,h).data;
      for(let j=0;j<w*h;j++) {
        const x=j%w,y=Math.floor(j/w);
        if(a[j*4+3] && x>25 && x<w-25 && y>60 && y<h-25) return {x,y};
      }
    }""")
    assert spot, name
    canvas.hover(position=spot)
    expect(page.locator("#hover span")).to_be_visible()
    label = page.locator("#hover span").inner_text()
    canvas.click(position=spot)
    expect(page.locator("#details h2")).to_have_text(label)
    expect(page.locator("#details .kgm-nodes")).to_be_visible()
    canvas.focus()
    canvas.press("Home")
    expect(page.locator("#details .kgm-nodes")).to_be_visible()
    term = page.locator("#details .kgm-nodes").inner_text().split(" · ")[0]
    canvas.press("Enter")
    expect(page.locator("#details a")).to_be_focused()
    href = page.locator("#details a").get_attribute("href")
    assert href.startswith(("https://github.com/CultureBotAI/", "https://culturebotai.github.io/")), (
        href
    )
    search = page.locator("#map-query")
    search.fill(term)
    search.press("Enter")
    expect(page.locator("#rows button").first).to_be_visible(timeout=60000)
    search.fill("<script>missing</script>")
    search.press("Enter")
    expect(page.locator("#rows")).to_contain_text("No matches", timeout=60000)
    page.locator("button[type=reset]").click()
    expect(page.locator("#rows button").first).to_be_visible()
    print(name, page.viewport_size["width"], count, term, "OK", flush=True)


def overview(page, base, report):
    page.locator('a[href="/mechs/kgm/"]').click()
    expect(page.locator("#point-count")).to_have_text(f"{report['count']:,} records", timeout=20000)
    expect(page.locator("#coverage tr")).to_have_count(len(report["coverage"]))
    expect(page.locator("#coverage a")).to_have_count(len(report["sources"]) + 1)
    sample = page.locator("#coverage tr").last
    expect(sample).to_have_class("sample")
    expect(sample).to_have_css("border-top-width", "2px")
    expect(page.locator(".kgm-table table")).to_have_css("border-collapse", "collapse")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#catalogue").select_option("AssayMech")
    expect(page).to_have_url(base + "/mechs/kgm/?mech=AssayMech")
    page.locator("#catalogue").select_option("")
    expect(page).to_have_url(base + "/mechs/kgm/")
    if page.viewport_size["width"] == 1360:
        search = page.locator("#map-query")
        search.fill("CHEBI:15377")
        search.press("Enter")
        expect(page.locator("#rows button").first).to_be_visible(timeout=90000)
        page.locator("#rows button").first.click()
        expect(page.locator("#details")).to_contain_text("CHEBI:15377")
    page.locator("#coverage a[href='?mech=EdgeMech']").click()
    n = report["coverage"]["EdgeMech"]["matched"]
    expect(page.locator("#point-count")).to_have_text(f"{n:,} sampled occurrences")
    expect(page.locator("#catalogue")).to_be_hidden()
    expect(page.locator("#key")).to_be_hidden()
    page.locator("button[type=reset]").click()
    expect(page).to_have_url(base + "/mechs/kgm/?mech=EdgeMech")
    expect(page.locator("#point-count")).to_have_text(f"{n:,} sampled occurrences")
    expect(page.locator("#key button")).to_have_count(0)
    page.locator("#catalogues").click()
    expect(page.locator("#point-count")).to_have_text(f"{report['count']:,} records", timeout=20000)
    page.locator("#catalogue").select_option("PathwayMech")
    search = page.locator("#map-query")
    search.fill("gomodel:YeastPathways_YEAST-FAO-PWY")
    search.press("Enter")
    page.locator("#rows button").first.click()
    identifiers = page.get_by_role("region", name="Matched KG-Microbe identifiers")
    expect(identifiers).to_be_visible()
    page.locator("#details a").focus()
    page.keyboard.press("Tab")
    expect(identifiers).to_be_focused()
    assert identifiers.evaluate("e => e.scrollHeight > e.clientHeight")
    identifiers.press("End")
    page.wait_for_function(
        """() => {
        const e = document.querySelector('.kgm-nodes')
        return e.scrollTop > 0 && e.scrollTop + e.clientHeight >= e.scrollHeight - 1
    }""",
        timeout=5000,
    )
    print("Overview", page.viewport_size["width"], "OK", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site", type=Path)
    p.add_argument("--canary", action="store_true")
    args = p.parse_args()
    with hosted(args.site) as base, sync_playwright() as runner:
        browser = runner.chromium.launch(channel="chrome")
        for width in [390] if args.canary else [320, 390, 1360]:
            page = browser.new_page(viewport=dict(width=width, height=900))
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route(
                "**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort()
            )
            report = page.request.get(base + "/assets/kgm-map/index.json").json()
            assert page.goto(base + "/mechs/").ok
            expect(page.locator('a[href="/mechs/kgm/"]')).to_be_visible()
            overview(page, base, report)
            for name, row in report["coverage"].items():
                if row["included"]:
                    interact(page, base, name, row["matched"])
                    if args.canary:
                        break
            if not args.canary:
                page.goto(base + "/mechs/map/")
                expect(page.locator("#rows button").first).to_be_visible()
                page.locator("#projects").click()
                expect(page.locator("#point-count")).to_contain_text("20 project profiles")
                page.goto(base + "/mechs/kgm/?mech=__proto__")
                expect(page.locator("#map-message")).to_contain_text("no map")
                page.route("**/kgm-map/*.bin", lambda r: r.abort())
                page.reload()
                expect(page.locator("#map-message")).to_contain_text("could not load")
            assert not errors, errors
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
