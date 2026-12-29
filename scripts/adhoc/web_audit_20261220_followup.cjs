// X-Mech audit follow-ups, 2026-12-20. Exercises candidate discrepancies
// from the initial browser samples and returns observations for the receipt.
// Invoked with --followup by web_audit_20261220.cjs on one named site.
const assert=require('node:assert/strict');
module.exports=async ({page,entry,name,site,listing,record,tree})=>{
  const base='https://culturebotai.github.io/'+entry.repository.split('/').pop()+'/';
  const result={};
  async function open(url) {
    const r=await page.goto(url,{waitUntil:'domcontentloaded',timeout:50000});
    assert.ok(!r || r.ok(),url);
    await page.waitForTimeout(1150);
  }
  if(['AIMech','HabitatMech'].includes(name)){
    // The previous audit identified a specific overflowing detail outside
    // the primary sample. Check that same page directly.
    const extra=entry.features.responsive.url;
    await page.setViewportSize({width:390,height:844});
    await open(extra);
    await page.evaluate(()=>document.fonts.ready);
    result.mobile=[[extra,...await page.evaluate(()=>[innerWidth,document.documentElement.scrollWidth,document.body.innerText.length])]];
    await page.setViewportSize({width:1280,height:844});
  }
  if(name==='HabitatMech'){
    await open(base+'pages/text-map/');
    const target=page.locator('[data-claw-map] a[href*="habitats/"]').first();
    await target.waitFor({timeout:30000});
    const href=await target.evaluate(a=>a.href);
    const response=await page.request.get(href);
    assert.ok(response.ok()&&(await response.body()).length>500);
    result.mapNavigation={href,status:response.status()};
    await open(listing);
    const q=page.locator('#browse-q');
    await q.fill('water');
    await page.waitForTimeout(2900);
    const statuses=()=>page.locator('[role=status],[aria-live=polite]').allInnerTexts();
    result.large=await statuses();
    await page.locator('#browse-reset').press('Enter');
    await page.waitForTimeout(350);
    result.afterReset=await q.inputValue();
    await page.route('**/*',r=>['fetch','xhr'].includes(r.request().resourceType())?r.abort():r.continue());
    await open(listing);
    await q.fill('marine sediment');
    await page.waitForTimeout(1500);
    result.failed=await statuses();
  }
  if(['AntibioticMech','NaturalProductMech'].includes(name)){
    const sequence=base+'pages/sequence-map.html';
    await page.route('**/*',r=>['fetch','xhr'].includes(r.request().resourceType())?r.abort():r.continue());
    await open(sequence);
    const state=async()=>page.locator('#seq-status,#seq-search-count').allInnerTexts();
    result.before=await state();
    await page.locator('#seq-search').fill('query');
    await page.waitForTimeout(470);
    result.after=await state();
  }
  if(name==='CommunityMech'){
    await open(entry.features.cross_mech_links.url);
    const urls=await page.evaluate(()=>[...new Set([...document.links].map(a=>a.href)
      .filter(h=>h.startsWith('https://culturebotai.github.io/TaxonMech/taxa/')||h.startsWith('https://culturebotai.github.io/CultureMech/pages/normalized/')))]);
    result.destinations=[];
    for(const n of ['TaxonMech','CultureMech']){
      const url=urls.find(u=>u.includes('/'+n+'/'));
      if(url)result.destinations.push([url,(await page.request.get(url)).status()]);
    }
  }
  if(name==='CofactorMech'){
    await open(listing);
    const f=page.locator('#category');
    await f.selectOption({index:1});
    await page.waitForTimeout(520);
    const q=page.locator('#query');
    await q.fill('a');
    await page.waitForTimeout(520);
    result.filtered={url:page.url(),category:await f.inputValue(),query:await q.inputValue()};
    await page.reload();
    result.restored={url:page.url(),category:await f.inputValue(),query:await q.inputValue()};
    assert.deepEqual(result.filtered,result.restored);
  }
  if(name==='ProteinTraitsMech'){
    await page.setViewportSize({width:390,height:844});
    await open(listing);
    const categories=page.locator('.facet-head').filter({hasText:/Show all \(63\)/i}).first();
    await categories.press('Enter',{timeout:12000});
    await page.locator('.facet-head[aria-expanded=true]').first().waitFor({timeout:4000});
    await page.evaluate(()=>document.fonts.ready);
    result.mobile=[[listing,...await page.evaluate(()=>[innerWidth,document.documentElement.scrollWidth,document.body.innerText.length])]];
    result.opened='63 categories';
  }
  if(name==='PathwayMech'){
    await open(listing);
    const colors=()=>page.evaluate(()=>[document.documentElement.dataset.theme??null,getComputedStyle(document.body).backgroundColor,getComputedStyle(document.body).color]);
    result.beforeSwitch=await colors();
    await page.locator('#theme-toggle').press('Enter');
    await page.waitForTimeout(550);
    result.afterSwitch=await colors();
    await open(record);
    result.record=await colors();
  }
  if(name==='TaxonMech'){
    await open(listing);
    await page.locator('#taxon-dynamic-pages').waitFor({state:'visible',timeout:90000});
    const controls=['domain','rank','source'].map(id=>page.locator('#taxon-'+id+'-filter'));
    const selected=async()=>Promise.all(controls.map(s=>s.inputValue()));
    for(const control of controls){
      await control.selectOption({index:1});
      await page.waitForTimeout(900);
    }
    result.filtered={url:page.url(),selection:await selected()};
    await page.reload({waitUntil:'domcontentloaded'});
    await page.locator('#taxon-dynamic-pages').waitFor({state:'visible',timeout:90000});
    result.restored={url:page.url(),selection:await selected()};
    assert.ok(result.filtered.selection.every(Boolean));
  }
  if(name==='DUFMech'){
    await open(listing);
    const q=page.locator('#family-query');
    result.familyCounts={};
    for(const [key,value] of [['id','PF04149'],['empty','zzzzzHubZero20261220'],['cleared','']]){
      await q.fill(value);
      await page.waitForTimeout(830);
      result.familyCounts[key]=await page.locator('#family-count').innerText();
    }
  }
  assert.ok(Object.keys(result).length,'Missing follow-up plan');
  return result;
};
