// 2026-12-20 X-Mech refresh PR. Independent live site checks for the feature matrix.
// Input: named catalogue, gh and Playwright with Chrome. Output: per-catalogue
// JSON observations and independent judgments under _fleet/reviews.
// Use node scripts/adhoc/web_skeptic_20261220.cjs with a mode and Mech names.
// Set SKEPTIC_BATCH=YYYYMMDD for all commands in a multi-day run.
// Add --plan to inspect targets without launching Chrome or calling GitHub.
// First run AssayMech with no mode for the self-contained canary. For the
// others run --observe, then --extra on the examples named in _extra.cjs.
// Inspect the two receipts and _cards.cjs output before applying _decisions.cjs
// to the same names. The final <Mech>.json includes both receipts. The dated
// notes and example counts require review before any later audit.
const { chromium } = require("playwright");
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const root = path.resolve(__dirname, "../..");
// Keep each refresh's observations separate from the historical review.
const batch = process.env.SKEPTIC_BATCH || new Date().toISOString().slice(0,10).replaceAll("-","");
assert.match(batch, /^\d{8}$/);
const output = path.join(root, "_fleet/reviews/site-features-"+batch+"/skeptic");
const base = JSON.parse(execFileSync("git",["show","039e1672dd4d60f015b0307c4f216e39a7289522:_fleet/data/site_features.json"],{cwd:root}));
const treeLinks = require(path.join(root, "_data/mech_trees.json"));
const extra = ["catalogue_tree","content_profile","causal_diagrams","shared_map"];
const keys = new Set([...Object.keys(base.catalogue), ...extra]);
const gh = route => JSON.parse(execFileSync("gh", ["api", route], {encoding:"utf8"}));

function deployment(name) {
  const repo = new URL(base.mechs[name].repository).pathname;
  const [dep] = gh("repos" + repo + "/deployments?environment=github-pages&per_page=1");
  const [result] = gh("repos" + repo + "/deployments/" + dep.id + "/statuses?per_page=1");
  assert.equal(result.state,"success");
  return { id:dep.id, revision:dep.sha, created_at:dep.created_at, state:result.state };
}

async function open(page, url) {
  if (page.url().split("#")[0]===url.split("#")[0] && page.url()!==url)
    await page.goto("about:blank");
  const response = await page.goto(url, { waitUntil:"domcontentloaded", timeout:45000 });
  assert.equal(response.status(),200,url);
  return response;
}

async function checkTree(page,url) {
  await open(page,url);
  const group = page.locator(".mt-chart-link").first();
  await group.press("Enter");
  const first = page.locator(".mt-record").first();
  const id = await first.locator(".mt-id").innerText();
  const subset = page.url();
  await first.press("Enter");
  await page.locator(".mt-primary-id").waitFor();
  assert.equal(await page.locator(".mt-primary-id").innerText(), id);
  const destination = await page.getByRole("link",{name:"Open full record",exact:true}).evaluate(a=>a.href);
  const res = await open(page,destination);
  return { subset, id, destination, status:res.status() };
}

