// X-Mech refresh, 2026-12-29. Read the first Chrome audit capture and
// return the specific changes to the December 20 feature judgments.
const assert=require('node:assert/strict');
function connections(sample) {
  const {graphs}=require('../../_fleet/reviews/site-features-20261229/verify-Diagram'+sample+'.json');
  assert.equal(graphs.length,1);
  assert.ok(graphs[0].paths>0 && graphs[0].width>0);
  return graphs[0].paths;
}
module.exports=({name,evidence:e,deployed_revision:sha})=>{
  if(name==='ProteinTraitsMech'){
    return {causal_diagrams:`YMCSA:1 shows ${connections('Protein')} directed edges alongside supporting evidence. The diagram catalogue links seven records.`};
  }
  if(name==='TraitMech'){
    return {causal_diagrams:`YThe aerobic respiration diagram shows ${connections('Trait')} directed edges and the Wood–Ljungdahl diagram shows ${connections('Wood')}. Both records link to evidence.`};
  }
  if(name==='CultureMech'){
    const url='https://culturebotai.github.io/CultureMech/pages/media_growth_review.html';
    const lines=e.buildEvidence ?? e.pages[url].summary.slice(0,2);
    assert.ok(lines[0].includes('Generated 2026-12-29'));
    assert.ok(lines[1].includes('Normalized corpus snapshot: '+sha));
    e.buildEvidence=lines;
    return {build_provenance:'YThe growth evidence report dates its generation and identifies the normalized corpus by the full commit matching the deployed site.|'+url};
  }
  if(name==='PathwayMech'){
    const url='https://culturebotai.github.io/PathwayMech/pages/map.html';
    const line=e.buildEvidence ?? e.pages[url].summary.find(text=>text.includes('Source release '+sha));
    assert.ok(line?.includes('Source release '+sha));
    e.buildEvidence=line;
    return {
      build_provenance:'YThe text map names the full source revision, matching the published site commit.|'+url,
      causal_diagrams:`YThe PWY-6543 diagram shows ${connections('MetaCyc')} directed edges and the GO:0036040 diagram shows ${connections('GO')}. Links lead to component and mechanism evidence.`
    };
  }
  return {};
};
