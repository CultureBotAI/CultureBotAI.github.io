// 2026-12-20 X-Mech refresh. Inputs are native sites, their linked record
// examples and the site_features catalogue. Collect compact independent
// browser observations for each feature. No upstream writes or submissions.
const profiles={
  AssayMech:["#query","AssayMech:catalase-test","catalase test",null,null],
  AIMech:["#searchInput","AIMech:KernelPCA","Adam","#sortSelect","map.html"],
  AntibioticMech:["#q","CHEBI:2637","rifampicin","#facet-sort","chemical-map.html","antibiotic"],
  CMMMech:["#record-query","CHEBI:27638","Cobalt","#record-sort","map.html"],
  CellStructureMech:["#record-query","GO:0097589","MitoStore","#record-sort","embedding-map.html"],
  CofactorMech:["#query","CofactorMech:biotin","biotin",null,null],
  CommunityMech:["#search","CommunityMech:000134","ANME-SRB Marine Methane Seep Consortium","#sort-by","text_map.html"],
  CultureMech:["#searchInput","CultureMech:000252","Halophilic medium",null,"text_map.html"],
  DUFMech:["#family-query","PF04149","Domain of unknown function (DUF397)","#family-sort","map.html"],
  HabitatMech:["#browse-q","ENVO:03000033","marine sediment","#browse-sort","text-map/","water"],
  MediaIngredientMech:["#search","UNMAPPED_0196","table salt","#sort-by","text_map.html"],
  NaturalProductMech:["#browse-query","CHEBI:338412","marneral","#facet-sort","chemical-map.html"],
  PathwayMech:["#pathway-query","MetaCyc:PWY-6543","trehalose","#pathway-sort","map.html"],
  ProteinTraitsMech:["#q","cd05137","homogentisate 1,2-dioxygenase","#sort","map.html"],
  TaxonMech:["#taxon-query","NCBITaxon:2173","Methanobrevibacter smithii","#taxon-sort","map.html"],
  TraitMech:["#record-query","METPO:1004002","aerobic respiration","#record-sort","map.html"]
};

