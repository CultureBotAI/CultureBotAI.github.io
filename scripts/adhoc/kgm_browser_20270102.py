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
