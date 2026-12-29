"""2026-12-28. X-Mech hover audit #798 prompted by GapMech. Run from the hub root.

Read public site snapshots and live links. Move a real Chrome pointer to
painted positions. Store observations, not inferred passes, under .temp.
Pass one project to canary, then --all. Use --url to check a specific preview.
"""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

ROOT = "https://culturebotai.github.io"
MAP = re.compile(r"/(?:[^/]*[-_])?(?:u?map|embedding)(?:[-_][^/]*)?(?:\.html|/)$", re.I)
DATA = Path("_fleet/data")
SITES = json.loads((DATA / "site_features.json").read_text())["mechs"]
SITES.update(json.loads((DATA / "project_sites.json").read_text()))
assert set(SITES) == set(json.loads((DATA / "manifest.json").read_text())["mechs"])
SITES["X-Mech"] = {"site": ROOT + "/knowledge-gaps/"}

# Additional routes from the December site inventory, including native
# fallback renderers which need not be linked from the project root.
EXTRA = {
    "AntibioticMech": ["map.html", "chemical-map.html", "sequence-map.html"],
    "CellStructureMech": ["sequence-map.html"],
    "CommunityMech": ["community_umap.html", "sequence_map.html", "sequence_map.html?projection=pca",
                      "text_map.html", "text_map.html?projection=pca"],
    "CultureMech": ["ingredient_umap.html", "umap.html#umap-derived", "umap.html#umap-direct",
                    "umap_graph.html#umap-derived", "umap_graph.html#umap-direct",
                    "text_map.html", "text_map.html?proj=pca"],
    "DUFMech": ["sequence-map.html"],
    "HabitatMech": ["text-map-source/"],
    "MediaIngredientMech": ["ingredient_umap.html"],
    "NaturalProductMech": ["map.html", "chemical-map.html", "sequence-map.html"],
    "PathwayMech": ["sequence-map.html", "native-map.html", "native-sequence-map.html"],
    "ProteinTraitsMech": ["map.html#definitions"],
    "TraitMech": ["sequence-map.html", "umap.html"],
}

# Record canvas point coordinates at paint time. Keep rendering, hit testing
# and event handling entirely in the site's code.
PROBE = """() => {
  const ctx = CanvasRenderingContext2D.prototype;
  const rect = ctx.fillRect;
  ctx.fillRect = function(x,y,w,h) {
    if (w>0 && h>0 && w<=16 && h<=16) {
      const p=this.getTransform().transformPoint({x:x+w/2,y:y+h/2});
      const paints=this.canvas.__painted ||= [];
      if (paints.length<60000) paints.push([p.x,p.y]);
    }
    return rect.call(this,x,y,w,h);
  };
  const orig = ctx.arc;
  ctx.arc = function(x,y,r,...rest) {
    if (r > 0 && r < 30) {
      const p = this.getTransform().transformPoint({x,y});
      const paints = this.canvas.__painted ||= [];
      if (paints.length < 60000) paints.push([p.x,p.y]);
    }
    return orig.call(this,x,y,r,...rest);
  };
}"""

FIND = """() => {
  const els = Array.from(document.querySelectorAll('canvas,svg')).filter(e => {
    const b=e.getBoundingClientRect();
    return b.width>140 && b.height>130;
  });
  const score = e => e.__painted?.length || e.querySelectorAll('circle,path.point').length;
  const plot = els.find(e=>e.id && e.id===location.hash.slice(1)) || els.sort((a,b)=>score(b)-score(a))[0];
  if (!plot) return {};
  plot.scrollIntoView({block:'center',inline:'center',behavior:'instant'});
  const b=plot.getBoundingClientRect();
  const pts = plot.__painted ? plot.__painted.map(([x,y])=>
    [b.x+x*b.width/plot.width,b.y+y*b.height/plot.height]) :
    Array.from(plot.querySelectorAll('circle,path.point'), n=>{
      const r=n.getBoundingClientRect(); return [r.x+r.width/2,r.y+r.height/2];
    });
  const hits=[];
  for(let i=0;i<pts.length && hits.length<5;i++) {
    const [x,y]=pts[(i*97+7)%pts.length];
    if(x<3||x>=innerWidth-3||y<5||y>=innerHeight-3||hits.some(h=>Math.hypot(x-h.x,y-h.y)<16))continue;
    const hit=document.elementFromPoint(x,y);
    if(!hit || !plot.contains(hit)) continue;
    hits.push({x,y,tag:hit.tagName,title:hit.querySelector(':scope > title')?.textContent?.slice(0,100)
      ||hit.getAttribute('title'),label:hit.getAttribute('aria-label')?.slice(0,120)});
  }
  return {plot:plot.tagName+'#'+plot.id,painted:pts.length,hits};
}"""