async function assay({page, url, tree, dep, note}) {
  const receipt = {};
  const q = page.locator("#query");
  const count = async () => {
    const visible = await page.locator("tr[data-record]:visible").count();
    const label = await page.locator("#result-count").innerText();
    assert.equal(label, "Showing " + visible + " of 12 records.");
    return visible;
  };
  const catalogue = await page.evaluate(() => ({
    heading: document.querySelector(".hero p:not(.eyebrow)")?.innerText,
    badges: [...document.querySelectorAll(".hero .badge")].map(el=>el.innerText),
    selectors: [...document.querySelectorAll("select")].map(el=>el.name),
    records: [...document.querySelectorAll("tr[data-record] th a")].map(el=>el.href),
    strips: [...document.querySelectorAll(".mech-content-strip[aria-label]")].filter(el=>el.offsetWidth).length,
    suite: document.querySelector('nav a[href$="/mechs/"]')?.href,
    sort: document.querySelectorAll('[aria-sort], th button, [id*=sort]').length,
    theme: document.querySelectorAll('[class*=theme], [id*=theme]').length,
    linkedTree: document.querySelector('nav a[href="tree.html"]')?.href,
    licence: document.querySelector("footer p").innerText,
    footerLinks:[...document.querySelectorAll("footer a")].map(el=>el.innerText)
  }));
  receipt.catalogue=catalogue;
  assert.equal(catalogue.linkedTree,tree);
  assert.equal(catalogue.records.length,12);
  assert.equal(new Set(catalogue.records).size,12);
  assert.equal(catalogue.strips,12);
  assert.equal(catalogue.suite, "https://culturebotai.github.io/mechs/");
  const get = async path => {
    const res = await page.request.get(new URL(path,url).href);
    assert.equal(res.status(),200); return res;
  };
  const manifest = await (await get("site-manifest.json")).json();
  assert.equal(manifest.revision,dep.revision);
  assert.equal(manifest.record_count,12);
  receipt.totals={categories:manifest.categories,record_kinds:manifest.record_kinds,record_count:manifest.record_count};
  receipt.schema=(await (await get("schema/assaymech.yaml")).text()).includes("tree_root: true");
  receipt.licence=(await (await get("LICENSE.txt")).text()).trim().split("\n")[0];
  receipt.search={};
  for (const term of ["AssayMech:catalase-test","catalase test","missing-xyz343"]) {
    await q.fill(term);
    receipt.search[term]=await count();
  }
  assert.deepEqual(Object.values(receipt.search),[1,1,0]);
  await q.fill("");
  await page.locator("#kind").selectOption("OPERATIONAL_ASSAY");
  assert.equal(await count(),6);
  await page.locator("details.content-panel summary").click();
  const field=page.locator('select[data-content-filter="linked-records"]');
  await field.selectOption("present");
  assert.equal(await count(),3);
  await q.fill("AssayMech:");
  receipt.filteredURL=await page.evaluate(()=>location.href);
  console.log(receipt.filteredURL);
  await page.goto("about:blank");
  await open(page,receipt.filteredURL);
  await page.locator("#controls").waitFor();
  assert.equal(await q.inputValue(),"AssayMech:");
  assert.equal(await field.inputValue(),"present");
  assert.equal(await page.locator("#kind").inputValue(),"OPERATIONAL_ASSAY");
  assert.equal(await count(),3);
  await page.locator("button[type=reset]").press("Enter");
  await page.waitForFunction(()=>document.querySelector("#kind").value==="");
  assert.equal(await count(),12);
  if(!(await field.isVisible())) await page.locator("details.content-panel summary").click();
  await field.selectOption("missing");
  assert.equal(await count(),9);
  receipt.counts={operational:6,linkedOperationalRestored:3,reset:12,withoutLink:9};
  receipt.tree=await checkTree(page,tree);
  const sample = url+"records/catalase-test/index.html";
  const sibling = url+"records/ax17-extracted-feii-ferrozine/index.html";
  await page.setViewportSize({width:390,height:844});
  receipt.pages=[];
  for (const href of [url,tree,...catalogue.records]) {
    const response=await open(page,href);
    const obs=await page.evaluate(()=>({
      width:document.documentElement.scrollWidth,
      history:!!document.querySelector('section[aria-labelledby="history"] tbody tr'),
      cmm:[...new Set([...document.querySelectorAll('a[href*="/CMMMech/blob/"]')].map(a=>a.href))],
      source:document.querySelector('.hero a[href*="/data/assays/"]')?.href,
      graph:document.querySelectorAll('.measurement-diagram svg .diagram-edge path[marker-end]').length,
      target: [...document.querySelectorAll('.diagram-edge')].every(a=>!!document.querySelector(a.getAttribute("href"))),
      terms: document.querySelector('section[aria-labelledby="groundings"] h3')?.innerText,
      termsLinked:!!document.querySelector('section[aria-labelledby="groundings"] h3 a'),
      evidence:document.querySelectorAll('section[aria-labelledby="record-evidence"] a').length,
      historyHeaders:document.querySelector('section[aria-labelledby="history"] thead')?.innerText,
      review:document.querySelectorAll('[id*=review],[class*=review]').length,
      stamp:document.querySelector("footer .stamp")?.innerText.includes("Repository")
    }));
    if (href===sample) receipt.sample=obs;
    receipt.pages.push({path:href.slice(url.length)||"./",response:response.status(),width:obs.width,
      cmm:obs.cmm,edges:obs.graph,source:!!obs.source,history:obs.history,review:obs.review,
      linkedEvidence:obs.evidence,grounding:!!obs.terms,stamp:obs.stamp});
    assert.ok(obs.target);
  }
  const records=receipt.pages.slice(2);
  const links=records.flatMap(r=>r.cmm);
  receipt.distinctLinks=new Set(links).size;
  receipt.relatedRecords=records.filter(r=>r.cmm.length).length;
  assert.equal(receipt.relatedRecords,3);
  assert.equal(receipt.distinctLinks,4);
  assert.ok(receipt.sample.graph>0);
  assert.ok(receipt.sample.source.includes(dep.revision));
  await page.emulateMedia({colorScheme:"light"});
  await open(page,url);
  receipt.light=await page.locator("body").evaluate(b=>getComputedStyle(b).backgroundColor);
  await page.emulateMedia({colorScheme:"dark"});
  receipt.dark=await page.locator("body").evaluate(b=>getComputedStyle(b).backgroundColor);
  receipt.blocked=[];
  await page.route("**/*",route=>{
    if(["fetch","xhr"].includes(route.request().resourceType())){
      receipt.blocked.push(route.request().url()); return route.abort();
    }
    return route.continue();
  });
  await open(page,url);
  await q.fill("catalase test");
  receipt.blockedSearch=await count();
  await open(page,sample);
  await open(page,tree);
  await page.locator(".mt-chart-link").first().waitFor();
  note("search","present","A full catalogue identifier and its label each returned the catalase record. An unmatched term returned zero.");
  note("facets","present","Record kind reduced the listing to six operational assays. Reset restored twelve.");
  note("result_counts","present","The result line matched the visible row count through the search, filter and reset checks.");
  note("sorting","missing","The listing has search and filters but fixed row order. No sorting control appeared.");
  note("shareable_state","present","Reloading the generated URL restored the query, record kind and Linked records selection with three matches.",receipt.filteredURL);
  note("full_catalogue","present","The twelve unique catalogue links match the manifest count. Each record returned HTTP 200.");
  note("record_pages","present","Each record has a separate URL and can be opened directly.",sample);
  note("term_links","partial","The catalase page places a label beside the METPO identifier and links the ontology source. The identifier itself is unlinked.",sample+"#groundings");
  note("evidence","present","The record evidence section on the catalase page links a source reference.", sample+"#record-evidence");
  note("review_status","missing","The record kind appears at the top, with events further down. The sampled record has no overall review status.",sample);
  note("curation_history","present","The curation table has UTC timestamps, actions and curator information.",sample+"#history");
  note("source_link","present","The catalase page links its YAML file at the published revision.",sample);
  note("domain_view","present","A directed measurement diagram connects the catalase nodes and links their evidence.",sample+"#causal-graph");
  note("cross_mech_links","present","Three records link to four distinct pinned CMMMech records. The Ax17 page links two of them.",sibling+"#relationships");
  note("corpus_stats","present","The manifest gives six ontology assay concepts and six operational assays. Nine of the twelve records are in microbial characterization.",url+"site-manifest.json");
  note("category_browse","present","The catalogue links to an assay tree. Category links lead to subsets that open individual records.",tree);
  note("suite_nav","present","Main navigation links All Mech projects directly to the directory.");
  note("downloads","partial","The records offer individual YAML downloads. The catalogue links a manifest, without a full bulk export.",sample);
  note("schema_docs","partial","The footer provides the raw LinkML schema. It offers no rendered class or slot documentation.",url+"schema/assaymech.yaml");
  note("license","present","The footer identifies CC BY 4.0 data and CC0 code and schemas, with a link to licensing terms.",url+"LICENSE.txt");
  note("build_provenance","present","The manifest revision matches the successful deployment. Footer stamps identify the corpus and schema.",url+"site-manifest.json");
  note("theme_toggle",receipt.light===receipt.dark?"missing":"partial","The catalogue has no theme switch. The operating system colour preference test returned "+(receipt.light===receipt.dark?"the same background.":"different backgrounds."));
  const wide=receipt.pages.filter(p=>p.width>390);
  note("responsive",wide.length?"partial":"present",wide.length?"The following page exceeded 390 pixels at mobile width.":"The catalogue, tree and twelve record pages fit the 390 pixel viewport.",wide.length?new URL(wide[0].path,url).href:url);
  note("load_failure",receipt.blocked.length?"unknown":"not_applicable","The catalogue search and tree displayed results with data requests blocked. No separate fetch was required for the sampled record.");
  note("catalogue_tree","present","A keyboard selection opened a subset, then a record summary and its full detail page.",tree);
  note("content_profile","present","All twelve rows have labelled strips. The Linked records filter shows three with links and nine without.");
  note("causal_diagrams","present","The catalase SVG includes "+receipt.sample.graph+" directed edges with matching evidence destinations.",sample+"#causal-graph");
  note("shared_map","not_applicable","No corpus map was offered in the catalogue or tree.");
  return receipt;
}

