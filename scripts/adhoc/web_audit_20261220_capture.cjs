// X-Mech website refresh, 2026-12-20. Collect observations for a human
// adjudication from the browser, pages, profiles and deployment supplied by
// web_audit_20261220.cjs. Returns compact evidence without editing site files.
const {execFileSync}=require('node:child_process');
const assert=require('node:assert/strict');
const profiles=require('./web_audit_20261220_profiles.cjs');
module.exports=async ({page,entry,name,seen,site,listing,record,tree,checkTree,dep})=>{
  const [selector,id,label,sort,reset,native,maps,diagram]=profiles[name];
  const base='https://culturebotai.github.io/'+entry.repository.split('/').pop()+'/';
  const aggregate=name==='TraitMech';
  const loaded=[], errors=[];
  // Taxon's static first page and restored query can appear before its
  // interactive index is ready. Wait on each listing visit, including reload.
  const ready=async()=>{
    if(name==='TaxonMech')await page.locator('#taxon-dynamic-pages').waitFor({state:'visible',timeout:90000});
  };
  let requests=[];
  page.on('pageerror',e=>errors.push(e.name));
  page.on('response',r=>{if(['fetch','xhr'].includes(r.request().resourceType()))requests.push([r.status(),r.url()])});
  page.setDefaultTimeout(9500);
  async function settle(){
    await page.waitForTimeout(630);
    if(name==='ProteinTraitsMech' && page.url().includes('browse.html')){
      await page.waitForFunction(()=>document.querySelector('#results') && !/Loading .*shard|Loading .*records?|Loading records?|Loading .*index/i.test(document.querySelector('#results').innerText.slice(0,150)),null,{timeout:140000});
    }
  }
  async function go(url){
    requests=[];
    const res=await page.goto(url,{waitUntil:'domcontentloaded',timeout:60000});
    if(res)assert.ok(res.ok(),res.status()+' '+url);
    await settle();
    if(!aggregate)loaded.push(url);
  }
  async function glance(){
    return page.evaluate(aggregate=>{
      const visible=x=>x.getClientRects().length>0;
      const links=[...document.querySelectorAll('a[href]')].filter(visible);
      const panels=[...document.querySelectorAll('[role=status],[aria-live],[id*="count"],[id*="Count"],.metric,.stats,.stat,.results-info,.results-summary,.result-count')].filter(visible);
      const counts=[...new Set(panels.map(x=>x.innerText?.trim().replace(/\s+/g,' ').slice(0,118)).filter(x=>!!x&&/\d/.test(x)))].slice(0,4);
      const strips=[...document.querySelectorAll('.mech-content-strip,.content-vector')].filter(visible);
      return {url:location.href,counts:aggregate?counts.map(t=>t.match(/\d[\d,]*/g)):counts,
        strips:strips.length,first:strips[0]?.getAttribute('aria-label')||
          document.getElementById(strips[0]?.getAttribute('aria-labelledby'))?.textContent||strips[0]?.innerText||'',
        links:links.length,rows:[...document.querySelectorAll('tbody tr,.card,.community-card')].filter(visible).length};
    },aggregate);
  }
  async function inspect(){
    const result=await page.evaluate(aggregate=>{
      const txt=x=>(x.innerText||x.textContent||'').replace(/\s+/g,' ').trim();
      const links=[...document.querySelectorAll('a[href]')].map(a=>[txt(a).slice(0,68),a.getAttribute('href')]);
      const note=(r,n=2)=>links.filter(a=>r.test(a.join(' ')));
      const stats=(r,n)=>{const a=note(r);return {count:a.length,sample:aggregate?[]:a.slice(0,n)}};
      const s=document.body.innerText;
      const clipped=(re,n=3)=>s.split('\n').map(l=>l.trim()).filter(l=>re.test(l)).slice(0,n).map(l=>l.slice(0,154));
      const graphs=[...document.querySelectorAll('svg')].filter(e=>e.getBoundingClientRect().width>30).slice(0,4).map(e=>({
        shapes:e.querySelectorAll('path,rect,polygon,line,circle').length,
        // A marker in <defs> is a reusable glyph, not a graph connection (#817).
        directedPaths:e.querySelectorAll('path[marker-end],line[marker-end],polyline[marker-end]').length,
        markerDefinitions:e.querySelectorAll('marker').length,
        labels:e.querySelectorAll('text').length,targets:e.querySelectorAll('a[href]').length,
        linked:[...e.querySelectorAll('a[href^="#"]')].filter(a=>!!document.getElementById(a.getAttribute('href').slice(1))).length,
        id:e.getAttribute('class')||e.id||''}));
      return {title:aggregate?'':document.title,chars:s.length,links:links.length,theme:document.documentElement.dataset.theme||getComputedStyle(document.body).backgroundColor,
        headings:aggregate?[]:[...document.querySelectorAll('h1,h2,h3')].slice(0,16).map(e=>txt(e).slice(0,65)),
        summary:aggregate?[]:clipped(/(?:records?|[0-9],[0-9]|entries|download|catalogue|generated|release|curated)/i,5),
        review:aggregate?[]:clipped(/reviewed|review status|curation history|provenance|seeded|2026-\d\d-|\bstatus\b|draft/i),
        notices:aggregate?[]:clipped(/CC[- ]|licen[cs]|BSD|public domain|revision|version |built (with|on)|generated /i,5),
        graphs,canvas:[...document.querySelectorAll('canvas')].map(e=>[e.width,e.height]),
        refs:stats(/pubmed|doi\.org|europepmc|source reference|pmc\.ncbi|\/articles\/|\/pubmed\//i,2),
        terms:stats(/obo\.|identifiers\.org|semanticweb|ebi\.ac\.uk|bioregistry|purl\.|ontology\.|ncbi\.nlm\.nih\.gov\/Taxonomy/i,2),
        related:stats(/(github\.com\/CultureBotAI|culturebotai\.github\.io)\/\w+mech\//i,6),
        schema:stats(/schema|LinkML/i,2),source:stats(/github\.com\/.*(?:tree|blob)|\.ya?ml|\.jsonl/i,2),
        exports:stats(/download|\.csv|\.json|\.tsv|\.ya?ml|\.zip|\.gz|bulk export/i,4),
        domain:stats(/causal|evidence|mechanism|graph|diagram/i,2),
        nav:stats(/github\.io\/mechs\/|X-Mech|all mech projects/i,1),
        themeControls:[...document.querySelectorAll('button,select')].filter(e=>/theme|dark mode|light mode/i.test(e.id+e.className+e.title+e.getAttribute('aria-label'))).map(e=>e.id||e.className).slice(0,3)};
    },aggregate);
    result.fetches=[requests.length,...(aggregate?[]:requests.slice(0,2))];
    return result;
  }
  await go(site);
  seen.landing=await inspect();
  const theme=page.locator('select#theme-control,select#theme-selector,button.theme-toggle,button#theme-toggle,button[data-theme-toggle],button[aria-label*="theme" i]').first();
  if(await theme.isVisible()){
    if(await theme.evaluate(e=>e.tagName==='SELECT'))await theme.selectOption('dark',{timeout:3500});
    else await theme.press('Enter');
    await settle();
    seen.themeAfter=await page.evaluate(()=>document.documentElement.dataset.theme||getComputedStyle(document.body).backgroundColor);
  }
  await go(listing);
  await ready();
  if(name==='CultureMech'||name==='MediaIngredientMech')await page.waitForTimeout(1700);
  const q=page.locator(selector).first();
  await q.waitFor({timeout:32000});
  seen.controls=await page.evaluate(()=>({
    fields:[...document.querySelectorAll('input[type=search],select,button[type=reset]')].map(e=>e.id||e.name||e.className).slice(0,28),
    buttons:[...document.querySelectorAll('button')].filter(e=>/reset|clear all|sort/i.test(e.innerText)).slice(0,5).map(e=>e.innerText.slice(0,46))
  }));
  seen.browse=await inspect();
  const search=seen.search={initial:await glance()};
  for(const [k,v] of [['id',id],['label',label],['empty','zzzzzHubZero20261220']]){
    await q.fill(v);await settle();search[k]=await glance();
  }
  await q.fill(label);await settle();
  const before=page.url();
  await page.reload({waitUntil:'domcontentloaded',timeout:60000});await settle();
  await ready();
  search.reload={url:before,query:await q.inputValue(),...await glance()};
  await q.fill('');await settle();
  const change=async selector=>{
    const select=page.locator(selector).first();
    if(!(await select.count()))return null;
    const opts=await select.evaluate(el=>{
      for(let a=el;a;a=a.parentElement)if(a.tagName==='DETAILS')a.open=true;
      return [...el.options].filter(e=>e.value && !e.selected && !e.disabled).map(e=>e.value)
    });
    if(!opts.length||!(await select.isVisible()))return null;
    await select.selectOption(opts[0]);await settle();
    return {option:opts[0],...await glance()};
  };
  if(sort)seen.sort=await change(sort);
  if(native)seen.native=await change(native);
  if(reset&&await page.locator(reset).first().isVisible()){
    await page.locator(reset).first().press('Enter');await settle();seen.reset=await glance();
  }
  await go(listing);
  await ready();
  const candidates='select[data-content-filter],select[name^=content-],.mech-content-filters select';
  const filtered=page.locator(candidates).filter({has:page.locator('option[value=present]:enabled')}).filter({has:page.locator('option[value=missing]:enabled')});
  const f=(await filtered.count()?filtered:page.locator(candidates)).first();
  if(await f.count()){
    const field=await f.evaluate(x=>{
      for(let a=x;a;a=a.parentElement)if(a.tagName==='DETAILS')a.open=true;
      return {key:x.getAttribute('data-content-filter')||x.name,
        label:x.labels[0]?.querySelector('span')?.innerText||x.getAttribute('aria-label')||x.labels[0]?.firstChild?.textContent||'',
        choices:[...x.options].map(e=>[e.value,e.innerText])};
    });
    const c=seen.content={field};
    if(await f.isVisible()){
      for(const val of ['present','missing','unassessed','']){
        if(!field.choices.some(o=>o[0]===val)||await f.isDisabled()||!await f.locator('option[value="'+val+'"]:enabled').count())continue;
        await f.selectOption(val);await settle();
        c[val||'reset']=await glance();
      }
    }
  }
  const evidence=seen.pages={};
  for(const [k,f] of Object.entries(entry.features)){
    const u=new URL(f.url);
    if(!f.url.startsWith(base)||u.href===site||u.href===listing)continue;
    if(!u.hash.startsWith('#record='))u.hash='';
    if(u.pathname===new URL(listing).pathname&&!u.hash)continue;
    if(!/\.(?:html?)$|\/$/.test(u.pathname) || u.href===site||u.href===listing)continue;
    evidence[u.href]=null;
  }
  for(const extra of maps.concat(diagram||[]))evidence[base+extra]=null;
  evidence[record]=null;
  for(const url of Object.keys(evidence)){
    try{
      await go(url);
      if(maps.some(m=>url===base+m)||url.includes('taxon.html'))await page.waitForTimeout(1700);
      evidence[url]=await inspect();
      if(maps.some(m=>url===base+m)){
        const map=evidence[url].map=await page.evaluate(()=>({
          shared:!!document.querySelector('[data-claw-map]'),
          scripts:[...document.scripts].map(s=>s.getAttribute('src')).filter(Boolean).slice(-7),
          index:document.querySelector('[data-index]')?.getAttribute('data-index')||'',
          controls:[...document.querySelectorAll('button, input, select')].slice(0,15).map(e=>e.id||e.className||e.getAttribute('aria-label')||e.innerText.slice(0,40)),
          labels:document.body.innerText.split('\n').filter(s=>/\d/.test(s)).slice(0,4).map(s=>s.slice(0,100))
        }));
        if(aggregate)map.labels=[];
        if(['PathwayMech','HabitatMech'].includes(name)){
          const dest=page.locator('[data-claw-map] a[href*="records/"],[data-claw-map] a[href*="habitats/"]').first();
          await dest.waitFor({timeout:30000});
          map.destination=await dest.evaluate(a=>a.href);
          const r=await page.request.get(map.destination);
          map.status=r.status();
          assert.ok(map.shared && r.ok() && (await r.body()).length>800);
        }
      }
    }catch(e){evidence[url]={error:e.message.split('\n')[0].slice(0,130)}}
  }
  await checkTree(page);
  if(aggregate){
    seen.tree={status:seen.tree.status,selectionRestored:true};
  }
  await page.setViewportSize({width:390,height:844});
  const mobile=seen.mobile=[];
  const extraMobile=[entry.features.responsive.url];
  if(name==='CultureMech')extraMobile.push(base+'pages/media_growth_review.html');
  for(const url of [...new Set([site,listing,record,tree,...extraMobile,...maps.map(x=>base+x)])]){
    try {
      await go(url);
      await page.evaluate(()=>document.fonts.ready);
      mobile.push([url,...await page.evaluate(()=>[innerWidth,document.documentElement.scrollWidth,document.body.innerText.length])]);
    }catch(e){mobile.push([url,null,null,0]);}
  }
  await page.setViewportSize({width:1280,height:840});
  const blocked=[];
  await page.route('**/*',async r=>{
    if(['fetch','xhr'].includes(r.request().resourceType())||/\/data\.js($|\?)/.test(r.request().url())){blocked.push(r.request().url());await r.abort();}else await r.continue();
  });
  seen.failure=[];
  for(const url of [...new Set([listing,record,...maps.map(m=>base+m)])]){
    await page.goto(url,{waitUntil:'domcontentloaded',timeout:60000});
    await page.waitForTimeout(1200);
    if(url===listing&&await q.isVisible()){
      await q.fill(label,{timeout:3000}).catch(()=>{});
      await page.waitForTimeout(650);
    }
    const state=await page.evaluate(()=>document.body.innerText.split('\n').filter(s=>/fail|unavailable|cannot |could not|couldn't|error|unable |no data|load data|loading|try again/i.test(s)).slice(0,3).map(s=>s.slice(0,130)));
    seen.failure.push([url,blocked.length,...state]);
    blocked.length=0;
  }
  seen.pageErrors=errors.slice(0,8);
};
