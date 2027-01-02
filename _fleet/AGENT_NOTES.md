# X-Mech reference for site maintainers

Read this file alongside [the repository guidance](../CLAUDE.md) when checking or refreshing
the directory, changing its pipeline, or describing a project's figures, website, membership
or licensing on another page. Keep both files current in the same pull request.

## Membership and refresh history

The compact directory and the cards below the graph show 20 public projects. The
[manifest snapshot](data/manifest.json) identifies 20 public CLAW members. These include
17 census catalogues, two empty registries (GapMech and ScaleupMech) and EdgeMech, whose
browser shows KG-Microbe release-edge samples. See [the infrastructure declaration](infrastructure.json) for its scope.
The two registry cards are listed in [the assembler](../scripts/fleet/assemble_page.py)
under `DIRECTORY_LINKS`. Both registries participate in governed file synchronization.
Both comparison tables include all 20 projects.
Keep undeclared capabilities distinct from disabled or inapplicable capabilities.

The 17 census catalogues supply record counts and graph nodes. Three have
overview pages here. The other fourteen link directly to native sites. The separate
[tree directory](../mech-trees.md) reads [its own route list](../_data/mech_trees.json).
Verify a tree on its native site before marking its route published.

- **November 2026.** EdgeMech joined as infrastructure on November 7. The November 12
  integration checked CofactorMech and AssayMech's new browsers (#571). The November 15
  membership update retained the November 11 corpus observations. Membership-only updates
  record `membership_checked_at_utc` separately and preserve the original corpus timestamps.