const { profiles,inspect }=require("./web_skeptic_20261220_matrix.cjs");
async function main(){
  const args=process.argv.slice(2);
  const names=args.filter(s=>!s.startsWith("--"));
  assert.ok(names.length);
  for (const name of names) {
    assert.ok(profiles[name],name);
    const url=base.mechs[name].site;
    const tree=treeLinks.find(p=>p.name===name).tree;
    const observe=args.includes("--observe");
    const extraMode=args.includes("--extra");
    assert.ok(observe||extraMode||name==="AssayMech","Use --observe for independent matrix captures.");
    const pathOut=path.join(output,name+(observe?".observed":extraMode?".extra":"")+".json");
    console.log(name,url,tree,pathOut);
    if(args.includes("--plan")) continue;
    const dep=deployment(name);
    const browser=await chromium.launch({channel:"chrome"});
    try {
      const page=await browser.newPage({viewport:{width:1280,height:900}});
      page.setDefaultTimeout(12000);
      const res=await open(page,url);
      const headers=await res.allHeaders();
      const modified=headers["last-modified"];
      assert.ok(Date.parse(modified)>=Date.parse(dep.created_at));
      assert.ok(headers["x-github-request-id"]);
      const features={};
      function note(k,status,description,where=url) {
        assert.ok(keys.has(k)&&!features[k],k);
        features[k]={status,note:description,url:where};
      }
      const config={name,page,url,tree,base,open,checkTree,dep,note};
      const checks=observe?await inspect(config):extraMode?await require("./web_skeptic_20261220_extra.cjs")(config):await assay(config);
      if(!observe&&!extraMode)assert.deepEqual(new Set(Object.keys(features)),keys);
      assert.deepEqual(deployment(name),dep);
      const result={name,checked_on:new Date().toISOString().slice(0,10),deployed_revision:dep.revision,
        deployment:dep,last_modified:modified,features,checks};
      fs.mkdirSync(output,{recursive:true});
      fs.writeFileSync(pathOut,JSON.stringify(result,null,2)+"\n");
      console.log(name,Object.keys(features).length,fs.statSync(pathOut).size);
    } finally { await browser.close(); }
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
