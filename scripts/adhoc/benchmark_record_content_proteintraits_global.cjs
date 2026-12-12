// Compare a full-corpus native search and two identifier-prefix queries on all
// 73 sharded ProteinTraitsMech listings, PR #1565 and fleet #664, 2026-12-12.
const category = require('./benchmark_record_content_proteintraits.cjs');

module.exports = {
  ...category,
  entry: 'browse.html#q=ECOD%3A&sort=label',
  scope: 'All 429,421 published records queried across 73 native listing shards, sorted by the native label control, first 60 results visible.',
  allListings: true,
  expectedInitialMatches: 45113,
  expectedReadyFiles: {pattern: '/data/records\\.[^/]+\\.json$', count: 73},
  provenance: {
    ...category.provenance,
    baselineBuild: 'Original build_docs_index.py on the identical local traits, registry and mapping inputs. Baseline manifest checked against the published Pages manifest.',
    sourceTraitsTree: '47eda43e45c40963b11bf06e3a940b2b99a0c768',
    pagesDeployment: '4aa3be57dd9c0996cd065e2db89c57dd0db47c14',
  },
  queries: [
    { value: 'CATH:1.10', expected: 1423, firstIncludes: 'CATH:1.10.10.570', firstLinkIncludes: '#record=CATH%3A1.10.10.570' },
    { value: 'ECOD:', expected: 45113, firstIncludes: 'ECOD:T.304.48.2', firstLinkIncludes: '#record=ECOD%3AT.304.48.2' },
  ],
};

// Read the complete native listing to reproduce the two fixture counts and
// first record links independently of the browser's render loop.
if (require.main === module) {
  const fs = require('node:fs');
  const path = require('node:path');
  const root = process.argv[2];
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'facets.json')));
  const matches = module.exports.queries.map(() => []);
  for (const shard of manifest.shards) {
    for (const row of JSON.parse(fs.readFileSync(path.join(root, shard.file)))) {
      const terms = [row.id, row.label, row.def, ...(row.syn || []), ...(row.chem || []), ...(row.chemx || [])]
        .filter(Boolean).map(term => term.toLowerCase());
      module.exports.queries.forEach(({value}, i) => {
        if (terms.some(term => term.includes(value.toLowerCase()))) matches[i].push([row.label || row.id, row.id]);
      });
    }
  }
  for (const rows of matches) {
    rows.sort((a, b) => a[0].localeCompare(b[0]));
    const first = rows.filter(row => row[0].localeCompare(rows[0][0]) === 0);
    console.log(JSON.stringify({matched: rows.length, first}));
  }
}