function summarize() {
  const all=s=>Array.from(document.querySelectorAll(s));
  const txt=el=>(el.innerText||el.textContent||"").replace(/\s+/g," ").trim();
  const links=all("a[href]");
  const href=e=>typeof e.href==="string"?e.href:e.href.baseVal;
  const sample=(pattern,max=2)=>[...new Set(links.map(href).filter(s=>pattern.test(s)))].slice(0,max);
  const text=document.body.innerText;
  const indicator=/review|curation|curator|status|timestamp|history|evidence|source|recorded|[Cc]it[ae]|generated|build|licen[cs]|CC0|CC[- ]BY|terms|provided|download|export|schema/i;
  const graphics=all("svg").filter(e=>e.querySelector("[marker-end],[marker-start],marker,.edge"));
  const targets=graphics.flatMap(s=>[...s.querySelectorAll('a[href^="#"]')]);
  return {
    title:document.title,width:document.documentElement.scrollWidth,
    heading:all("h1").map(txt)[0]?.slice(0,110),
    words:text.split("\n").map(t=>t.trim()).filter(t=>t&&indicator.test(t)).slice(0,12).map(t=>t.slice(0,95)),
    tail:text.slice(-330).trim(),
    suite:links.some(el=>href(el)==="https://culturebotai.github.io/mechs/"&&el.getClientRects().length),
    repos:sample(/github\.com\/CultureBotAI\/[^/]+\/blob\/.*\.(?:yaml|yml|json|tsv|csv)/i,4),
    siblings:sample(/github\.com\/CultureBotAI\/[^/]+\/blob\/.*\/data\/|culturebotai\.github\.io\/\w+Mech\//i,3),
    literature:sample(/doi\.org|pubmed\.|\/pubmed\/|europepmc\.org/),ontology:sample(/obolibrary|identifiers\.org|ols4|bioregistry|amigo\.|bioportal/),
    schema:sample(/schema|linkml/i),downloads:sample(/export|download|\.(?:json|jsonl|json\.gz|tsv|yaml|zip|csv|nt)$/i),
    maps:sample(/map[._\/-]|graph\.html/i,6),
    nav:all("nav a, header a").slice(0,16).map(el=>txt(el).slice(0,45)),
    causal:{graphics:graphics.length,arrows:graphics.reduce((n,g)=>n+g.querySelectorAll("[marker-end],.edge").length,0),
      localLinks:targets.length,missingTargets:targets.filter(t=>!document.getElementById(t.getAttribute("href").slice(1))).length,
      diagramTitles:graphics.map(g=>g.querySelector("title")?.textContent?.slice(0,100)||g.getAttribute("aria-label")).slice(0,4)},
    background:getComputedStyle(document.body).backgroundColor
  };
}
function state(q) {
  const all=s=>Array.from(document.querySelectorAll(s));
  const visible=e=>e.getClientRects().length>0;
  const text=e=>(e.innerText||e.textContent||"").trim().replace(/\s+/g," ");
  const strips=all(".mech-content-strip,.content-vector");
  const options=all("select[data-content-filter]");
  const countLabels=all('[role="status"],[aria-live="polite"],[id*="count"],[class*="count"],[id*="stats"],.pagination')
    .filter(el=>visible(el)&&text(el).length<280&&/\d/.test(text(el))).slice(0,4).map(el=>text(el).slice(0,120));
  const summary=document.querySelector("#results .summary, #results .landing strong");
  if(summary)countLabels.unshift(text(summary).slice(0,120));
  const results=all("main a[href],tbody a[href],.card a[href],.results a[href]").filter(a=>visible(a)&&!a.closest('nav')&&a.href&&!/^http/.test(a.getAttribute('href')));
  return {query:document.querySelector(q)?.value,url:location.href,counts:[...new Set(countLabels)],
    resultLinks:results.length,firstLink:results.filter(a=>a.closest("tbody,article,li,[class*=card],[class*=results],[id*=results]"))[0]?.getAttribute('href'),
    strips:strips.filter(visible).length,
    sampleStrip:strips.find(visible)?.getAttribute("aria-label")?.slice(0,148),
    content:options.filter(x=>x.value).map(e=>[e.dataset.contentFilter,e.value])};
}

async function wait(page,name) {
  await page.waitForTimeout(["TaxonMech","ProteinTraitsMech","CultureMech"].includes(name)?1250:430);
}
async function attempt(fn) {
  try{return await fn();}
  catch(error){return {error:String(error.message).split("\n")[0].slice(0,220)};}
}

async function listing(page,name,url,open) {
  const [q,id,label,sort,,extra]=profiles[name];
  const input=page.locator(q);
  const report={};
  await open(page,url);
  await input.first().waitFor();
  await wait(page,name);
  const capture=async()=>{
    await wait(page,name);
    if(name==="ProteinTraitsMech"){
      await page.locator("#results .landing, #results .summary").first().waitFor({timeout:150000});
    }
    return page.evaluate(state,q);
  };
  report.initial=await capture();
  report.controls=await page.evaluate(()=>({
    sort:[...document.querySelectorAll('select[id*=sort],[aria-sort],button[class*=sort]')].map(el=>el.id||el.className),
    panels:[...document.querySelectorAll("summary")].slice(0,6).map(e=>e.innerText.slice(0,55)),
    content:[...document.querySelectorAll("select[data-content-filter]")].map(e=>[e.dataset.contentFilter,...Array.from(e.options,o=>o.value)]),
    clear:[...document.querySelectorAll("button")].filter(e=>/reset|clear/i.test(e.textContent)).slice(0,5).map(e=>e.textContent.trim().slice(0,65))
  }));
  for (const term of [id,label,extra,"absent-58010x"].filter(Boolean)) {
    report[term]=await attempt(async()=>{
      await input.fill(term);
      return capture();
    });
  }
  await input.fill("");
  await wait(page,name);
  if(sort)report.sort=await attempt(async()=>{
    const selector=page.locator(sort);
    const options=await selector.evaluate(e=>[...e.options].filter(o=>!o.disabled).map(o=>o.value));
    await selector.selectOption(options.at(-1));
    return {options,...await capture()};
  });
  const results=page.locator("select[data-content-filter]");
  if(await results.count()){
    const choice=await results.evaluateAll(els=>els.findIndex(e=>{
      const v=[...e.options].map(o=>o.value);
      return v.includes("present")&&v.includes("missing");
    }));
    if(choice>=0){
      const field=results.nth(choice);
      report.field=await field.getAttribute("data-content-filter");
      await field.evaluate(el=>{for(let n=el;n;n=n.parentElement)if(n.tagName==="DETAILS") n.open=true;});
      for(const value of ["present","missing",""]) {
        report[value||"reset"]=await attempt(async()=>{
          await field.selectOption(value);
          return capture();
        });
      }
      report.combined=await attempt(async()=>{
        await field.selectOption("present");
        await input.fill(label.split(" ")[0]);
        return capture();
      });
    }
  }
  if(!report.combined||report.combined.error){
    await input.fill(label);
    report.combined=await capture();
  }
  await page.goto("about:blank");
  await open(page,report.combined.url);
  report.reloaded=await capture();
  return report;
}

async function failures(page,name,url,open,isList) {
  const failed=[];
  const route=async r=>{
    const req=r.request();
    if(["xhr","fetch"].includes(req.resourceType())||/\/data\.js(\?|$)/.test(req.url())){
      failed.push(req.url());return r.abort();
    }
    return r.continue();
  };
  await page.route("**/*",route);
  try{
    await open(page,url);
    await wait(page,name);
    const before=await page.evaluate(()=>document.body.innerText.split("\n").filter(t=>/error|unavailable|could not|failed|retry/i.test(t)).map(t=>t.slice(0,115)).slice(0,4));
    const input=page.locator(isList?profiles[name][0]:'input[type=search]:visible,input[type=text]:visible').first();
    if(await input.isVisible()&&await input.isEditable())await input.fill(profiles[name][2]);
    await wait(page,name);
    const after=await page.evaluate(()=>document.body.innerText.split("\n").filter(t=>/error|unavailable|could not|failed|retry|0 of 0|0 matching|not load|No results/i.test(t)).map(t=>t.slice(0,115)).slice(0,4));
    return {url,blocked:failed.slice(0,3),count:failed.length,before,after};
  }finally{await page.unroute("**/*",route);}
}

async function views(page,name,url,open){
  await open(page,url);
  await wait(page,name);
  await page.waitForTimeout(1100);
  const r=await page.evaluate(()=>({
    url:location.href, title:document.title,
    index:document.querySelector("[data-index]")?.dataset?.index,
    assets:[...document.scripts].map(s=>s.src).filter(Boolean).slice(-6),
    graphics:[...document.querySelectorAll("canvas,svg")].filter(e=>e.getBoundingClientRect().width>180).slice(0,5).map(e=>[e.tagName,e.getBoundingClientRect().width,e.getBoundingClientRect().height]),
    snippets:document.body.innerText.split("\n").map(s=>s.trim()).filter(s=>s&&/(\d{3}|,\d|coverage|match|error|unavailable|CLAW|record)/i.test(s)).slice(0,8).map(t=>t.slice(0,120)),
    selectors:[...document.querySelectorAll("button,input,select,[role=button]")].slice(0,12).map(e=>[e.tagName,e.id,e.className?.toString()?.slice(0,36),e.getAttribute("aria-label")?.slice(0,36)])
  }));
  return r;
}

async function inspect({name,page,url,tree,base,open,checkTree,examples=[]}){
  const old=base.mechs[name].features;
  const listingURL=old.search.url.split(/[?#]/)[0];
  const receipt={};
  const changed=await attempt(async()=>{
    const btn=page.locator('.theme-toggle:visible, #theme-toggle:visible,[data-theme-toggle]:visible,button[aria-label*="theme" i]:visible').first();
    const color=()=>page.evaluate(()=>[document.documentElement.dataset.theme||null,getComputedStyle(document.body).backgroundColor]);
    const before=await color();
    const toggle=await btn.isVisible();
    if(toggle)await btn.click();else await page.emulateMedia({colorScheme:"dark"});
    await wait(page,name);
    const toggled=await color();
    await open(page,listingURL);
    await wait(page,name);
    return{toggle,before,toggled,listing:await color()};
  });
  receipt.theme=changed;
  receipt.listing=await attempt(()=>listing(page,name,listingURL,open));
  receipt.tree=await attempt(()=>checkTree(page,tree));
  receipt.pages={};
  await page.setViewportSize({width:390,height:844});
  const routes=[url,listingURL,tree,...["record_pages","term_links","evidence","cross_mech_links","source_link","curation_history","review_status","license","schema_docs","downloads","category_browse"].map(k=>old[k].url),...examples];
  for(const target of [...new Set(routes)].filter(s=>s.startsWith("https://culturebotai.github.io/")&&!/\.(?:yaml|txt|tsv|csv|gz|json)$/.test(s))){
    receipt.pages[target]=await attempt(async()=>{
      await open(page,target);
      await wait(page,name);
      // A record shard can still be loading after the catalogue is visible.
      if(name==="ProteinTraitsMech" && new URL(target).hash.startsWith("#record="))
        await page.locator("h1").first().waitFor({timeout:40000});
      return page.evaluate(summarize);
    });
  }
  await page.setViewportSize({width:1280,height:900});
  const maps=profiles[name][4]?[profiles[name][4]]:[];
  if(["PathwayMech","NaturalProductMech","AntibioticMech"].includes(name))maps.push("sequence-map.html");
  if(name==="TraitMech")maps.push("sequence-map.html","umap.html","graph.html");
  if(name==="ProteinTraitsMech")maps.push("map.html#definitions","map.html#proteins","map.html#sequences");
  receipt.maps=[];
  for(const path of maps)receipt.maps.push(await attempt(()=>views(page,name,new URL(path,url).href,open)));
  receipt.failures=[];
  for (const target of new Set([listingURL,...maps.map(m=>new URL(m,url).href)])){
    receipt.failures.push(await attempt(()=>failures(page,name,target,open,target===listingURL)));
  }
  if(name==="TraitMech"){
    // Keep measurements, not record names or IDs from dynamic result lists.
    receipt.tree={status:receipt.tree.status,opened:!!receipt.tree.destination};
    for(const row of Object.values(receipt.listing))if(row&&typeof row==="object"){
      delete row.firstLink;
      delete row.sampleStrip;
      delete row.error;
      if(row.counts)row.counts=row.counts.map(t=>t.match(/[0-9,]+/g)||[]);
      delete row.options;
    }
    for(const [route,summary] of Object.entries(receipt.pages)){
      receipt.pages[route]={width:summary.width,suite:summary.suite,
        localTargets:summary.causal?.localLinks,arrows:summary.causal?.arrows,
        sourceCount:summary.repos?.length,evidenceLinks:summary.literature?.length,
        ontologyLinks:summary.ontology?.length};
    }
    receipt.maps=receipt.maps.map(m=>({url:m.url,graphics:m.graphics,index:m.index}));
    receipt.failures=receipt.failures.map(f=>({url:f.url,count:f.count,
      visibleError:f.before?.some(t=>/failed|could not|unavailable|retry/i.test(t))}));
  }
  return receipt;
}

module.exports={profiles,inspect};
