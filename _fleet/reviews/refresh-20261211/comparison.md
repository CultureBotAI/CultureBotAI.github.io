# December 11 refresh comparison

Compared with hub main at `041d2ab1ea051f8a963f0a94abbd96052e6f0934`.

| Measure | December 5 | December 11 | Change |
| --- | ---: | ---: | ---: |
| Headline records | 1,088,133 | 1,088,319 | +186 |
| Canonical records | 1,088,170 | 1,088,356 | +186 |
| Merged PRs | 8,483 | 8,507 | +24 |
| Vocabularies | 163 | 163 | +0 |
| Populated Mech vocabulary cells | 357 | 362 | +5 |
| Mech pairs sharing indexed terms | 79 | 80 | +1 |
| Shared terms summed over Mech pairs | 54,547 | 55,684 | +1,137 |

The corpus total includes 37 CommunityMech isolate records in addition to its 512 published communities. The merged-PR total includes CLAW and the hub.

| Mech | Canonical records (previous → current) | Reviewed (previous → current) | Merged PRs (previous → current) | Frozen revision |
| --- | ---: | ---: | ---: | --- |
| HabitatMech | 3,209 | 1,301 | 1,132 → 1,133 | `39384059ac5cb99733be91b58f54c837d5dc6c85` |
| CommunityMech | 549 | — | 795 | `a8b26a5196e7652b88009087750fd0b594fdbaca` |
| TraitMech | 1,130 → 1,162 | 427 | 1,129 → 1,130 | `7e2fc591a322e19a40533d136323c3d3f1cb97e3` |
| PathwayMech | 285 → 330 | — | 358 → 362 | `93e0c3e1c4833e39862c9957e8353dcdb845ef5a` |
| CellStructureMech | 1,022 | 0 | 1,149 | `e3dfd6825d4f452a5381eb843f3371bad1db6819` |
| ProteinTraitsMech | 429,421 | 39,591 | 509 → 519 | `b9b0b3836dde9fa7731f1f21c1c04421041f1697` |
| DUFMech | 8,296 | — | 105 | `8b52214b7e3f0be0765088c8b58538ba43fce49c` |
| NaturalProductMech | 3,136 | 20 | 632 | `fb633bbe28a4a74e2916a8fb9cf572b98505312b` |
| AntibioticMech | 3,125 | 174 | 742 | `7e3b84e227dc09a7cd2125e8bce63663df3aa4b9` |
| CMMMech | 713 | — | 220 | `b4266e6202ce391f5e96ba7e11662ae3e53469c1` |
| MediaIngredientMech | 2,956 | — | 566 → 568 | `865c13d8e6be03144d555babcc4e916ba98eef68` |
| CultureMech | 6,325 | — | 299 | `13c710defa9eddf17dab531f40b915e449f68663` |
| TaxonMech | 626,048 | 0 | 116 | `112cd752949da0fbb18cdfdeb1663b5dc5514c8f` |
| AIMech | 1,932 | — | 326 | `7ea64992ae0eda4813e7855f4bf26510f4b0dc30` |
| CofactorMech | 14 → 122 | — | 4 → 6 | `1dda7641a8b00bed85e67435c209917c3895a172` |
| AssayMech | 9 → 10 | — | 5 → 7 | `e4894a6be09f702de690858cd67af2602a45c418` |

A single value means the figure held steady. A dash means the corpus has no comparable reviewed-status count.

| Supporting repository | Merged PRs (previous → current) | Frozen revision |
| --- | ---: | --- |
| culturebotai-claw | 307 → 308 | `952f1c614e083a4ba7fbec8d47fe3fa22399b53c` |
| CultureBotAI.github.io | 89 → 90 | `041d2ab1ea051f8a963f0a94abbd96052e6f0934` |
| EdgeMech (infrastructure) | — | `77a9810711fda14a2442cca7d87b9bac51a7fb00` |

## Graph and cell assets

- Graph pairs added 1, dropped 0 and changed 22 existing summary entries (37 existing edge asset files changed in total, including label and per-term count updates).
  Added AntibioticMech / CofactorMech.
- Vocabulary cells added 5, dropped 0 and changed 29 existing entries.
  Added CofactorMech / GO, CofactorMech / PDB, CofactorMech / PMID, CofactorMech / Reactome, PathwayMech / PDB.

A shared ChEBI term introduced the AntibioticMech–CofactorMech edge. All changes in edge weight involve at least one of the four growing corpora. The largest increase, 758 shared terms between PathwayMech and ProteinTraitsMech, comprises 351 Rhea, 174 ChEBI, 169 UniProt, 45 GO and 19 NCBITaxon identifiers. The ProteinTraitsMech–CofactorMech overlap gained 115 ChEBI and two GO identifiers.

The four growing corpora contributed 108 cofactors, 45 pathways, 32 traits and one assay. All 32 traits count toward corpus and heatmap totals. Six are eligible for record-level display. The other 26 contribute only to aggregate counts. The same rule applies before graph term and label extraction, cell sampling and recent-entry selection.

The kg-microbe comparison retains its pinned release and the knowledge-gap browser retains its separate CLAW export contract.
