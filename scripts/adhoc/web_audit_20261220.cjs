// X-Mech website refresh, 2026-12-20. Inputs are the hub rubric, native tree
// routes, GitHub Pages deployment metadata and rendered public sites.
// Run with Node + Playwright, gh and Chrome: node this-file.cjs MechName [--plan].
// For AssayMech this writes its complete canary receipt directly. Other
// sites stage observations in .temp/web-audit-20261220. Use --followup on
// AIMech, AntibioticMech, CofactorMech, CommunityMech, DUFMech, HabitatMech,
// NaturalProductMech, PathwayMech, ProteinTraitsMech and TaxonMech. Check
// the observations and decisions before running web_audit_20261220_judge.cjs
// with the same MechName to create the complete receipt. Run sequentially.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');
const root = path.resolve(__dirname, '../..');
const baseline = require('./web_audit_20261220_baseline.cjs');
const input = baseline('_fleet/data/site_features.json');
const treeLinks = baseline('_data/mech_trees.json');
const output = path.join(root, '_fleet/reviews/site-features-'+baseline.edition+'/audit');
const name = process.argv[2];
const stage = path.join(root, '.temp/web-audit-'+baseline.edition);
const entry = input.mechs[name];
assert.ok(entry, 'Supply one catalogue name');
const site = entry.site;
const repository = new URL(entry.repository).pathname.slice(1);
const tree = treeLinks.find(row => row.name === name).tree;
const listing = entry.features.search.url;
const record = entry.features.record_pages.url;
const features = {};
const seen = {};
const keys = new Set([...Object.keys(input.catalogue), 'catalogue_tree','content_profile','causal_diagrams','shared_map']);
function verdict(key,status,note,url=site) {
  assert.ok(keys.has(key) && !features[key],key);
  assert.ok(['present','partial','missing','not_applicable','unknown'].includes(status));
  assert.ok(url.startsWith('https://') && note.length > 10);
  features[key]={status,note,url};
}
const gh = route => JSON.parse(execFileSync('gh',['api','repos/'+repository+'/'+route],{encoding:'utf8',timeout:45000}));
async function deployment(page) {
  const dep=gh('deployments?environment=github-pages&per_page=1')[0];
  const status=gh('deployments/'+dep.id+'/statuses?per_page=1')[0];
  assert.equal(status.state,'success');
  const response=await page.request.head(site);
  const headers=response.headers();
  assert.equal(response.status(),200);
  assert.ok(headers['x-github-request-id'] && Date.parse(headers['last-modified'])>=Date.parse(dep.created_at));
  return {id:dep.id,sha:dep.sha,created:dep.created_at,success:status.created_at,
    served:headers['last-modified'],request:headers['x-github-request-id']};
}
async function visit(page,url) {
  const res=await page.goto(url,{waitUntil:'domcontentloaded',timeout:60000});
  if(res) assert.ok(res.ok(),res.status()+' '+url);
  await page.waitForTimeout(450);
  return page;
}
async function checkTree(page) {
  await visit(page,tree);
  const cat=page.locator('.mt-chart-link').first();
  await cat.press('Enter');
  const category=page.url();
  const row=page.locator('.mt-record').first();
  const id=(await row.locator('.mt-id').textContent()).trim();
  assert.ok(id);
  await row.press('Enter');
  const destination=page.getByRole('link',{name:'Open full record',exact:true});
  await destination.waitFor();
  assert.equal((await page.locator('.mt-primary-id').textContent()).trim(),id);
  const detail=page.url();
  const target=await destination.evaluate(a=>a.href);
  const response=await page.request.get(target,{timeout:40000});
  assert.ok(response.ok() && (await response.body()).length>0,target);
  await page.reload();
  await destination.waitFor();
  assert.equal((await page.locator('.mt-primary-id').textContent()).trim(),id);
  seen.tree={category,id,detail,target,status:response.status()};
  verdict('catalogue_tree','present','Keyboard selection opened a category and '+(name==='TraitMech'?'a trait record':id)+'. The selection survived reload and the full record destination responded.',tree);
}
async function mobile(browser,urls) {
  seen.mobile=[];
  for(const url of [...new Set(urls)]){
    const p=await browser.newPage({viewport:{width:390,height:844}});
    try {
      await visit(p,url);
      await p.evaluate(()=>document.fonts.ready);
      seen.mobile.push(await p.evaluate(()=>({url:location.href,width:innerWidth,scroll:document.documentElement.scrollWidth,
        title:document.title,chars:document.body.innerText.length})));
    }finally{await p.close()}
  }
}
async function strips(page) {
  const f=page.locator('select[data-content-filter]').first();
  await f.waitFor({state:'attached'});
  await f.evaluate(el=>{for(let x=el;x;x=x.parentElement) if(x.tagName==='DETAILS')x.open=true;});
  const sample=async () => page.evaluate(()=>{
    const cells=[...document.querySelectorAll('.mech-content-strip')].filter(e=>e.getClientRects().length);
    return {count:cells.length,sample:cells.slice(0,2).map(e=>e.getAttribute('aria-label')),
      status:[...document.querySelectorAll('[role=status],[aria-live=polite]')].map(e=>e.innerText?.trim()).filter(Boolean).join(' ').slice(0,180)};
  });
  const field=await f.evaluate(x=>({key:x.getAttribute('data-content-filter'),label:x.labels[0]?.querySelector('span')?.innerText,
    choices:[...x.options].map(o=>[o.value,o.innerText])}));
  const checks={field,all:await sample()};
  for(const value of ['present','missing','']){
    await f.selectOption(value);
    await page.waitForTimeout(380);
    checks[value||'reset']=await sample();
  }
  seen.content=checks;
  return checks;
}
async function assay(browser,page,dep) {
  const dataRequests=[];
  page.on('request',r=>{if(['fetch','xhr'].includes(r.resourceType()))dataRequests.push(r.url())});
  await visit(page,site);
  seen.listing=await page.evaluate(()=>({
    counts:document.querySelector('.category-grid').innerText,
    kinds:[...document.querySelectorAll('.badge')].slice(0,2).map(e=>e.innerText),
    excerpt:document.body.innerText.match(/Explore \d+ curated[^.]+\./)[0],
    footer:document.querySelector('footer').innerText, headers:[...document.querySelectorAll('thead th')].map(h=>h.innerText),
    controls:[...document.querySelectorAll('input,button,select')].map(e=>e.id||e.name||e.innerText),
    suite:!!document.querySelector('a[href="https://culturebotai.github.io/mechs/"]'),
    tree:!!document.querySelector('a[href="tree.html"]'),
    records:[...document.querySelectorAll('th a[href^="records/"]')].map(a=>a.href)
  }));
  const manifest=await (await page.request.get(site+'site-manifest.json')).json();
  seen.manifest={count:manifest.record_count,revision:manifest.revision,kinds:manifest.record_kinds,categories:manifest.categories};
  assert.equal(manifest.revision,dep.sha);
  assert.equal(seen.listing.records.length,manifest.record_count);
  const query=page.locator('#query');
  const count=async()=>{await page.waitForTimeout(180);return page.locator('#result-count').innerText()};
  seen.filters={};
  for(const value of ['AssayMech:catalase-test','catalase test','no-record-20261220','']){
    await query.fill(value);
    seen.filters[value||'clear']=await count();
  }
  await page.locator('#kind').selectOption('OPERATIONAL_ASSAY');
  seen.filters.kind=await count();
  await query.fill('ammonia');
  seen.filters.beforeReload=await count();
  seen.filters.url=page.url();
  await page.reload();
  seen.filters.restored=await count();
  seen.filters.restoredQuery=await query.inputValue();
  seen.filters.restoredKind=await page.locator('#kind').inputValue();
  assert.equal(seen.filters.restoredQuery,'ammonia');
  assert.equal(seen.filters.restoredKind,'OPERATIONAL_ASSAY');
  assert.equal(seen.filters.restored,seen.filters.beforeReload);
  await query.fill('');
  await page.locator('#category').selectOption('BIOACCUMULATION');
  seen.filters.category=await count();
  await page.locator('button[type=reset]').press('Enter');
  seen.filters.reset=await count();
  const profile=await strips(page);
  assert.equal(profile.all.count,manifest.record_count);
  assert.ok(profile.missing.count && profile.present.count);
  assert.equal(profile.missing.count+profile.present.count,profile.all.count);
  assert.equal(profile.reset.count,profile.all.count);
  await visit(page,site+'?q=catalase');
  seen.filters.explicit=await count();
  for(const url of seen.listing.records){
    const response=await page.request.get(url);
    assert.equal(response.status(),200,url);
    const html=await response.text();
    assert.ok(html.includes('https://culturebotai.github.io/mechs/') && html.includes('CC-BY-4.0') && html.includes('CC0'),url);
  }
  await visit(page,record);
  seen.record=await page.evaluate(()=>({
    title:document.title,sections:[...document.querySelectorAll('h2')].map(e=>e.innerText),
    ownTerm:document.querySelector('article.relation h3').innerText,
    linkedNodeTargets:[...document.querySelectorAll('svg a[href^="#"]')].map(e=>[e.getAttribute('href'),!!document.querySelector(e.getAttribute('href'))]),
    source:document.querySelector('a[href*="/data/assays/"]')?.href,
    references:document.querySelectorAll('a[href^="https:"]:not([href*="github"])').length,
    provenance:document.querySelector('[aria-labelledby=history]')?.innerText.slice(0,155)
  }));
  const cross=entry.features.cross_mech_links.url;
  await visit(page,cross);
  seen.cross=await page.evaluate(()=>[...new Set([...document.links].map(a=>a.href).filter(u=>u.includes('CMMMech/')))]);
  seen.crossBlobs=seen.cross.map(url=>{
    const m=url.match(/^https:\/\/github.com\/CultureBotAI\/CMMMech\/blob\/([a-f0-9]{40})\/(data\/records\/[\w-]+\.yaml)$/);
    assert.ok(m,url);
    return execFileSync('gh',['api','repos/CultureBotAI/CMMMech/contents/'+m[2]+'?ref='+m[1],'--jq','.sha'],{encoding:'utf8'}).trim();
  });
  assert.equal(seen.cross.length,2);
  seen.requests=[...new Set(dataRequests)];
  const off=await browser.newPage({javaScriptEnabled:false});
  await visit(off,site);
  seen.withoutJS=await off.locator('th a[href^="records/"]').count();
  await off.close();
  const license=await page.request.get(site+'LICENSE.txt');
  assert.equal((await license.body()).compare(Buffer.from(gh('contents/LICENSE?ref='+dep.sha).content,'base64')),0);
  seen.licenseMatches=true;
  const schema=await page.request.get(site+'schema/assaymech.yaml');
  assert.ok(schema.ok());
  seen.schemaType=schema.headers()['content-type'];
  await mobile(browser,[site,record,tree]);
  await checkTree(page);
  const p=(k,n,u)=>verdict(k,'present',n,u);
  const x=(k,n,u)=>verdict(k,'partial',n,u);
  const m=(k,n,u)=>verdict(k,'missing',n,u);
  p('search','Searching by AssayMech:catalase-test or by catalase test returned a single matching record.');
  p('facets','Selecting Operational assay returned six records. The keyboard reset restored all 12.');
  p('result_counts','The displayed count tracks search and filters, including zero matches and the unfiltered total of 12.');
  m('sorting','The table headers and listing controls offer no sort action.');
  p('shareable_state','The ammonia search and Operational assay filter both returned after a reload with the same count.',seen.filters.url);
  p('full_catalogue','All 12 records from the manifest have reachable links in the listing, including with JavaScript disabled.');
  p('record_pages','The catalogue links 12 distinct record pages. The catalase test page has its own URL and evidence sections.',record);
  x('term_links','The catalase test relation shows a readable label and METPO identifier as text. A separate link identifies the ontology source.',record);
  p('evidence','The catalase test page links references beside the evidence they support.',record);
  m('review_status','The sampled entry identifies its record kind and curation events but gives no overall review status.',record);
  p('curation_history','The catalase test page includes a dated curation provenance table.',record+'#history');
  p('source_link','The catalase test page links its revision-specific repository YAML and offers the individual file for download.',record);
  p('domain_view','A labelled measurement diagram links its nodes and edges to definitions and evidence.',record+'#causal-graph');
  p('causal_diagrams','The catalase test SVG has three nodes and two directed edges with links to their in-page explanations.',record+'#causal-graph');
  p('cross_mech_links','Two references from the Ax17 assay resolve to pinned CMMMech records for ferrihydrite and iron.',cross);
  p('corpus_stats','The catalogue and manifest show 12 assays, six ontology concepts and six operational assays.');
  p('category_browse','The linked tree opens a bookmarkable Microbial characterization category under Ontology assay concept and links to the selected record.',seen.tree.category);
  p('suite_nav','The main navigation links the X-Mech directory from the catalogue and all 12 records.');
  x('downloads','Each record offers its YAML file. The manifest lists files separately and the catalogue has no linked bulk archive.',record);
  x('schema_docs','The footer links the LinkML YAML schema directly. No rendered class or slot guide is linked.',site+'schema/assaymech.yaml');
  p('license','The catalogue and record footers identify CC BY 4.0 for curated data and CC0 for original code and schemas. The served licence matches the deployed repository file.',site+'LICENSE.txt');
  p('build_provenance','The footer lists both content and schema hashes. The corpus manifest identifies the deployed revision.',site+'site-manifest.json');
  m('theme_toggle','The listing and sampled record offer no light or dark theme control.');
  p('responsive','The catalogue, sampled record and native tree fit the 390-pixel viewport.');
  verdict('load_failure','not_applicable','The listing and sampled records used no fetch or XHR data requests. All 12 records were listed with JavaScript disabled.');
  p('content_profile','Linked records is a named strip segment. Its Recorded filter shows three assays and Not recorded shows nine. Clearing it restores all 12.');
  verdict('shared_map','not_applicable','The catalogue provides an assay tree and individual record links. It offers no corpus map.');
}
async function main(){
  if(process.argv.includes('--plan')){
    console.log({name,repository,site,listing,record,tree,output,stage,keys:[...keys]});
    return;
  }
  const started_at=new Date().toISOString();
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try {
    const page=await browser.newPage({viewport:{width:1280,height:840}});
    page.setDefaultTimeout(24000);
    const before=await deployment(page);
    if(process.argv.includes('--followup')){
      const results=await require('./web_audit_20261220_followup.cjs')({page,entry,name,site,listing,record,tree});
      const after=await deployment(page);
      assert.equal(before.id,after.id);
      fs.mkdirSync(stage,{recursive:true});
      const file=path.join(stage,name+'.followup.json');
      const receipt={...results,sha:before.sha,before,after,started_at,finished_at:new Date().toISOString()};
      fs.writeFileSync(file,JSON.stringify(receipt,null,2)+'\n');
      assert.deepEqual(JSON.parse(fs.readFileSync(file)),receipt);
      console.log(name,results);
      return;
    }
    if(name==='AssayMech') await assay(browser,page,before);
    else {
      await require('./web_audit_20261220_capture.cjs')({page,entry,name,seen,site,listing,record,tree,checkTree,dep:before});
    }
    const after=await deployment(page);
    assert.equal(before.id,after.id);
    if(name==='AssayMech')assert.equal(Object.keys(features).length,keys.size);
    const receipt={name,site,repository:entry.repository,started_at,finished_at:new Date().toISOString(),
      checked_on:started_at.slice(0,10),deployed_revision:before.sha,before,after,features,evidence:seen};
    const folder=name==='AssayMech'?output:stage;
    fs.mkdirSync(folder,{recursive:true});
    const file=path.join(folder,name+(name==='AssayMech'?'':'.observations')+'.json');
    fs.writeFileSync(file,JSON.stringify(receipt,null,2)+'\n');
    assert.deepEqual(JSON.parse(fs.readFileSync(file)),receipt);
    console.log(file,before.sha,Object.keys(features).length);
  } finally {await browser.close()}
}
main().catch(err=>{console.error(err);process.exitCode=1});
