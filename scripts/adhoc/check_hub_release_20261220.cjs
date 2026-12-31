// December 20, 2026 X-Mech refresh. Test the live baseline, a Jekyll CI
// artifact plus local fleet assets, or the released site. Print JSON checks
// for each supplied width. Usage: --baseline|--preview DIR|--live 390 ...
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {execFileSync} = require("node:child_process");
const {chromium} = require("playwright");
const root = path.resolve(__dirname, "../..");
const origin = "https://culturebotai.github.io";
const args = process.argv.slice(2);
const mode = args.shift();
assert.ok(["--plan","--preview","--live","--baseline"].includes(mode));
const preview = mode === "--preview" ? path.resolve(args.shift()) : null;
const base = process.env.XMECH_BASE || "d1abbeefd8cf959d15094068502bf90687854a7c";
const bytes = file => mode === "--baseline" ?
  execFileSync("git", ["show",base + ":" + file], {cwd:root,maxBuffer:8*1024*1024}) :
  fs.readFileSync(path.join(root,file));
const data = stem => JSON.parse(bytes("_fleet/data/" + stem + ".json"));
const sites = data("site_features");
const projects = Object.keys({...sites.mechs, ...data("project_sites")}).sort();
const members = Object.keys(data("manifest").mechs).length;
const stats = data("mech_stats");
const graph = data("fleet_data");
const recent = data("recent_terms");
const sample = "assets/fleet/cells/AssayMech--METPO.json";
const edge = "assets/fleet/edges/TraitMech--AssayMech.json";
const expectLinks = JSON.parse(bytes(sample)).records.length;