- **November 19.** The [full feature audit](reviews/site-features-20261119/README.md)
  replaced the November 9 baseline and November 12 exceptions (#627). It assessed 24
  criteria on each of 16 catalogue sites, for 384 verdicts.
- **December 2026.** Nine sites received follow-up checks on December 4. Chrome checks
  covered all 16 catalogues on December 10 Pacific, with further checks on seven newer
  deployments on December 11 Pacific.
- **December 20.** The [full audit](reviews/site-features-20261220/README.md) covers
  448 verdicts across 16 sites. The four new columns distinguish record trees,
  card strips with filters, evidence-linked diagrams and adoption of CLAW's map
  viewer. The [feature evidence](data/site_features.json) gives each site's
  `deployed_revision`. Preserve the common baseline when a later check covers
  only one site. The [refresh record](reviews/refresh-20261220/README.md) describes
  corpus changes and how we checked the deployment of ProteinTraitsMech.

- **December 28.** The [additional website audits](data/project_sites.json) contribute
  112 verdicts for the edge browser, question registry, RNA catalogue and scale-up site.
  Keep the dated corpus rows intact when adding sites. The table now has 560 verdicts.
  The [new member](https://github.com/CultureBotAI/culturebotai-claw/pull/1529)
  published four proposed RNA traits at admission and enabled governed file synchronization.
  [GapMech](https://github.com/CultureBotAI/culturebotai-claw/pull/1530) joined on
  December 28 UTC as the nineteenth public member.
- **December 29 UTC.** [ScaleupMech](https://github.com/CultureBotAI/culturebotai-claw/pull/1536)
  brought public membership to 20. The [new census](reviews/refresh-20261229/README.md)
  uses 16 catalogues. The [website review](reviews/site-features-20261229/README.md)
  covers 560 verdicts across all 20 projects. GapMech's discussion explorer and its
  curated registry have separate counts.
- **December 30 UTC.** The [integration audit](reviews/integration-20261230/README.md)
  adds four proposed RNA traits to the census. Activity covers all 20 public Mechs, CLAW
  and the hub. The new participation rules keep empty registries and infrastructure
  out of corpus totals. Read the [refresh procedure](README.md) before a new acquisition.

The [membership snapshot](data/manifest.json) records the CLAW commit in `source.revision`.
We captured the catalogue revisions by 21:04:32 UTC on December 31. The
[December 31 refresh](reviews/refresh-20261231/README.md) adds three proposed RNA traits
and three cofactors to the previous snapshot.
The [site audit](data/site_audit.json) identifies the sources used for the figures below.

## Build outputs and the heatmap

The record-subset indexes the page fetches on demand are `assets/fleet/{edges,cells}/*.json`.
`build_subsets.py` writes graph edges and retains legacy cell-count metadata; `build_cells.py` owns
complete heatmap record lists and `cells_summary.json`. It validates pins, logical record counts and
exact census occurrences before replacing outputs, and records cell-asset SHA-256 hashes. Measured
heatmap cells open summaries with up to 300 links and the full record total. Zero cells show an
empty summary. Rows outside the census are marked as unmeasured. Citation lists are included.
Records without a native route, including CommunityMech isolates, link to their pinned source
files. Complete cell lists remain
separate from graph `indexed_voc` and do not change overlap methodology. Rows sort by vocabulary
count, descending, with ties in biological scale order; DOI and PMID remain first, followed by
columns in descending dataset coverage. The heatmap also compares kg-microbe's pinned 2025-03-07
core release node table, always last with a small gap above it, counted with `build_kg_microbe.py`.
Its source manifest, census and cell assets are separate from Mech membership, scientific-record
totals and overlap indexes.

## Sources, refreshed differently

- **Fleet membership and capabilities:** the membership badges and capability table come from a
  snapshot of culturebotai-claw's fleet manifest, `_fleet/data/manifest.json`, refreshed with
  `scripts/fleet/refresh_manifest.py --claw-root <claw checkout>`, separately from the census. Its
  tooltips quote CLAW's recorded reasons. Derive the membership count from the snapshot.
  Include the separately reviewed projects when computing the public directory total.
- **All seventeen corpora:** RNATraitsMech traits, PathwayMech records, CofactorMech cofactors, AssayMech assays and DUFMech
  seed families use the common census, subset, statistics and site-audit pipeline. DUFMech's frozen
  JSON worklist is validated and projected into individual family documents; its numeric card counts
  seed families, not curated mechanism records. AIMech counts imported AIO concepts and maintained
  concepts in separate directories. AIMech and CMMMech began publishing browsers on October 12.
  Their heatmap and overlap links, along with CultureMech, MediaIngredientMech, CofactorMech
  and AssayMech, cite repository files at the census pins (#760). DUFMech links to family
  pages and cites the seed snapshot for its count. The native FamilyRecord catalogue has
  its own schema and history.
- **Derived:** the census, overlaps, per-card stat lines, and the stat strip's vocabulary and
  merged-PR tiles, regenerated by the pipeline: record counts and vocabularies over snapshots of
  each Mech pinned at its GitHub `main`, merged-PR counts from GitHub search when `mech_stats.py`
  runs. The headline PR total includes all 20 Mechs plus CLAW and this website. The five
  repositories without measured records are stored separately from the Mech record statistics. The census, the
  subsets, the cell lists, the stats and `_fleet/data/site_audit.json` record the revisions they
  read, and tests fail if they disagree.
- **Hand-curated:** card figures, graph panels, the cross-reference arrows and the kg-microbe ties,
  checked claim by claim against each Mech's live site and its repository at the pin. The stat
  strip's records tile is the sum of the card figures, so it moves only when the cards do, not when
  the pipeline reruns; it differs from the census total wherever a card and the census count
  different things (#214). `scripts/fleet/check_cards.py` compares each card figure nightly with the
  source it cites: a Pages URL, or for CultureMech its committed README on main, retained as the
  stable count source after earlier browser deployment drift (see `SOURCES`; #226), DUFMech's frozen
  worklist, or for CMMMech, AIMech, CofactorMech and AssayMech the record inventory in the
  repository's main tree.
- **Website features:** the feature table, `_fleet/data/site_features.json`, is hand-curated too,
  but judged on the live sites on its `checked_on` date rather than at the pins: one verdict per
  feature per site, with criteria in its catalogue and each site's github-pages `deployed_revision`.

## Census pins, figures and cross-reference evidence

All seventeen corpus projects participate in the census, overlap assets and repository statistics.
The December 31 pins include seven proposed RNA traits, 330 PathwayMech records, 8,296 DUFMech seed families, 125 cofactors,
713 CMMMech material records, 12 AssayMech records and 1,932 AIMech concepts. TraitMech has
1,162 records and CellStructureMech 1,022 at those pins. TaxonMech joined the census in #87.
Shared identifiers draw vocabulary chords. Direct-reference arrows require committed evidence
as described in [the pipeline guide](README.md). Keep source pins and link bases for DUFMech's
seven directed imports. Those links provide leads for further study and do not validate function.

## The seventeen corpus catalogues

- **HabitatMech** (https://culturebotai.github.io/HabitatMech/) - habitats harmonized from GOLD,
  BacDive, PREGO and Madin et al. into ontology-grounded records (ENVO, UBERON, FOODON, BTO, PO).
- **CommunityMech** (`/communitymech/`) - microbial communities, their interactions and cultivation
  conditions, in LinkML.
- **TaxonMech** (https://culturebotai.github.io/TaxonMech/) - taxa and strains at species level and
  below, resolving NCBI Taxonomy, GTDB, LPSN and BacDive onto one NCBI-grounded identity.
- **TraitMech** (https://culturebotai.github.io/TraitMech/) - microbial ecophysiological traits
  seeded from METPO.
- **PathwayMech** (https://culturebotai.github.io/PathwayMech/) - pathway-level microbial mechanisms
  with participants, reactions, causal edges and reference-backed evidence.
- **CellStructureMech** (https://culturebotai.github.io/CellStructureMech/) - microbial cell
  structures, between the trait and protein layers.
- **RNATraitsMech** (https://culturebotai.github.io/RNATraitsMech/) - proposed RNA traits
  covering sequence, structure, function and evolution. The 17th inventory uses `data/traits/**/*.yaml`.
- **ProteinTraitsMech** (https://culturebotai.github.io/proteintraitsmech/) - protein sequence,
  structure and function trait classes.
- **DUFMech** (https://culturebotai.github.io/DUFMech/, repository
  https://github.com/CultureBotAI/DUFMech) - unknown and formerly unknown domains and protein
  families, with evidence gathering and triage worklists.
- **CofactorMech** (https://culturebotai.github.io/CofactorMech/) covers ChEBI-grounded enzyme
  cofactors across microbes and non-plant eukaryotic models. Its records link to
  MediaIngredientMech, ProteinTraitsMech and PathwayMech.
- **NaturalProductMech** (https://culturebotai.github.io/NaturalProductMech/) - one record per
  natural product structure with producer, gene cluster and bioactivity; grounded in ChEBI, MIBiG
  and NCBI Taxonomy.
- **AntibioticMech** (https://culturebotai.github.io/AntibioticMech/) - one record per antimicrobial
  structure, harmonizing ChEBI and CARD/ARO; record content is CC BY 4.0.
- **CMMMech** (https://culturebotai.github.io/CMMMech/, repository
  https://github.com/CultureBotAI/CMMMech) - critical-material microbial extraction, transformation
  and recovery, with 713 material records: 462 mineral species, 111 secondary resources, 66
  elements, 36 commodities, 31 primary resources and seven mineral groups. Its website first
  deployed on October 12, 2026; heatmap record links point to pinned repository files.
- **AssayMech** (https://culturebotai.github.io/AssayMech/) - microbiological diagnostic and
  operational analytical assays grounded in METPO, with operational assays linked to CMMMech
  material records.
- **MediaIngredientMech** (`/mediaingredientmech/`) - LLM-assisted curation of media-ingredient
  mappings; its records map mostly to ChEBI, then MeSH, NCIT, MicrO, FOODON and ENVO. Where curation
  found no ontology term, about 175 mapped ingredients carry kg-microbe registry ids, mostly for
  preparations and mixtures, and about 85 carry CAS Registry Numbers; about 55 more carry kg-microbe
  placeholder ids pending curation. None map to PubChem or METPO (#150, #186, #215).
- **CultureMech** (`/culturemech/`) - versioned, ontology-grounded culture-media recipes from
  MediaDive, TogoMedium, KOMODO and the major collections.
- **AIMech** (https://culturebotai.github.io/AIMech/, repository
  https://github.com/CultureBotAI/AIMech) - AI concepts, with 442 imported AIO records and 1,490
  maintained concepts. Its website first deployed on October 12, 2026; heatmap record links point to
  pinned repository files.

## January 2 KG-Microbe map

The [reference and refresh guide](kgm-map.md) covers field selection, record eligibility, the separate edge sample and native link checks. Update the coverage report together with the map shards when the census moves.
