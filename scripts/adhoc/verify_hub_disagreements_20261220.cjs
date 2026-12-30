// X-Mech refresh, 2026-12-20. Recheck disputed responsive, search, and
// load-error observations on deployed pages. Pass --plan or one target
// name. Writes a browser receipt under the dated feature review.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require("playwright");
const edition = process.env.XMECH_AUDIT_EDITION || "20261220";
assert.match(edition, /^\d{8}$/);
const root = path.resolve(__dirname, "../../_fleet/reviews/site-features-" + edition);
const urls = {
  DiagramProtein: "proteintraitsmech/browse.html#record=MCSA%3A1",
  DiagramTrait: "TraitMech/pages/traits/metabolism/aerobic_respiration.html",
  DiagramWood: "TraitMech/pages/traits/metabolism/wood_ljungdahl_pathway.html",
  DiagramMetaCyc: "PathwayMech/pages/records/MetaCyc_PWY-6543.html",
  DiagramGO: "PathwayMech/pages/records/GO_0036040.html",
  DiagramCommunity: "CommunityMech/communities/Yogurt_TwoSpecies_Starter_Culture.html",
  AIMech: "AIMech/pages/aio/TrainingStrategy.html",
  NaturalProductMech: "NaturalProductMech/pages/alkaloids/dehydrohistidyltryptophanyldiketopiperazine.html",
  NaturalProductShort: "NaturalProductMech/pages/alkaloids/anisomycin.html",
  ProteinTraitsMech: "proteintraitsmech/browse.html",
  AntibioticMech: "AntibioticMech/pages/browse.html",
  TaxonMech: "TaxonMech/pages/browse.html",
  HabitatMech: "HabitatMech/pages/habitats/aquatic-macrophyte-associated-environment-habitatmech-bacdive-38260eea00.html",
  HabitatSearch: "HabitatMech/pages/browse.html?q=water",
  HabitatBrowseFailure: "HabitatMech/pages/browse.html?q=water",
  HabitatTypedFailure: "HabitatMech/pages/browse.html",
  HabitatCategoryFailure: "HabitatMech/pages/category/host-associated.html?q=water",
};