async function check(browser,width) {
  const page = await browser.newPage({viewport:{width,height:900}});
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  if (preview) {
    await page.route(origin + "/**", route => {
      const url = new URL(route.request().url());
      const file = url.pathname === "/mechs/" ? "/mechs/index.html" : url.pathname;
      if (/^\/assets\/fleet\/(edges|cells)\/[\w.-]+\.json$/.test(file))
        return route.fulfill({path:path.join(root,file)});
      if (["/mechs/index.html","/assets/main.css","/assets/custom.css"].includes(file))
        return route.fulfill({path:path.join(preview,file)});
      return route.continue();
    });
  }
  const response = await page.goto(origin+"/mechs/",{waitUntil:"domcontentloaded",timeout:90000});
  assert.equal(response.status(),200);
  await page.locator("#fleet-heat tbody button").first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  const summary = await page.evaluate(() => {
    const all = sel => [...document.querySelectorAll(sel)];
    const numbers = sel => all(sel).map(el => Number(el.textContent.replaceAll(",","")));
    const figures = numbers(".mech-card[data-mech] .num b");
    const rows = all("table.fleet-site tbody tr");
    const anchorNames = ["projects","website-features","recent-additions","mech-repository-support-matrix"];
    return {
      width:document.documentElement.scrollWidth,
      stats:numbers(".fleet-stats b"),
      directory:all("#projects li a").length,
      names:all("#projects li a").map(a=>a.textContent.trim()).sort(),
      cards:all("article.mech-card").length,
      total:figures.reduce((a,b)=>a+b,0),
      recent:all(".fleet-recent-card li a").map(el => el.getAttribute("href")),
      top:all(".fleet-recent-suite li a").map(el => el.getAttribute("href")),
      rows:rows.length, judgments:all("table.fleet-site tbody td [role=img]").length,
      anchors:anchorNames.filter(id => !document.getElementById(id)),
      cells:all("#fleet-heat tbody tr").length,
      trees:all('a[href="/mechs/trees/"]').length,
      chords:all("path.edge.vocab").length
    };
  });
  const {recent:links,top,...view} = summary;
  console.log(JSON.stringify({width,mode,view,links:links.length,top:top.length}));
  assert.equal(view.width,width);
  assert.deepEqual(view.names,projects);
  assert.equal(view.directory,projects.length);
  assert.equal(view.cards,projects.length);
  assert.equal(view.rows,projects.length);
  assert.equal(view.judgments,projects.length*Object.keys(sites.catalogue).length);
  assert.deepEqual(view.anchors,[]);
  assert.deepEqual(view.stats,[projects.length,members,graph.order.length,view.total,graph.voc.length,stats.merged_prs_total]);
  assert.ok(view.total > 1000000 && view.trees > 0 && view.chords > 0);
  assert.equal(view.cells,graph.order.length+Object.keys(graph.comparisons).length);
  assert.deepEqual(links.sort(),recent.mechs.flatMap(m => m.records.map(r => r.url)).sort());
  assert.deepEqual(top,recent.latest_across_suite.map(r => r.url));
  if (graph.order.includes("RNATraitsMech")) {
    assert.deepEqual(await page.locator("[data-admission]").evaluateAll(rows=>rows.map(r=>r.dataset.admission).sort()),projects);
    assert.deepEqual(await page.locator("[data-update-mech]").evaluateAll(rows=>rows.map(r=>r.dataset.updateMech)),recent.latest_updates.map(r=>r.mech));
    assert.deepEqual(await page.locator("#repository-activity [data-repo]").evaluateAll(rows=>rows.map(r=>r.dataset.repo).sort()),
      stats.mechs.concat(stats.additional_repositories).map(r=>r.repo).sort());
    assert.equal(await page.locator("#edge-relationships li").count(),4);
    for (const name of ["RNATraitsMech","CofactorMech"]) {
      const card = page.locator('article[data-mech="'+name+'"] .num b');
      const inventory = stats.mechs.find(row=>row.mech===name);
      assert.equal(await card.innerText(),inventory.records.toLocaleString("en-US"),name);
    }
    await page.locator('article[data-mech="RNATraitsMech"] [data-show]').press("Enter");
    assert.match(await page.locator("#fleet-detail").innerText(),/ProteinTraitsMech → RNATraitsMech/);
    await page.locator('article[data-mech="TaxonMech"] [data-show]').press("Enter");
    assert.match(await page.locator("#fleet-detail").innerText(),/EdgeMech comparison/);
    const census = data("prefix_census").RNATraitsMech.prefixes;
    const prefixes = Object.keys(census).sort();
    assert.ok(prefixes.length>0,"Expected RNA vocabulary cells in the census");
    assert.deepEqual(graph.voc.filter(v=>graph.heat.RNATraitsMech[v]>0).sort(),prefixes);
    for (const prefix of prefixes) {
      assert.equal(graph.heat.RNATraitsMech[prefix],census[prefix],prefix);
      const file = "assets/fleet/cells/RNATraitsMech--"+prefix+".json";
      const [response] = await Promise.all([
        page.waitForResponse(res => new URL(res.url()).pathname === "/" + file),
        page.locator('#fleet-heat button[data-mech="RNATraitsMech"][data-voc="'+prefix+'"]').press("Enter")
      ]);
      assert.ok(bytes(file).equals(await response.body()),file);
      const records = page.locator("#fleet-cell-panel .reclist a");
      const cell = JSON.parse(bytes(file));
      const expected = cell.records.map(ref => ref[2] || cell.base + ref[0]);
      await page.waitForFunction(({n,prefix}) =>
        document.querySelector("#fleet-cell-panel h3")?.textContent.includes(prefix) &&
        document.querySelectorAll("#fleet-cell-panel .reclist a").length === n,
        {n:expected.length,prefix});
      assert.deepEqual(await records.evaluateAll(links=>links.map(a=>a.href)), expected);
    }
    await page.locator("#repository-activity summary").press("Enter");
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
  }
  const vocab = page.locator('button[data-layer="vocab"]');
  if (await vocab.getAttribute("aria-pressed") !== "true") await vocab.click();
  for (const [file,trigger,loaded] of [
    [edge,'path.edge.vocab[aria-label^="TraitMech and AssayMech:"]',"#fleet-termbox ol li"],
    [sample,'#fleet-heat button[data-mech="AssayMech"][data-voc="METPO"]',"#fleet-cell-panel .reclist a"]
  ]) {
    const [result] = await Promise.all([
      page.waitForResponse(res => new URL(res.url()).pathname === "/" + file),
      page.locator(trigger).first().press("Enter")
    ]);
    assert.equal(result.status(),200,file);
    assert.ok(bytes(file).equals(await result.body()),file);
    await page.locator(loaded).first().waitFor();
    if (file === sample) assert.equal(await page.locator(loaded).count(),expectLinks);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
  }
  assert.deepEqual(errors,[]);
  console.log("Verified",width,expectLinks,"assay links and overlap data");
  await page.close();
}

(async()=>{
  if (mode === "--plan") return console.log({sample,edge,expectLinks,criteria:Object.keys(sites.catalogue).length});
  const widths = args.map(Number);
  assert.ok(widths.length && widths.every(n=>n>=320 && n<=2000));
  const browser = await chromium.launch({channel:"chrome"});
  try {
    for (const width of widths) await check(browser,width);
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
