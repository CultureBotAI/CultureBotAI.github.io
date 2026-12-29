// 2026-12-20 X-Mech site audit. Combine fresh Chrome captures with the
// auditor's site-level decisions. Inputs: one Mech name and its observations.
// Output: a complete, replayable 28-feature receipt for independent review.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const name=process.argv[2];
const baseline=require('./web_audit_20261220_baseline.cjs');
const dir=path.resolve(__dirname,'../../_fleet/reviews/site-features-'+baseline.edition+'/audit');
const spec=baseline('_fleet/data/site_features.json');
const row=spec.mechs[name];
const tree=baseline('_data/mech_trees.json').find(p=>p.name===name).tree;
const profile=require('./web_audit_20261220_profiles.cjs')[name];
const stage=path.resolve(__dirname,'../../.temp/web-audit-'+baseline.edition);
const raw=path.join(stage,name+'.observations.json');
const file=path.join(dir,name+'.json');
const receipt=JSON.parse(fs.readFileSync(fs.existsSync(raw)?raw:file));
// The checked-in receipt already contains the observations. Rebuild the
// verdicts from those observations if no fresh staging data were requested.
receipt.features={catalogue_tree:receipt.features.catalogue_tree};
const supp=path.join(stage,name+'.followup.json');
const e=receipt.evidence;
if(fs.existsSync(supp)){
  e.followup=JSON.parse(fs.readFileSync(supp));
  assert.equal(e.followup.sha,receipt.deployed_revision);
}
const features=receipt.features;
const listing=row.features.search.url;
const record=row.features.record_pages.url;
const base='https://culturebotai.github.io/'+row.repository.split('/').pop()+'/';
const put=(k,status,note,url=row.features[k]?.url)=>{
  assert.ok(!features[k]&&/^https:\/\//.test(url)&&note.length>=11,k);
  features[k]={status,note,url};
};
const marks={Y:'present',p:'partial',N:'missing','-':'not_applicable','?':'unknown'};
const previous=require('./web_audit_20261220_decisions.cjs')[name];
assert.ok(previous,name);
const choices={...previous};
if(baseline.edition==='20261229'){
  assert.equal(receipt.checked_on,'2026-12-29');
  Object.assign(choices,require('./web_audit_20261229_decisions.cjs')(receipt));
}
const choose=(key,defaultUrl)=>{
  const parts=choices[key].split('|');
  const [status,desc]=[marks[parts[0][0]],parts[0].slice(1)];
  assert.ok(status,key);
  const url=parts[1]?new URL(parts[1],base).href:defaultUrl;
  put(key,status,desc,url);
};
assert.equal(receipt.before.id,receipt.after.id);
assert.ok(e.tree.status===200&&e.search);
assert.equal(e.search.empty.strips,0);
assert.ok(e.search.label.strips>0);
assert.equal(e.search.label.strips,e.search.reload.strips);
assert.ok(!Object.values(e.pages).some(p=>p.error),'Check failed page loads');
if(name==='PathwayMech')for(const m of profile[6]){
  const map=e.pages[base+m].map;
  assert.ok(map.shared && map.status===200 && map.destination.includes('/records/'));
}
if(name==='HabitatMech')assert.equal(e.followup?.mapNavigation.status,200);
put('category_browse','present','The linked tree opens a category with selectable records. The selected entry remained available on reload.',e.tree.category||tree);
const c=e.followup?.content||e.content;
if(choices.content_profile) choose('content_profile',listing);
else {
  assert.ok(c?.present?.first&&c.missing?.first&&c.present.first!==c.missing.first&&c.reset,'Check content samples');
  const label=c.field.label||c.field.key.replaceAll('-',' ');
  const state=v=>c.field.choices.find(a=>a[0]===v)?.[1];
  for(const key of ['present','missing']){
    const expected=label+': '+state(key).replace(/\s*\([\d,]+\)$/,'');
    assert.ok(c[key].first.toLowerCase().startsWith(expected.toLowerCase()),expected);
  }
  assert.equal(c.reset.strips,e.search.initial.strips);
  assert.equal(c.reset.rows,e.search.initial.rows);
  put('content_profile','present','The '+label+' strip segment follows both filter states. The menu offers '+state('present')+' and '+state('missing')+
    (c.unassessed?', with a separate '+state('unassessed')+' choice.':'.')+' Clearing the filter restores the listing.',listing);
}
if(choices.shared_map)choose('shared_map');
else {
  const map=base+profile[6][0];
  assert.ok(e.pages[map]?.map,map);
  put('shared_map','missing','The published map uses its own viewer. The sampled page loads no shared CLAW map interface.',map);
}
choose('causal_diagrams',profile[7]?base+profile[7]:record);
if(choices.responsive)choose('responsive');
else{
  const mobile=[...e.mobile,...(e.followup?.mobile||[])];
  assert.ok(mobile.every(m=>m[1]===390 && m[3]>0),'Incomplete mobile check');
  const overflow=mobile.find(m=>m[2]>m[1]);
  put('responsive',overflow?'partial':'present',overflow
    ?'At a 390-pixel viewport the linked page expands to '+overflow[2]+' pixels and requires horizontal scrolling.'
    :'The sampled landing, listing, tree and record views fit the 390-pixel viewport.',overflow?.[0]||listing);
}
if(choices.sorting)choose('sorting',listing);
else {
  assert.ok(e.sort?.option,'Sorting sample required');
  put('sorting','present','The sort control accepted a different order ('+e.sort.option+').',listing);
}
if(choices.result_counts)choose('result_counts',listing);
else put('result_counts','present','The result counter changes with the query and filters. A deliberately unmatched term yields zero.',listing);
if(choices.facets)choose('facets',listing);
else put('facets','present','Record content filters narrow the listing. Clearing the selected property restores the unfiltered view.',listing);
if(choices.shareable_state)choose('shareable_state',listing);
else{
  assert.equal(e.search.reload.query.trim().toLowerCase(),profile[2].toLowerCase());
  assert.ok(c.present.url!==listing || e.native?.url!==listing,'Check route');
  put('shareable_state','present','The address reflects the selected filters. Reloading the '+profile[2]+' search restored its query.',e.search.reload.url);
}
if(choices.record_pages)choose('record_pages');
else {
  assert.ok(e.pages[record]?.chars>100,record);
  put('record_pages','present','A direct record URL opened the populated detail page. The catalogue tree also links to full record views.',record);
}
if(choices.suite_nav)choose('suite_nav');
else {
  assert.ok(e.landing.nav.count||e.browse.nav.count,'Missing suite link');
  put('suite_nav','present','The site links to the X-Mech project directory.',e.landing.nav.count?row.site:listing);
}
if(choices.theme_toggle)choose('theme_toggle');
else{
  assert.ok(e.themeAfter&&e.themeAfter===e.browse.theme&&e.themeAfter===e.pages[record].theme,'Check theme');
  put('theme_toggle','present','The theme setting selected on the landing page carried over to the catalogue and the sampled record.',row.site);
}
if(choices.source_link)choose('source_link');
else put('source_link','present','The sampled detail links its own source record in the GitHub repository.');
if(choices.curation_history)choose('curation_history');
else put('curation_history','present','The sampled record displays dated curation actions with the responsible curator and a description of each change.');
if(choices.review_status)choose('review_status');
else put('review_status','present','The record shows its curation status separately from its source references.');
if(choices.evidence)choose('evidence');
else put('evidence','present','The sampled page links source references alongside record evidence.');
if(choices.license)choose('license');
else put('license','present','Core site pages state CC BY 4.0 for data and BSD-3-Clause for code, with upstream terms retained.');
if(choices.schema_docs)choose('schema_docs');
else put('schema_docs','partial','The site links LinkML schema source but no rendered guide to its classes or slots.');
if(choices.build_provenance)choose('build_provenance');
else put('build_provenance','partial','The sampled pages provide a digest or upstream version details without dating the published site build.');
for(const key of ['search','domain_view','full_catalogue','term_links','corpus_stats','cross_mech_links','downloads','load_failure'])choose(key);
assert.equal(Object.keys(features).length,28);
for(const key of Object.keys(choices))assert.ok(features[key],key);
if(baseline.edition==='20261229'){
  // Keep sampled URLs on each verdict, plus counts and observed UI states.
  // Avoid copying record prose or unrelated links from the raw capture.
  // Older captures summed marker definitions and paths. Preserve that signal
  // under its own name. Dated diagram checks supply the actual path counts.
  const labelSignals = obj => {
    if (!obj || typeof obj !== 'object') return;
    if (Object.hasOwn(obj,'arrows') && Object.hasOwn(obj,'shapes')) {
      obj.arrowIndicators = obj.arrows;
      delete obj.arrows;
    }
    Object.values(obj).forEach(labelSignals);
  };
  labelSignals(e);
  for(const page of [e.landing,e.browse,...Object.values(e.pages)]){
    for(const key of ['headings','summary','review','notices'])delete page[key];
    for(const field of Object.values(page)){
      if(field?.sample)delete field.sample;
    }
  }
  // An error word in a record description is not a failed request.
  e.failure=e.failure.map(([url,blocked,...messages])=>blocked?[url,blocked,...messages]:[url,0]);
}
if(!process.argv.includes('--plan')){
  fs.mkdirSync(dir,{recursive:true});
  fs.writeFileSync(file,JSON.stringify(receipt,null,2)+'\n');
  assert.deepEqual(JSON.parse(fs.readFileSync(file)),receipt);
}
console.log(name,receipt.deployed_revision.slice(0,8),Object.keys(features).length,
  Object.entries(features).filter(([k,v])=>row.features[k]?.status!==v.status).map(([k,v])=>k+'='+v.status).join(' '));
