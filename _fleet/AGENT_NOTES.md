# X-Mech Suite page: reference for agents

Moved from `CLAUDE.md`, which keeps the rules that hold on every task and the "Last refreshed" line.
Read this before you refresh, check or audit the suite page, run a membership-only update, change
its pipeline (`_fleet/`, `scripts/fleet/`, `assets/fleet/`), edit its hand-curated sources (cards,
graph panels, cross-reference arrows, kg-microbe ties, the website feature table), or add or change
a Mech's description, figure, membership, website or licence statement on any page. Where the
`update-xmech-page` or `check-xmech-updates` skill names `CLAUDE.md` for refresh dates, Mech figures
or website statements, it means this file as well; update it in the same pull request.

## Membership, infrastructure and refresh record

The November 12, 2026 integration combines the November 11 corpus refresh with the verified
CofactorMech and AssayMech browser launches. All sixteen live card sources and 54 cross-reference
links were rechecked; subsequent repository changes did not alter the measured corpora.
Website-feature observations then kept their evidenced November 9 baseline and separate November 12
new-site audits (#571), rather than being redated from deployment metadata alone. The November 7,
2026 membership-only update added EdgeMech as infrastructure, and the November 15, 2026
membership-only update pins `culturebotai-claw` at `b00b8661076a5e3ad494389a4805e8344fd11e98` (CLAW
PR #1280, a merge dependency). Its checked infrastructure scope is in `_fleet/infrastructure.json`:
no scientific corpus or Pages browser enters this audit, and it does not contribute a corpus count,
pin or historical PR total. Infrastructure gets a repository description and canonical capability
row, without a numeric card, graph node or website-feature verdict. CofactorMech and AssayMech's
website verdicts had their own November 12, 2026 review; their corpus pins and record links remain
unchanged. CMMMech and AIMech began publishing theirs on October 12, 2026; their heatmap record
links name pinned repository files. DUFMech's card links its family browser and seed snapshot, the
source of its count. Its native FamilyRecord corpus now has a LinkML schema, history and individual
pages; the census still measures the frozen seed worklist.

The November 15 membership observation has its own `membership_checked_at_utc`; it retained the
November 11 corpus evidence and the then separately dated website reviews.

The November 19, 2026 website-feature re-audit (#627) rechecked all sixteen published corpus Mech
sites against the existing 24 criteria and moved the common baseline, the top-level `checked_on` in
`_fleet/data/site_features.json`, to that date. It replaced the November 9 baseline and both
November 12 site reviews, so no site now carries its own `checked_on` or `scope`. Corpus pins,
census assets, card figures and public membership were unchanged. Its evidence is in
`_fleet/reviews/site-features-20261119/`.

## Build outputs and the heatmap

The record-subset indexes the page fetches on demand are `assets/fleet/{edges,cells}/*.json`.
`build_subsets.py` writes graph edges and retains legacy cell-count metadata; `build_cells.py` owns
complete heatmap record lists and `cells_summary.json`. It validates pins, logical record counts and
exact census occurrences before replacing outputs, and records cell-asset SHA-256 hashes. Every
heatmap cell opens a summary, with up to 300 links and the full record total for populated cells;
zero cells display an empty summary. Citation lists are included. Cells without a published record
route link the pinned source file, including CommunityMech isolates. Complete cell lists remain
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
  tooltips quote claw's reasons verbatim. The site lists sixteen Mechs; the membership count and
  undeclared-project prose are derived from the snapshot, not maintained as a separate count.
- **All sixteen corpora:** PathwayMech records, CofactorMech cofactors, AssayMech assays and DUFMech
  seed families use the common census, subset, statistics and site-audit pipeline. DUFMech's frozen
  JSON worklist is validated and projected into individual family documents; its numeric card counts
  seed families, not curated mechanism records. AIMech counts imported AIO concepts and maintained
  concepts in separate directories; its cell links, like CMMMech's, CofactorMech's and AssayMech's,
  use pinned GitHub blobs, which match the census pins.
- **Derived:** the census, overlaps, per-card stat lines, and the stat strip's vocabulary and
  merged-PR tiles, regenerated by the pipeline: record counts and vocabularies over snapshots of
  each Mech pinned at its GitHub `main`, merged-PR counts from GitHub search when `mech_stats.py`
  runs. The headline PR total includes all sixteen Mechs plus CLAW and this website; the two
  supporting repositories are stored separately from the Mech record statistics. The census, the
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

The November 11, 2026 refresh pins all sixteen Mechs (common acquisition bound 2026-11-11 19:59
UTC). All participate in the census, overlap assets and repository statistics, including
PathwayMech's 282 records, DUFMech's 8,296 seed families, CofactorMech's 14 cofactor records,
CMMMech's 713 material records, AssayMech's 9 assay records and AIMech's 1,929 concepts. TraitMech
has 1,130 records and CellStructureMech 1,022 at those pins. TaxonMech joined the census in #87.
Shared identifiers draw vocabulary chords; direct-reference arrows require committed evidence as
described in `_fleet/README.md`. DUFMech's retained cross-Mech evidence adds seven directed imports,
with source pins and link bases preserved; these are evidence leads, not functional validation.

## The sixteen Mechs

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
- **ProteinTraitsMech** (https://culturebotai.github.io/proteintraitsmech/) - protein sequence,
  structure and function trait classes.
- **DUFMech** (https://culturebotai.github.io/DUFMech/, repository
  https://github.com/CultureBotAI/DUFMech) - unknown and formerly unknown domains and protein
  families, with evidence gathering and triage worklists.
- **CofactorMech** (https://culturebotai.github.io/CofactorMech/) - microbial enzyme cofactors,
  coenzymes, prosthetic groups and catalytic metal ions grounded in ChEBI, with cross-corpus links
  to MediaIngredientMech, ProteinTraitsMech and PathwayMech.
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
  https://github.com/CultureBotAI/AIMech) - AI concepts, with 442 imported AIO records and 1,487
  maintained concepts. Its website first deployed on October 12, 2026; heatmap record links point to
  pinned repository files.