LABELS = r"""() => Array.from(document.querySelectorAll(
  '[role=tooltip],[data-map-hover],[id*=tip i],[class*=tip i],[id*=hover i],[class*=hover i],'+
  '[id*=preview i],[class*=preview i],[id*=inspect i],[aria-live],output'
)).filter(n=>{
  const b=n.getBoundingClientRect(),s=getComputedStyle(n);
  return b.width && b.height && b.bottom>0 && b.right>0 && b.top<innerHeight && b.left<innerWidth &&
    s.visibility!=='hidden' && Number(s.opacity)>0 && n.textContent.trim();
}).map(n=>[n.id || n.getAttribute('class') || n.tagName, n.textContent.trim().replace(/\s+/g,' ').slice(0,230)])"""

LINKS = """() => [...new Set(Array.from(document.links,n=>n.href))]"""


def observe(page, url, folder, key):
    row = {"url": url}
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)[:160]))
    try:
        response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
        row.update(http=response.status if response else None, final=page.url, title=page.title())
        if "#gap-map-title" in url:
            page.locator("#gap-map-plot circle").first.wait_for(timeout=60000)
        else:
            try:
                page.wait_for_function("""() => Array.from(document.querySelectorAll('canvas,svg'))
                    .some(n=>(n.__painted?.length || n.querySelectorAll('circle,path.point').length)>3)""",
                                       timeout=30000)
            except Exception:
                pass
        params = parse_qs(urlsplit(url).query)
        if ["pca"] in (params.get("projection"), params.get("proj")):
            row["projection"] = page.locator("#projection-select").input_value(timeout=5000)
            if row["projection"] != "pca":
                raise ValueError("The requested PCA view did not load")
        if key.endswith(("-centroids", "-proteins")):
            # #802. The two readers have different defaults and option orders.
            view = key.rsplit("-", 1)[1]
            mode = page.locator("select").filter(has=page.locator("option", has_text="centroids"))
            target = mode.locator("option", has_text=re.compile(view, re.I))
            value = target.evaluate("option => option.value")
            if mode.input_value() != value:
                page.evaluate("document.querySelectorAll('canvas').forEach(n => n.__painted = [])")
                mode.select_option(value=value)
                page.wait_for_function("() => [...document.querySelectorAll('canvas')].some(n=>n.__painted?.length>3)")
            row["projection"] = mode.locator("option:checked").inner_text()
            assert view in row["projection"].lower()
        page.wait_for_timeout(720)
        row["links"] = [a for a in page.evaluate(LINKS) if MAP.search(urlsplit(a).path)]
        row["controls"] = page.locator("select").evaluate_all(
            "ns=>ns.slice(0,14).map(n=>[n.id, Array.from(n.options).slice(0,4).map(o=>o.label.slice(0,45))])")
        row.update(page.evaluate(FIND))
        page.mouse.move(1, 1)
        page.wait_for_timeout(180)
        old = page.evaluate(LABELS)
        row["before"] = old
        for index, hit in enumerate(row.get("hits", [])[:3]):
            page.mouse.move(hit["x"], hit["y"])
            page.wait_for_timeout(380)
            hit["shown"] = [entry for entry in page.evaluate(LABELS) if entry not in old]
            # Triage only. Still inspect the text for a real record name or ID.
            texts = [text for _, text in hit["shown"]]
            hit["preview"] = ("missing" if not texts else "count only"
                              if all(re.match(r"^\d+ nearby points?\b", text) for text in texts)
                              else "inspect text")
            hit["boxes"] = page.evaluate("""() => Array.from(document.querySelectorAll(
                '#tooltip,#tip,[role=tooltip],[data-map-hover]'),n=>{
                const b=n.getBoundingClientRect();
                return [n.id,b.x,b.y,b.width,b.height,getComputedStyle(n).opacity,n.textContent.slice(0,55)];
            })""")
            if index == 0:
                page.screenshot(path=folder / (key + ".png"), timeout=12000)
        if not row.get("hits"):
            row["body"] = page.locator("body").inner_text()[:600]
            page.screenshot(path=folder / (key + ".png"), timeout=12000)
        row["candidates"] = page.evaluate("""() => [...document.querySelectorAll(
            '[role=tooltip],[id*=tip i],[class*=tooltip i],[id*=hover i]')].slice(0,10)
            .map(n => n.outerHTML.slice(0,125))""")
    except Exception as exc:
        row["exception"] = str(exc)[:300]
    row["errors"] = errors[:4]
    return row


