// Measure the native 64-record category and two identifier-prefix queries in
// the published ProteinTraitsMech browser and PR #1565, 2026-12-12.
module.exports = {
  entry: 'browse.html#cat=STRUCT_ARCHITECTURE',
  scope: 'First 60 of 64 STRUCT_ARCHITECTURE records and two searches within that category. Both releases contain 429,421 records.',
  provenance: {
    baseline: {
      browserCommit: '9417f9784445fd6683823daeadc3565e34161644',
      publicDataRoot: 'https://culturebotai.github.io/proteintraitsmech/data/',
      files: {
        'facets.json': '9769edc12044ae4a9cc171921cf49eb768dad1529964f7a373fab6cb304bd521',
        'records.STRUCTURE.STRUCT_ARCHITECTURE.json': '9eaaead468e17f4d9bd8e433371a4cd1054fe9c5ebbe7823a3bdfc7c650c5d28',
      },
    },
    candidate: {
      browserCommit: 'dd9e6d558502f8dd0cb3d28cd63c0673c2957603',
      sourceTraitsTree: '47eda43e45c40963b11bf06e3a940b2b99a0c768',
      files: {
        'facets.json': 'b4f75ccb357d3ddab95f8b5f0771e8a188f7fbc99b8322915107abdb2b71586e',
        'records.STRUCTURE.STRUCT_ARCHITECTURE.json': '5ead87893094e7d5a24f0232926b716589a428c5abb9941dd08e661047fabd9f',
      },
    },
  },
  readySelector: '#facet-scroll .facet-head[role="button"]',
  rowsSelector: '#results .card',
  querySelector: '#q',
  statusSelector: '#results .results-header .summary',
  countPattern: '([\\d,]+)\\s+records?\\b',
  minReadyRows: 60,
  expectedInitialMatches: 64,
  queries: [
    { value: 'CATH:', expected: 43, firstIncludes: 'CATH:1.10', firstLinkIncludes: '#record=CATH%3A1.10' },
    { value: 'ECOD:', expected: 21, firstIncludes: 'ECOD:A.a-b-barrels', firstLinkIncludes: '#record=ECOD%3AA.a-b-barrels' },
  ],
};
