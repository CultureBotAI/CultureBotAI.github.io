// 2026-12-20 X-Mech review PR. Read the live landing pages cited in the
// matrix. Print the headline text for manual comparison with the large
// cards. No record identifiers or names are read out for TraitMech.
const {execFileSync}=require("node:child_process");
const path=require("node:path");
const assert=require("node:assert/strict");
const root=path.resolve(__dirname,"../..");
const baseline=JSON.parse(execFileSync("git",["show","039e1672dd4d60f015b0307c4f216e39a7289522:_fleet/data/site_features.json"],{cwd:root}));
// One shell per distinct map document. PTM tabs and CultureMech hash modes
// share a document. A positive marker requires the separate navigation test.
const mapPages={
  AIMech:["map.html","graph.html"],
  AntibioticMech:["map.html","chemical-map.html","sequence-map.html"],
  AssayMech:[],
  CMMMech:["map.html","graph.html"],
  CellStructureMech:["embedding-map.html","sequence-map.html"],
  CofactorMech:[],
  CommunityMech:["text_map.html","community_umap.html","sequence_map.html","community_graph.html"],
  CultureMech:["text_map.html","ingredient_umap.html","umap.html","umap_graph.html"],
  DUFMech:["map.html","sequence-map.html"],
  HabitatMech:["text-map/"],
  MediaIngredientMech:["text_map.html","ingredient_umap.html","ingredient_graph.html"],
  NaturalProductMech:["map.html","chemical-map.html","sequence-map.html"],
  PathwayMech:["map.html","sequence-map.html"],
  ProteinTraitsMech:["map.html"],
  TaxonMech:["map.html"],
  TraitMech:["map.html","sequence-map.html","graph.html","umap.html"]
};
const read=url=>execFileSync("curl",["-fsS","--max-time","60",url],{encoding:"utf8",maxBuffer:64*1024*1024});
for(const name of process.argv.slice(2).filter(v=>!v.startsWith("--"))){
  const url=baseline.mechs[name].site;
  assert.equal(new URL(url).origin,"https://culturebotai.github.io");
  console.log(name,url);
  if(process.argv.includes("--maps")){
    for(const file of mapPages[name]){
      const map=new URL(file,url).href;
      if(process.argv.includes("--plan")){console.log(map);continue;}
      const html=read(map);
      assert.ok(/<html/i.test(html));
      const claw=/data-claw-map/i.test(html)||(/data-index=/i.test(html)&&/data-record-root=/i.test(html));
      console.log(map,claw?"CLAW marker":"no CLAW marker");
    }
    continue;
  }
  if(process.argv.includes("--plan"))continue;
  const html=read(url);
  const text=html.replace(/<(script|style|svg)\b[\s\S]*?<\/\1>/gi," ")
    .replace(/<[^>]*>/g," ").replace(/\s+/g," ").trim();
  assert.ok(text.length>100);
  // Never print free text from this page, including search suggestions.
  if(name==="TraitMech")console.log(["1,162","1,130","97.2%"].filter(n=>text.includes(n)));
  else console.log(text.slice(0,Number(process.env.EXCERPT||1250)));
}