async function inspect(name) {
  const url = "https://culturebotai.github.io/" + urls[name];
  const browser = await chromium.launch({channel: "chrome"});
  const report = {url, checked: new Date().toISOString(), blocked: []};
  try {
    const page = await browser.newPage({viewport: {width: 390, height: 844}});
    page.setDefaultTimeout(90000);
    if (name.endsWith("Failure")) {
      await page.route("**/category/*.json*", route => {
        report.blocked.push(route.request().url());
        return route.abort();
      });
    }
    const response = await page.goto(url, {waitUntil: "domcontentloaded", timeout: 60000});
    assert.equal(response.status(), 200);
    report.modified = response.headers()["last-modified"];
    assert.ok(report.modified);
    await page.evaluate(() => document.fonts.ready);
    if (name.startsWith("Diagram")) {
      await page.waitForFunction(() => document.querySelector("svg [marker-end],svg .edgePath"));
      await page.waitForTimeout(1000);
      report.graphs = await page.evaluate(() => [...document.querySelectorAll("svg")]
        .filter(g => g.querySelector("[marker-end],.edgePath"))
        .map(g => ({
          width: g.getBoundingClientRect().width,
          markers: g.querySelectorAll("marker").length,
          paths: g.querySelectorAll("path[marker-end],line[marker-end],polyline[marker-end]").length,
          groups: g.querySelectorAll("g.edgePath").length,
          sample: [...g.querySelectorAll("[marker-end],.edgePath")].slice(0,2)
            .map(e => [e.tagName, e.getAttribute("class"), e.getAttribute("marker-end")])
        })));
      assert.ok(report.graphs.some(g => g.width > 0 && (g.paths || g.groups)));
    } else if (name === "TaxonMech") {
      const active = page.locator("#taxon-dynamic-pages");
      const domain = page.locator("#taxon-domain-filter");
      await active.waitFor({state:"visible"});
      await domain.selectOption("BACTERIA");
      await page.waitForTimeout(400);
      report.selection = {url:page.url(), domain:await domain.inputValue()};
      const linked = await browser.newPage({viewport:{width:390,height:844}});
      await linked.goto(page.url(),{waitUntil:"domcontentloaded",timeout:90000});
      await linked.locator("#taxon-dynamic-pages").waitFor({state:"visible",timeout:90000});
      report.restored = await linked.locator("#taxon-domain-filter").inputValue();
      await linked.close();
    } else if (name === "ProteinTraitsMech") {
      const button = page.locator('.facet-group[data-key="cat"] .facet-head');
      await button.waitFor({state:"visible"});
      report.closedWidth = await page.evaluate(()=>document.documentElement.scrollWidth);
      await button.press("Enter");
      await page.waitForTimeout(750);
      report.expanded = await button.getAttribute("aria-expanded");
    } else if (name === "AntibioticMech") {
      await page.locator("#q").fill("antibiotic");
      await page.waitForFunction(()=>document.body.innerText.includes("553 of"));
      report.summary = (await page.locator("body").innerText()).split("\n")
        .filter(line=>line.includes("553 of")).slice(0,1);
      report.showMore = await page.locator("#content-more").isVisible();
      report.count = await page.locator(".mech-content-strip:visible,.content-vector:visible").count();
      assert.ok(report.count > 0);
    } else if (name.endsWith("Failure")) {
      if (name === "HabitatTypedFailure") {
        await page.locator("#browse-q").fill("marine sediment");
        await page.waitForTimeout(1800);
        report.announcements = await page.locator("[role=status],[aria-live=polite]").allInnerTexts();
      }
      await page.waitForFunction(() => /unavailable|failed to load|0 matching/i.test(document.body.innerText));
      await page.waitForTimeout(600);
      assert.ok(report.blocked.length);
      report.warning = (await page.locator("body").innerText()).split("\n")
        .filter(line => /unavailable|try again|retry|failed to load|0 matching/i.test(line)).slice(0, 4);
    } else if (name === "HabitatSearch") {
      const next = page.locator("#global-more");
      await next.waitFor({state: "visible"});
      const entries = page.locator("#global-hits tbody tr");
      report.visible = [await entries.count()];
      while (await next.isVisible()) {
        assert.ok(report.visible.length < 25);
        const prior = await entries.count();
        await next.click();
        await page.waitForFunction(n => document.querySelectorAll("#global-hits tbody tr").length > n, prior);
        report.visible.push(await entries.count());
      }
      const last = entries.last().locator("a").first();
      report.destination = await last.evaluate(a => a.href);
      report.destinationStatus = (await page.request.get(report.destination)).status();
      assert.equal(report.destinationStatus, 200);
    }
    report.widths = await page.evaluate(() => {
      const viewport = document.documentElement.clientWidth;
      const scroll = document.documentElement.scrollWidth;
      const outliers = [...document.querySelectorAll("main *")].filter(e => {
        if (e.getBoundingClientRect().right <= viewport + 1) return false;
        for (let a = e.parentElement; a; a = a.parentElement)
          if (getComputedStyle(a).overflowX !== "visible") return false;
        return true;
      }).slice(0, 4).map(e => [e.tagName, e.className.toString().slice(0, 60),
                            Math.round(e.getBoundingClientRect().right)]);
      return {viewport, scroll, outliers};
    });
    assert.equal(report.widths.viewport,390);
    const dest = path.join(root, "verify-" + name + ".json");
    fs.writeFileSync(dest, JSON.stringify(report, null, 2) + "\n");
    assert.deepEqual(JSON.parse(fs.readFileSync(dest)), report);
    console.log(name, report.widths.scroll, report.warning || report.visible || report.widths.outliers);
  } finally {
    await browser.close();
  }
}

const names = process.argv.slice(2);
if (names[0] === "--plan") console.log(Object.keys(urls));
else (async () => {
  assert.ok(names.length && names.every(n => Object.hasOwn(urls, n)));
  for (const name of names) await inspect(name);
})().catch(error => {console.error(error); process.exitCode = 1;});
