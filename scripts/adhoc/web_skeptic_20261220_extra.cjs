// 2026-12-20 X-Mech feature review. Check specific published graph, navigation,
// overflow and map examples that need more than a default catalogue visit.
// Called by web_skeptic_20261220.cjs --extra. No remote writes.
const targets={
  AssayMech:["records/catalase-test/index.html"],
  AIMech:["aio/TrainingStrategy.html"],
  AntibioticMech:["antibacterial/avibactam.html"],
  CellStructureMech:["structures/appendage/archaeal_type_flagellum_motor.html"],
  CommunityMech:["communities/Kombucha_KMC_IMBG1_Fermentation_Community.html"],
  CultureMech:["../pages/media_growth_review.html"],
  DUFMech:["families/PF01207.html","families/PF01940.html"],
  HabitatMech:["habitats/aquatic-macrophyte-associated-environment-habitatmech-bacdive-38260eea00.html"],
  NaturalProductMech:["terpenoids/carotene.html","alkaloids/dehydrohistidyltryptophanyldiketopiperazine.html"],
  PathwayMech:["records/MetaCyc_PWY-6543.html"],
  TaxonMech:["taxon.html?id=NCBITaxon:562","taxon.html?id=NCBITaxon:2173"],
  TraitMech:["map.html","sequence-map.html","traits/metabolism/aerobic_respiration.html"],
  ProteinTraitsMech:["browse.html#record=MCSA%3A1"]
};
async function collect({page,url,name,base,open}){
  const report={examples:[]};
  if(name==="DUFMech")await page.locator("#theme-control").selectOption("dark");
  await page.setViewportSize({width:390,height:840});
  for(const target of targets[name]||[]){
    const route=new URL(target,url).href;
    await open(page,route);
    await page.waitForTimeout(/Taxon|ProteinTraits/.test(name)?4500:600);
    report.examples.push({route,...await page.evaluate(()=>{
      const all=s=>[...document.querySelectorAll(s)];
      const graphs=all("svg").filter(s=>s.querySelector("marker,[marker-end],.edge"));
      const figures=all("figure").filter(f=>f.querySelector('svg marker,svg [marker-end]'));
      const links=[...new Set([...figures,...graphs].flatMap(el=>[...el.querySelectorAll('a[href^="#"]')].map(a=>a.getAttribute("href"))))];
      return {width:document.documentElement.scrollWidth,
        theme:document.querySelector("#theme-control")?.value,
        headings:all("h1,h2,h3,h4").filter(h=>/evidence|mechanism|causal|diagram|graph|downstream/i.test(h.innerText)).map(h=>h.id||h.tagName).slice(0,10),
        arrows:graphs.map(g=>g.querySelectorAll("[marker-end],.edge").length),
        descriptions:graphs.map(g=>g.querySelector('desc')?.textContent?.slice(0,94)||null).slice(0,5),
        localLinks:links.length,valid:links.filter(link=>document.getElementById(link.slice(1))).length,
        hasEvidence:/evidence|citation|reference/i.test(document.body.innerText),
        evidenceAnchors:all("a[href]").filter(a=>/pubmed|doi\.org|evidence|reference/i.test(a.getAttribute("href"))).length};
    })});
  }
  if(name==="TraitMech"){
    for(const example of report.examples){
      delete example.headings;
      delete example.descriptions;
    }
  }
  if(name==="ProteinTraitsMech"){
    await open(page,new URL("browse.html",url).href);
    const category=page.locator('.facet-group[data-key="cat"] .facet-head');
    await category.waitFor({timeout:40000});
    report.values=await category.innerText();
    await category.press("Enter");
    await page.waitForTimeout(600);
    report.expanded=await category.getAttribute("aria-expanded");
    report.expandedWidth=await page.evaluate(()=>document.documentElement.scrollWidth);
    await open(page,new URL("browse.html#diagrams",url).href);
    await page.locator("#diagram-list-title").waitFor({timeout:40000});
    report.diagramLinks=await page.locator('#results a[href^="#record="]').count();
  }
  await page.setViewportSize({width:1280,height:860});
  if(name==="TaxonMech"){
    const browse=base.mechs[name].features.search.url.split("?")[0];
    await open(page,browse);
    const domain=page.locator("#taxon-domain-filter");
    const counts=()=>page.evaluate(()=>document.body.innerText.match(/[\d,]+ of [\d,]+ records match/)?.[0]);
    // The static controls exist before the dynamic browser is ready.
    const ready=page.locator("#taxon-dynamic-pages");
    await ready.waitFor({timeout:90000});
    await domain.selectOption("BACTERIA");
    await page.waitForTimeout(700);
    report.domain={value:await domain.inputValue(),selection:await counts(),url:page.url()};
    await page.goto("about:blank");
    await open(page,report.domain.url);
    await ready.waitFor({timeout:90000});
    report.domain.reloaded=await counts();
    report.domain.restored=await domain.inputValue();
  }
  if(name==="HabitatMech"||name==="AntibioticMech"||name==="PathwayMech"){
    const browse=base.mechs[name].features.search.url.split("?")[0];
    await open(page,browse);
    if(name==="PathwayMech"){
      report.strips=await page.locator(".content-vector[aria-label]").count();
      report.example=await page.locator(".content-vector").first().getAttribute("aria-label");
      const enabled=page.locator('[data-content-filter]:has(option[value="unassessed"]:enabled)');
      report.unassessedFields=await enabled.evaluateAll(els=>els.map(el=>el.id));
      if(report.unassessedFields.length){
        const field=enabled.first();
        await field.evaluate(el=>{if(el.closest("details"))el.closest("details").open=true;});
        await field.selectOption("unassessed",{force:true});
        report.unassessed=await page.locator(".content-vector:visible").count();
      }
    }else{
      const habitat=name==="HabitatMech";
      await page.locator(habitat?"#browse-q":"#q").fill(habitat?"water":"antibiotic");
      const strips=page.locator(".mech-content-strip:visible");
      const more=page.locator(habitat?"#global-more":"#content-more");
      await strips.first().waitFor();
      await page.waitForTimeout(500);
      report.first=await strips.count();
      report.more=await more.isVisible();
      if(report.more)await more.press("Enter");
      report.expanded=await strips.count();
    }
  }
  const modes={
    HabitatMech:["text-map/"],
    PathwayMech:["map.html","sequence-map.html?mode=pathways","sequence-map.html?mode=proteins"]
  };
  if(modes[name]){
    report.maps=[];
    for(const path of modes[name]){
      const route=new URL(path,url).href;
      await open(page,route);
      const entry=page.locator(name==="HabitatMech"?'[data-claw-map] a[href*="/habitats/"]':"[data-map-point] a[href]").first();
      await entry.waitFor();
      const dest=await entry.evaluate(e=>e.href);
      const state=await page.evaluate(()=>({
        point:document.querySelector("[data-map-point]")?.getAttribute("data-map-point"),
        index:document.querySelector("[data-index]")?.getAttribute("data-index"),
        mode:[...document.querySelectorAll('select')].map(e=>e.value).filter(v=>["proteins","pathways"].includes(v)),
        color:getComputedStyle(document.body).backgroundColor,
        summary:document.body.innerText.split("\n").filter(v=>/\bshown\b/.test(v)).map(t=>t.slice(0,90)).slice(0,2)
      }));
      const [response]=await Promise.all([page.waitForResponse(r=>r.url().split("#")[0]===dest.split("#")[0]),entry.press("Enter")]);
      await page.waitForURL(dest);
      report.maps.push({route,...state,dest,status:response.status(),title:await page.title()});
    }
  }
  return report;
}
module.exports=collect;