def run(browser, name, args):
    from urllib.parse import urljoin
    info = SITES[name]
    base = info["site"]
    prefix = "/" + urlsplit(base).path.split("/")[1] + "/"
    folder = args.output / name
    folder.mkdir(parents=True, exist_ok=True)
    pages = []
    candidates = set()
    if args.url:
        candidates.add(args.url)
    elif name in ("GapMech", "X-Mech"):
        candidates.add(base + "#gap-map-title")
    else:
        landing = browser.new_page()
        try:
            resp = landing.goto(base, wait_until="domcontentloaded", timeout=45000)
            landing.wait_for_timeout(1100)
            links = [a for a in landing.evaluate(LINKS) if a.startswith(ROOT + prefix) and
                     MAP.search(urlsplit(a).path)]
            pages.append({"landing": base, "http": resp.status, "final": landing.url, "links": links,
                          "buttons": landing.locator("button").all_inner_texts()[:20]})
            candidates.update(links)
        except Exception as exc:
            pages.append({"landing": base, "exception": str(exc)[:200]})
        finally:
            landing.close()
        audited = info["features"]["shared_map"]["url"]
        if MAP.search(urlsplit(audited).path):
            candidates.add(audited)
        candidates.update(urljoin(base, path) for path in EXTRA.get(name, []))
        if name == "CultureMech":
            # Both panels are probed explicitly via their anchors.
            for path in ("umap.html", "umap_graph.html"):
                candidates.discard(urljoin(base, path))
    routes = [(str(i), url) for i, url in enumerate(sorted(candidates))]
    if name == 'PathwayMech' and not args.url:
        routes = [(key + suffix, url) for key, url in routes
                  for suffix in (("-centroids", "-proteins") if url.endswith("sequence-map.html") else ("",))]
    for key, url in routes:
        page = browser.new_page(viewport={"width": args.width, "height": 920})
        page.add_init_script(f"({PROBE})()")
        try:
            row = observe(page, url, folder, key)
            row["capture"] = key
            pages.append(row)
            print(name, key, url, row.get("http"), row.get("plot"), row.get("painted"),
                  [h["preview"] for h in row.get("hits", []) if "preview" in h],
                  row.get("exception", "")[:80], flush=True)
        finally:
            page.close()
    (folder / "observations.json").write_text(json.dumps(pages, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--url")
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--output", type=Path, default=Path(".temp/hover"))
    parser.add_argument("--width", type=int, default=1280)
    args = parser.parse_args()
    names = list(SITES) if args.all else args.names
    if not names or (args.url and len(names) != 1):
        parser.error("Supply a site name or --all. A preview URL requires one name.")
    if args.plan:
        for name in names:
            print(name, args.url or SITES[name]["site"])
        return
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        for name in names:
            run(browser, name, args)
        browser.close()


if __name__ == "__main__":
    main()
