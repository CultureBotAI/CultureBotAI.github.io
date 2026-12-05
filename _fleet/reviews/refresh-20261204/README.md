# December 2026 corpus refresh

The sixteen corpus repositories and CLAW were pinned on December 5 at 07:42 UTC
(December 4 in California). The [live-source audit](../../data/site_audit.json)
records each repository revision, headline count and source digest.
The [before-and-after comparison](comparison.md) covers the census, graph and
repository statistics. The [browser review](../site-features-20261204/README.md)
records the nine deployments checked after the November 19 baseline.

| Published claim | Current evidence |
| --- | --- |
| AIMech has 1,932 concepts, including 1,490 maintained and 442 imported. | [Pinned record inventory](https://github.com/CultureBotAI/AIMech/tree/7ea64992ae0eda4813e7855f4bf26510f4b0dc30/data) and [browser counts](../site-features-20261204/AIMech-counts.json) |
| PathwayMech has 285 pathways, 106 taxa, 14,871 mechanistic edges and 5,948 distinct reference IDs. | [Pinned record recount](secondary-fleet.json) and [published browser and KGX evidence](../site-features-20261204/PathwayMech-counts.json) |
| TaxonMech and HabitatMech share 16 causal-graph node types. | [TaxonMech schema](https://github.com/CultureBotAI/TaxonMech/blob/112cd752949da0fbb18cdfdeb1663b5dc5514c8f/src/taxonmech/schema/taxonmech.yaml) and [HabitatMech schema](https://github.com/CultureBotAI/HabitatMech/blob/cb7e16bb2ff939306cced3a618deeb3ed50cd035/src/habitatmech/schema/habitatmech.yaml) |
| Nineteen CellStructureMech writer scripts use both shared curation helpers. | [Pinned scripts](https://github.com/CultureBotAI/CellStructureMech/tree/e3dfd6825d4f452a5381eb843f3371bad1db6819/scripts) |
| MediaIngredientMech’s public ingredient IDs and ChEBI mapping subjects now use permanent seven-digit IDs. The existing CommunityMech consumer still keys the lookup by filename. | [Ingredient browser checks](../site-features-20261204/MediaIngredientMech-counts.json) and the implementation links in the hub’s cross-reference table |
| EdgeMech publishes a browser for a sample of 10,000 release-edge occurrences. | [EdgeMech repository at its deployed revision](https://github.com/CultureBotAI/EdgeMech/tree/a81a9a29e2d5eda1cf705d7336aed6d2515c80b4#public-sample-browser) |

The graph and list contain 63 directed cross-references with 54 distinct evidence
URLs. Thirteen entries pointed to source files that changed between pins. Their
supporting passages were checked and line anchors updated against the new
revision. The 56 distinct published-site links in the template at the start of
the refresh returned HTTP 200. The new EdgeMech sample link was checked separately.

The snapshot canary checked out AssayMech and persisted a census of its nine
records. An independent PathwayMech recount produced the quantities above
before the secondary counters ran across the selected corpora. Reproduce the
aggregate counts with `scripts/adhoc/count_secondary_20261109.py --snapshot SNAP
--output-dir OUT` and the source-link checks with
`scripts/adhoc/audit_hand_claims_20261109.py --snapshot SNAP --output-dir OUT --links`
from the pre-refresh revision with the new snapshot and the output-directory
options from this change.
