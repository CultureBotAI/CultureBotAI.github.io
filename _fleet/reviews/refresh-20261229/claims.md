# Source checks for the December 29 refresh

The [Git object comparison](claims.json) checks the 16 catalogues against
[the previous hub](https://github.com/CultureBotAI/CultureBotAI.github.io/commit/d1abbeefd8cf959d15094068502bf90687854a7c).
Five heads advanced. Only ProteinTraitsMech changed a directory measured by the census.
The other eleven repositories still used their December 20 revisions.

| Catalogue | Evidence at the new revision | Effect on the page |
|---|---|---|
| [ProteinTraitsMech](https://github.com/CultureBotAI/proteintraitsmech/compare/d3cbb624da941fd774ee191ca3f65a02e89f22b4...3153e1bf719d75d3d70fdae62fb34c2adf213278) | The [ATP synthase example](https://github.com/CultureBotAI/proteintraitsmech/blob/3153e1bf719d75d3d70fdae62fb34c2adf213278/data/traits/sequence/active_site/interpro/atp-synthase-f0-complex-subunit-a-active-site-ipr023011.yaml#L80-L82) includes `uniprot_release: "2026_03"`, `sequence_version: 1` and a sequence checksum. | Across 622 existing files the diff added 622 sets of these fields and five reference lines. The catalogue still has 429,421 records. The added Pfam values in the occurrence schema concern a separate inventory. |
| [CellStructureMech](https://github.com/CultureBotAI/CellStructureMech/compare/570b7a29f6296b6eda9fdb8e1fecac864c479858...7e278cdc19d4a31c731dcc4d8e042231f2930e3b) | Updated embedding map and styles. | The structures directory is unchanged at 1,022 records. |
| [CultureMech](https://github.com/CultureBotAI/CultureMech/compare/3d84470ad97751a3003a76ec968cbaa0ed969646...5430a6f98c45d75cc277b24e85f0d3632e334b97) | Updated map template. The [growth review](https://culturebotai.github.io/CultureMech/pages/media_growth_review.html) identifies the normalized corpus by commit. | The census counts 6,325 merged recipes. The browser also reports 15,915 normalized entries. |
| [HabitatMech](https://github.com/CultureBotAI/HabitatMech/compare/9fcb3683a8218d62d9463a99a01093183e532109...e7bb8a4764bf1c35512184d2ff287263283071ef) | Updated the published text-map bundle. | The 3,220 habitats and their record status counts are unchanged. |
| [PathwayMech](https://github.com/CultureBotAI/PathwayMech/compare/cc9ffe2e5b516fff391e45478a41bce7e259b1f6...400368900a1dff93efa5bab97f8829e9118f2f9d) | Map staging changed. The [text map](https://culturebotai.github.io/PathwayMech/pages/map.html) shows its source release. | The census counts all 330 pathways. The text map plots 270 of them. |

## Links and interpretation

The template and graph identify the same 63 directed pairs. The comparison checked
267 source citations and found no changed target files or moved lines. All 13
kg-microbe relationships retain their earlier scope. The license files checked at
the catalogue pins did not change.

The committed [cross-Mech inventory](https://github.com/CultureBotAI/proteintraitsmech/tree/3153e1bf719d75d3d70fdae62fb34c2adf213278/data/cross_mech)
is a separate snapshot. Its 2,602 proteins include 958 with qualified examples, 648
with legacy examples only and 996 discovery-only entries. Those counts describe
the inventory, not a fresh classification of every protein after the sequence edits.

The deployed [EdgeMech scope document](https://github.com/CultureBotAI/EdgeMech/blob/0a3d6d72becb31c877ddc320097b98bb0570c087/docs/public-sample-browser.md#L3)
describes a “10,000-occurrence sample”. The sample stays outside the catalogue
census. The [site audit](../../data/site_audit.json) records the count sources,
their hashes and the Git revisions. The [browser review](../site-features-20261229/README.md)
uses the revisions served by GitHub Pages.
