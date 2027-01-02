# Sources for the X-Mech Suite page

The [cross-catalogue text map](text-map.md) uses the same public inventory
and pins. When a census changes, rebuild its public assets and check the
20 project profiles against the current card text.

`mechs.md` at the site root is **generated**. Edit the sources here and rebuild:

- `mechs_template.md` — the page prose, cards and cross-reference list. Membership
  badges and capability rows are generated from the manifest snapshot; the suite
  count includes separately listed additions.
- `fleet_fragment.html` — the self-contained graph component (CSS, markup, JS). The
  per-Mech facts (`MECHS`), cross-references (`XREFS`) and kg-microbe ties (`HUB`) are
  hand-curated at the top of the script.
- `data/manifest.json` — membership and all capability declarations from a pinned
  commit of CLAW's canonical manifest, plus the canonical artifact count.
- `infrastructure.json` — explicit infrastructure members and checked scope,
  separate from scientific corpora. EdgeMech has a capability row and a linked
  public sample browser. Admission to the corpus census requires a separate review.
- `data/site_features.json` — the hand-curated website feature table, judged on the live
  sites on `checked_on` rather than at the repository pins. Top level: `checked_on` (ISO
  date), `scope` (what was checked and how), `groups` (each `title` with its `features`, in
  column order; every feature in exactly one group) and `catalogue` (per feature: `label`,
  `definition` and optional `criteria`, shown on the page). `mechs` has one entry per suite
  Mech: `site` (https URL, or `null` for a Mech without a website, which then carries its
  `repository` and a `note` but no `features`; if an audit judged what GitHub Pages serves
  for it not to be a website, such as a placeholder, it also carries that deployment's full
  SHA as `deployed_revision` and its `note` says why; the update checker then reports only a
  github-pages deployment of another commit, which most Mechs make on every push to main and
  some only when site files change or on a schedule (deploying main's head); a redeployment
  of the same commit, such as a re-run or a scheduled run while main has not moved, is not
  reported), `repository` (required on every entry, since
  the update checker reads it to notice a new site), `deployed_revision` (the full SHA of the
  successful github-pages deployment the browser check saw) and `features`, one verdict per catalogue feature
  with `status` (`present`, `partial`, `missing`, `not_applicable` or `unknown`), `note`
  (tooltip text giving the evidence) and `url` (https evidence page). `assemble_page.py`
  fails if any of these is missing or malformed. Confirm the latest status of
  the deployment ID is `success` before recording its SHA; a queued or failed
  deployment request does not identify the currently served site. A run that
  skips publishing also ends in `success`, so confirm too that the site's
  `Last-Modified` is no earlier than the deployment's `created_at`. The update
  checker reports such unverified states as `NOT CHECKED`.
  For a later site-only recheck, add `checked_on` and `scope` together to that
  Mech's entry, update its `deployed_revision` to the successfully served SHA,
  and reassess every feature against browser evidence. The row date must be
  a canonical `YYYY-MM-DD` no earlier than the baseline. The assembler shows
  the exception date above the table and its method and revision with that
  site's evidence. The baseline `scope` is also rendered, clearly labeled.
  Leave top-level `checked_on`, other sites' entries and census pins unchanged;
  no per-site fields means the baseline date and method still apply. A partial
  feature spot-check cannot redate the entire row. An entry without a published
  site cannot carry a website recheck. Adding these optional fields is a
  provenance assertion, not an automatic browser test or approval of a feature.
  The [December 29, 2026 audit](reviews/site-features-20261229/README.md) covers
  28 features on all 20 sites. The [December 20 audit](reviews/site-features-20261220/README.md)
  added record trees, content strips with filters, causal diagrams and shared maps
  to the 24 criteria from the [November audit](reviews/site-features-20261119/README.md).
  EdgeMech publishes a [release-edge sample browser](https://culturebotai.github.io/EdgeMech/)
  in its role as infrastructure. The feature matrix also includes the four additional
  websites in `data/project_sites.json`, each with its own check date and revision.
- `audit_notes.json` — hand-checked explanations of each source and its counted
  entities. PathwayMech records, DUFMech seed families, CofactorMech cofactors
  and AssayMech assays use the same pinned census, statistics and site-audit
  pipeline as the other twelve Mechs.
- Other `data/` files — derived numbers: `prefix_census.json`, `subsets_summary.json`, `cells_summary.json`, `fleet_data.json`, `mech_stats.json`; `site_audit.json` is the provenance record, written by `scripts/fleet/build_site_audit.py` from the snapshot, the live sites and the audited notes in `_fleet/audit_notes.json`.

## Membership and capability updates

The directory counts public projects, CLAW members and corpus catalogues
separately. The project total includes the corpus cards, shared infrastructure
and reviewed links to other public projects. The compact links at `/mechs/#projects`
are alphabetical and share their colors with the full cards at
`/mechs/#project-cards` below the vocabulary census and relationship graph.
Only the corpus cards contribute scientific counts and offer graph controls.
Both comparison tables cover the entire directory. Website totals include all 20
sites. Use `scripts/fleet/project_sites.py` to validate the extra identities before
accessing their sites. Those entries grant no permission to ingest scientific data.
Projects outside the public manifest have undeclared capability rows.
Infrastructure links come from `infrastructure.json`. Registry links are maintained in
`DIRECTORY_LINKS` in `scripts/fleet/assemble_page.py`. The public manifest controls
their badges and capability rows. A registry joins the numeric cards only
after the census measures its records.
The [pinned CLAW snapshot](data/manifest.json) declares
20 public members (seventeen census Mechs, GapMech, ScaleupMech and EdgeMech), 26 governed
artifacts and 29 capabilities, including record-review declarations and the
`evidence_reference_validation` contract (enabled for MediaIngredientMech,
CellStructureMech and HabitatMech, and disabled with explicit reasons for the
other seventeen members).
Membership counts, badges and prose about
undeclared projects come from `data/manifest.json`; suite coverage does not
imply CLAW admission. A project's capability row remains undeclared until the
snapshot contains its declaration. Tests exercise undeclared and declared
membership independently of the current snapshot. The November 11 refresh
includes AIMech, CofactorMech and AssayMech in the census, shared-term assets and statistics, and updates
all sixteen source pins.
DUFMech's contribution to that census is a measured seed worklist, labeled as
families rather than curated mechanism records. Its schema-documentation prose
uses the website feature verdict, not membership or an inferred schema absence.

The knowledge-gap snapshot and its vocabulary use a separately pinned contract.

`refresh_manifest.py` loads the committed canonical package and calls
`FleetManifest.public()` before serializing identities or counting applicable
governance artifacts. `roots.py` treats the resulting snapshot as the public
allowlist; unlisted identities are refused before aggregation or repository
requests. Prose scans and exact structured-identity checks are separate so a
serialized knowledge-gap document is not mistaken for a single repository ID.
Each PR reproduces the snapshot from its exact CLAW pin; the nightly main check
continues to detect later upstream drift independently.

Membership-only updates record `membership_checked_at_utc` and project retained
audit rows and notes through the new public membership. Corpus observation dates
and scientific statistics remain unchanged. Infrastructure scope checks retain
their historical evidence links and dates; the membership pin does not recheck
those claims (#604). The retained helper
`scripts/adhoc/refresh_public_membership_1254.py` stages and validates the four
generated artifacts, then promotes them under a repository lease only with
`--apply`; its default is a dry run.

Use a CLAW checkout at the desired published `main` revision. The refresh reads
committed Git blobs at that checkout's HEAD; uncommitted changes are excluded.

```bash
python3 -m pip install -r scripts/fleet/requirements.txt
python3 scripts/fleet/refresh_manifest.py --claw-root /path/to/culturebotai-claw
python3 scripts/fleet/assemble_page.py
python3 -m unittest discover -s tests -v
```

When a corpus Mech joins, add its curated card, graph facts and scale label to
the template/fragment and update the home-page links. An infrastructure member
must instead have an explicit `infrastructure.json` declaration with its scope
and checked evidence. The assembler refuses to silently omit a manifest member
or manufacture corpus data for it. All declared members appear in the canonical
capability table; infrastructure contributes no record count or historical PR
total. The table and badges must never be maintained by hand. The rendered page
links to the source revision.

The card headline figures are hand-curated from each Mech's published browser,
except CultureMech's committed README inventory, DUFMech's frozen JSON worklist,
and the canonical Git-tree inventories for CMMMech, AIMech, CofactorMech and AssayMech. Nothing regenerates the
hand-curated card figures. `scripts/fleet/check_cards.py` compares each card
against the source it counts and is the one script here that needs the network:

```bash
python3 scripts/fleet/check_cards.py
```

`scripts/fleet/check_updates.py` goes further, read-only: it compares each
repository's main with its pin through the GitHub API and sorts the changed
files into census records, files the hand-curated layer cites, and the rest,
alongside the card check and a manifest check against CLAW's main. The
`check-xmech-updates` skill runs it and reads the flagged files.

`SOURCES` at its top pins where each Mech publishes its count, and `REGIONS`
restricts a source to the part that states it where the same words appear
elsewhere (CultureMech's generated README block). The page is a snapshot at a
refresh's pins, so a site ahead of its card only warns ("grew") for
`GRACE_DAYS` (14) after the pins in `site_audit.json`, and only while the site is
at most `MAX_LEAD` (50%) ahead. Past either limit it fails as STALE. It also
fails when a card differs from `figure_at_pin`, the figure `site_audit.json`
records its source stating at the pin (the card was never right), when a site is
behind its card, when a source answers a 4xx other than a throttle or no longer
states a figure the parser can read, when a counted card lacks exactly one headline
figure or has no checked source, when the audit is missing or malformed, its
pin time is missing, unreadable or in the future, or a source lacks a
whole-number `figure_at_pin` (all but ProteinTraitsMech, whose file is built in
CI), and
when more than half the sources could not be fetched. One site's outage or
throttle only warns (#148, #115, #176, #217-#220, #231, #232). It runs on the
workflow's nightly schedule, not on pull requests, so a Mech shipping records
overnight does not block an unrelated change. The run's closing line names the
remedy for each failing verdict (#235):

- STALE or SHRANK: the card figures in `mechs_template.md` and the `MECHS` block
  in `fleet_fragment.html` need a full refresh, since the page is a snapshot.
- WRONG: a card differs from the figure its source stated at the pin. Correct the card
  and every other occurrence of its figure, found by grepping the tree for it as
  step 6 of the update skill does: the MECHS `records:` and `extra:` text in
  `fleet_fragment.html`, cross-references and the pages that repeat it, and
  `card_records` in `site_audit.json`, the one audit field a WRONG fix edits, to
  match the corrected card (a test requires the two to agree; #277). Then rerun `assemble_page.py`; no re-pin (#248,
  #258). If `figure_at_pin` itself is wrong, re-derive it with
  `build_site_audit.py` against a snapshot at the audit's pins (update skill
  step 11); it is derived, never typed (#268). The unit tests catch this on the
  PR and in the nightly, which still runs the card check after a failed test
  step so its report prints (#239, #240).
- GONE or CHANGED: a `SOURCES` entry needs repointing.
- MARKUP or UNCARDED: fix the card markup or `SOURCES`.
- AUDIT: never edit `site_audit.json` by hand, apart from `card_records` under
  WRONG (#273, #276, #277). A missing or
  non-integer `figure_at_pin`: regenerate it with `build_site_audit.py` against a
  snapshot at its pins (update skill steps 7 and 11). A bad pin time, or a missing
  or malformed audit: the builder copies the pin time from `revisions.json`, so
  take the pins and pin time from the last audit the builder wrote (`git log -p --
  _fleet/data/site_audit.json`), then regenerate. A Mech
  with no source entry needs a checked source and a full refresh at matching
  pins before its figures can join the common census.
- UNCHECKED: most sites could not be reached; rerun before changing anything.

Each numeric card needs a checked source in `SOURCES`; tests enforce that.
PathwayMech counts record links in its published browser. DUFMech counts the
8,296 family rows in its frozen seed worklist, preserving the distinction
between a candidate family and a curated mechanism record. Its card, statistics,
heatmap cells and shared-term links all use that same source snapshot. The cards
are read by `scripts/fleet/card_markup.py`, the parser shared by the assembler,
card check and tests; every card requires exactly one numeric headline.

The `Fleet page` workflow runs the tests and `assemble_page.py --check` on every
pull request and push, and checks the committed manifest against CLAW's live
`main` nightly and on manual dispatch, not on pull requests, for the same reason
as the card check: CLAW changes its manifest on its own schedule, and a check
that read it on every PR failed them all until a refresh landed (#303, #319).
The check detects changes to membership, capability declarations (including
reasons/settings), and artifact count; unrelated CLAW commits do not make the
snapshot stale. A PR that refreshes the manifest can run it on its own branch
with `gh workflow run fleet-page.yml --ref <branch>`. To run the read-only
checks locally:

```bash
python3 scripts/fleet/refresh_manifest.py --claw-root /path/to/culturebotai-claw --check
python3 scripts/fleet/assemble_page.py --check
```

## Cross-reference arrows

`XREFS` in `fleet_fragment.html` and the "How the Mechs reference each other" list
in `mechs_template.md` hold the same entries, one per ordered pair. The biological
graph shows the entries classified as data links or complementary biological
scope. Its arrows point at the Mech that consumes the data, or at the one a scope
decision defers to. Software reuse and unpopulated schema links remain in the
detailed list. Hover summaries describe the biological subject and data use;
the original implementation evidence stays in `what`, `ev` and the source links.
Hub spokes likewise require a data relationship; a shared namespace alone is
kept out of the graph. A documented reference needs an implemented, committed
source: a record
field or id in the other Mech's namespace, a schema slot, enum or prefix naming it,
a vendored snapshot of its data or vocabulary, code that reads its repository,
data or site, a scope rule in its docs handing a concept over, or a practice
credited to it in the file that implements it. Rules that have come up:

- Shared ontology identifiers are the vocabulary layer, not arrows; that is how
  taxa tie TaxonMech to the fleet.
- Family navigation, sibling lists, and files vendored from culturebotai-claw into
  every Mech do not count. Neither does a fleet contract rolled out from claw,
  even where a Mech's copy names the others as prior art (#157).
- A credit that exists only in a changelog, a commit message or a plan does not
  count (#161).
- Code ported along a chain gets an arrow from the immediate source, judged by
  the code rather than an inherited docstring: AntibioticMech's helpers say
  "Ported from TraitMech's" but match HabitatMech's copies, so the credit sits on
  HabitatMech to AntibioticMech (#159).

The October 29 sweep over records, schemas, scripts, config, vendored data,
curation decisions, docs and site generators records 59 directed references.
The November 11 refresh rechecked those 59 references and the 4 cross-corpus
references for CofactorMech and AssayMech (63 in total).
TaxonMech supplies history machinery used by 151 PathwayMech records carrying
189 events. PathwayMech's typed links and candidate reports, and
ProteinTraitsMech's six-sibling protein-mention snapshot, add data relationships
with their identity and validation limits stated. MediaIngredientMech's allowed
sibling enums remain schema-only references: no native causal graphs populate
them at the pin. CMMMech's adapter credit in AIMech is software reuse.
DUFMech retains seven directed imports with source revisions and link bases.
ProteinTraitsMech also retains 40 DUFMech protein mentions as discovery references,
without qualifying a canonical example or validating a family's function.
DUFMech's original sibling scan covered 6,532 families; 1,764 additions remain unscanned.
These evidence leads do not establish functional validation or kg-microbe ingestion.

## Vocabulary census updates

The December 31, 2026 (UTC) census measures all seventeen catalogues. RNATraitsMech contributes seven proposed traits. PathwayMech contributes
330 pathway records. CofactorMech contributes 125 cofactor records and AssayMech
contributes 12 assay records. DUFMech contributes 8,296 seed-family rows from its frozen
JSON worklist, with Pfam and InterPro identifiers read from their typed fields.
A worklist row is one measured family; the JSON container and its redundant TSV
copy are not additional records. TaxonMech joined the census in #87; its 626,048 records are species-level and infraspecific taxa keyed by NCBI Taxonomy
id, each carrying its lineage, so a higher taxon is counted once per record
under it and TaxonMech's NCBITaxon cell dwarfs everyone else's. Its overlaps are
what tie taxa to the rest of the fleet: most taxa that ProteinTraitsMech,
HabitatMech, NaturalProductMech, CommunityMech, TraitMech, AntibioticMech,
CellStructureMech and CultureMech cite are TaxonMech records. A new member
needs a record source in `roots.py` and a link route in `build_subsets.py` before
its vocabulary can be measured. `duf_records.py` validates the selected dated
worklist and its manifest before projecting individual family documents.
`record_paths` tracks physical provenance; `record_documents` and the census's
record counts represent logical records, including those worklist rows. AIMech
adds 442 imported `data/aio/*.yaml` concepts and 1,490 maintained
`data/curated/*.yaml` concepts. Its AIO identifiers are vocabulary terms;
arXiv identifiers are citations. Neither addition changes the smaller namespace
set used for shared-term graph edges.

`build_subsets.py` scans ProteinTraitsMech and TaxonMech last and keeps only
terms another Mech also cites, which is all an overlap needs. The proteins also
keep every taxon they cite, so their overlap with TaxonMech is exact. TaxonMech
record links use `pages/taxon.html?id=<identifier>`, which renders every taxon;
the files under `pages/taxa/` are redirects kept for old URLs.

Pipeline (from the site root, with the Mech checkouts available locally):

`scripts/fleet/roots.py` is where the checkouts are found. It expects one
directory holding every Mech as a direct child; set `MECHS_ROOT` to relocate
them. A missing checkout or a record glob that matches nothing stops the run,
because the numbers here become claims on the page and an empty corpus is
indistinguishable from a shrunken one otherwise. Run it on its own to see what
it resolves:

```bash
python3 scripts/fleet/roots.py
```


```bash
python3 scripts/fleet/prefix_census.py    # heatmap counts
python3 scripts/fleet/build_subsets.py    # assets/fleet/edges/*.json + subsets_summary.json
python3 scripts/fleet/build_cells.py      # assets/fleet/cells/*.json + cells_summary.json
python3 scripts/fleet/build_data.py       # _fleet/data/fleet_data.json
python3 scripts/fleet/mech_stats.py       # _fleet/data/mech_stats.json (needs gh)
python3 scripts/fleet/recent_terms.py     # _fleet/data/recent_terms.json
python3 scripts/fleet/build_site_audit.py --snapshot "$SNAP" # after the source audit
python3 scripts/fleet/assemble_page.py    # mechs.md
```

`build_cells.py` owns every heatmap record-list asset. It uses the census's exact
prefix pattern and normalization over the same logical records, including prose
and citation namespaces. Before replacing outputs, it checks source revisions,
logical record counts and every vocabulary's occurrence total against the saved
census. `cells_summary.json` records the pins, counts and SHA-256 hashes of the
cell assets. `build_data.py` requires this summary alongside the census and
shared-term summary; provenance checks reject a missing or inconsistent input.
`build_subsets.py` retains its legacy cell-count metadata for graph indexing,
but writes only edge assets, so an overlap scan cannot overwrite complete
heatmap lists.

The December 31 snapshot includes 26 TraitMech records in aggregate counts only.
They contribute to corpus totals, heatmap occurrences and distinct matching
record counts. The graph excludes them before extracting shared terms, choosing
labels or linking records. Heatmap lists and recent entries draw their links
from the remaining records. A cell with withheld links reports their number in
`aggregate_only` and displays up to 300 eligible links.

The original ten-Mech benchmark took about eight minutes for the census and
fourteen for `build_subsets.py`, both dominated by TaxonMech's ~626k and ProteinTraitsMech's
~430k records (#230); `build_subsets.py` scans each record's text twice since it
separates prose fields from cited ones (#254).

Jekyll ignores `_fleet/` (leading underscore) and `scripts/` is excluded in `_config.yml`.
The census uses native destinations for ten projects (TraitMech,
CellStructureMech, AntibioticMech, HabitatMech, CommunityMech, NaturalProductMech,
TaxonMech's taxon.html route, ProteinTraitsMech hash routes, PathwayMech record
pages and DUFMech). DUFMech family links open its native
`families/PFxxxxx.html` pages, using the family's stable Pfam accession.
Every measured family has a published page. Heatmap and shared-term links for
CultureMech, MediaIngredientMech, CMMMech, AIMech, AssayMech and CofactorMech
open the repository files at the census commits. This preserves the exact
records counted even when a project's browser publishes newer content.
NaturalProductMech's pages are committed under `pages/<class>/<slug>.html`, one per
record, and served by its branch build (#149). CultureMech's `pages/media/` links
await verification against the merged record IDs across deployments (#223).
CommunityMech's thirty-seven `data/isolates` records have no published page. They remain
outside the shared-term overlaps, but the census and heatmap record lists count
them; their cell-list links open the source file at the recorded Git revision.
The same pinned-source fallback keeps any eligible record without a published route in
its heatmap list. TaxonMech's record links open its taxon pages.

MIBiG and NPAtlas are carried through the whole pipeline alongside the
ontologies, because they are how NaturalProductMech cites its corpus. MIBiG is a
seeded grounding source; NPAtlas is a cross-reference target only, since its
licence bars ingestion into a CC BY 4.0 corpus.

`prefix_census.py`'s prefix alternation is a hand-maintained list. Its `norm`
table folds every namespace named for or qualified by a counted registry into
that registry: case and alternate names (`gold:` and `GOLD:`, `SwissProt:` and
`UniProt:`, `TAXON:` and `NCBITaxon:`, `CAS-RN:` and `CAS:`, `TC:` and `TCDB:`), and entity-qualified
namespaces (`kegg.compound:`, `mediadive.medium:`, `gtdb.genome:`,
`uniprot.location:`, `RHEA-COMP:`), as `gold.ecosystem` and `pubchem.compound`
always did (#271). Reference and curator collections named for a registry are
not its terms and do not fold into it: `GO_REF:` and `PO_REF:` are literature,
counted on their own and listed in `roots.CITATION`, and `GOC:` is curator
attribution, which the #84 rule never counts (#282). Mechs mix lowercase bioregistry spellings with upper-case ones,
TaxonMech most heavily (#279). The list was measured by scanning every record at the
#120 pins with a pattern allowing dots, underscores and hyphens; a spelling a
Mech adopts later is missed until someone scans again. Until #84's fold (#244,
#255, #270) those spellings went uncounted, 1.49 million GOLD and 556,160 BacDive
identifiers in TaxonMech among them. `build_subsets.py` folds the same spellings
for heatmap columns. Rhea compounds, whose ids share values with Rhea reactions,
and PDB ligand codes, a different kind of identifier from entries, keep their own
term keys, so an overlap never pairs a compound with a reaction or shows a
ligand as an entry. Overlap terms come only from what a record cites outside
prose fields (`build_subsets.PROSE`: notes and any `*_note(s)` key, change logs
and curation history, descriptions, definitions, rationales, discussion prompts,
quoted source snippets, `data_source`), because a note that rejects a term names it without
citing it: MediaIngredientMech's cobalamin record once made cob(I)alamin,
CHEBI:15982, a term it shared with CommunityMech (#254). An `evidence` list holds
structured references, so it still counts, apart from the notes and snippets in
it. The field list comes from an inventory of the keys holding identifiers at the
2026-09-28 pins, with `prompt` added after review (#327). MediaIngredientMech's
bare `cas_rn: 64-19-7` field is read as CAS:64-19-7, so its CAS identities stay
shared although their only prefixed copy is in the curation history (#328). The
heatmap and its cell lists still count every mention, as the census does.

Which namespaces to count is the inclusion rule in `roots.py` (#84): every
external identifier namespace a record cites, whether ontology, database or
registry, folded to one name per registry. Every culture collection counts as a
single entry, `CultureCollection`, whether an id names a strain or a medium in
the collection's catalogue: ATCC and DSMZ, counted separately before, the
forty-odd collections TaxonMech cites in `source_strain_identifiers`, and the
collection media CultureMech cites (CCAP, UTEX, JCM's medium list).
Literature and other citable works (ISBN, GO_REF, patents, Wikipedia, Zenodo
and the rest) are counted and listed in `roots.CITATION` beside PMID and DOI. A
Mech's own ids, other Mechs' ids, kg-microbe's ids, metamodel prefixes (skos,
biolink, rdf), curator attribution (GOC) and provenance are never counted.
`prefix_census.ADDED` lists what the rule brought in. At the 2026-09-28 pins,
every prefix with 20 or more occurrences, and every prefix at any count that
appears in a structured position (a list item or a whole field value), was
classified with sample ids read for each (#333). What the rule leaves out is
own, cross-Mech and kg-microbe ids, metamodel, attribution and provenance
prefixes, dictionaries cited without ids, and tokens that only look like
prefixes: chemical names, serotypes, strain designations, mass-shift notation.
Prefixes seen only in running text fewer than 20 times were not each checked. The largest additions are
ProteinTraitsMech's domain and structure resources (CATH, CDD, PROSITE, ECOD) and
TaxonMech's strain and genome registries (StrainInfo, NCBI Assembly, PATRIC,
BioSample). Every namespace present in the dated census appears in the heatmap
and its vocabulary total. `build_data.vocabularies()` derives the columns from
that snapshot; the table scrolls horizontally with sticky Mech names. DOI and
PMID lead; all remaining columns sort by Mech coverage, then occurrence total
and vocabulary name. Rows sort from most to fewest vocabularies used, with ties
retaining the biological scale order.
The table includes measured numeric rows for every suite member, including
PathwayMech and DUFMech.
Every cell opens the summary below the table. All populated cells at the
current pins have record-list assets, including DOI,
PMID and other citation namespaces. Each list reports the full distinct-record
total and shows up to 300 record links; repeated occurrences in one record still
count separately in the heatmap. Zero cells show an empty summary without
fetching an asset.
`build_subsets.PREF` remains the smaller set used for shared-term edges.
`fleet_data.json` keeps its graph-filter vocabularies in `indexed_voc`, separately
from the complete cell lists. Additional record lists do not add graph filters
or change which terms make overlaps. Adding a namespace to the census requires
a full rescan of both the Mech corpora and the `kg-microbe` release archive
(`build_kg_microbe.py`); displaying the saved census does not.

The October 1 namespace audit adds SGD, WikiPathways, Rfam and GO-CAM's
`gomodel`, and folds uppercase HMDB and the additional case spellings found in
DUF family descriptions. `gomodel` identifiers are imported Gene Ontology
model and activity identifiers, not PathwayMech-local ids: Gene Ontology's
[upstream sulfate-activation model](https://github.com/geneontology/noctua-models/blob/master/models/YeastPathways_PWY-5340.ttl)
defines the namespace and the same model/reaction identifiers carried by
PathwayMech. The identifier namespace is counted separately from ontology
terms in GO. Metamodel prefixes such as skos and semapv remain excluded.

## Fleet participation and the December 31, 2026 refresh

[Research, plan and checks](reviews/integration-20261230/README.md)

1. Validate the public projection against [participation.py](../scripts/fleet/participation.py).
   Each member has a role and native record paths where applicable. Every public project has
   a card, directory entry, website row, capability row, tree route or fallback, activity
   count and [first admission](data/admissions.json). After membership changes run
   `python3 scripts/fleet/admissions.py --claw-root CLAW --write` with first-parent history.
2. Freeze both registry inventories before deriving record rosters. The pinning command
   in `scripts/adhoc/freeze_hub_20261220.py` reads both Git trees. Missing or truncated
   trees fail the refresh. A nonempty inventory moves the project from an empty card to
   a counted card, graph, census, heatmap, overlaps, recent history and review statistics
   on that build. Run checkout and build commands in new Python processes after pinning.
   The update check also watches the empty directories for first files.
3. RNATraitsMech records are individual YAML files under `data/traits`. They link to
   the published record pages. Sequence Ontology identifiers use exact seven-digit
   matches in structured fields. Four proposed classes contribute zero reviewed records.
   New entries use Git additions or first appearances of DUF families. Edits use Git
   modifications to active record files. A file edit can be metadata-only.
4. EdgeMech contributes a separately documented native comparison and review routing.
   Its sampled occurrences never enter scientific counts. The retained gap harvest has
   16 licensed sources at its own pins. Refreshing that dataset requires its own source
   and evidence review.

The [refresh record](reviews/refresh-20261231/README.md) compares the new pins with December 30.
RNATraitsMech and CofactorMech each added three records.
Website observations use the dates in `data/site_features.json` and `data/project_sites.json`.

The seventeen corpus revisions were captured by 21:04:32 UTC on December 31, 2026.
The two registry trees and CLAW have independent pins.
The census, shared-term subsets, heatmap record lists,
repository statistics and `data/site_audit.json` record the same revisions across all seventeen Mechs. Provenance checks reject a
mixture of snapshots. The corpora are read from isolated snapshots of committed
Git blobs, never from shared checkouts' uncommitted files.
Record statistics use those pinned commits. Merged-PR totals are all-time GitHub
counts queried during the refresh, rather than counts cut off at the pin time.
The headline PR total includes all 20 Mechs, `culturebotai-claw` and
`CultureBotAI.github.io`. The latter two, EdgeMech and the empty registries are in
`mech_stats.json` under `additional_repositories`. A registry moves to `mechs` when counted. The directory lists all 20 public CLAW members.
`.claude/skills/update-xmech-page/` documents the refresh procedure.

`data/site_audit.json` records each pinned revision, card source URL, count at the
pin, response hashes and merged pull-request total. `build_site_audit.py` derives
those fields; `_fleet/audit_notes.json` supplies the checked explanatory notes.
The dedicated Mech pages link to the same pinned repository revisions.

Card figures follow the published browsers, except CultureMech's generated
README inventory, DUFMech's frozen JSON worklist and the CMMMech/AIMech/CofactorMech/AssayMech Git-tree
inventories. CommunityMech's browser lists 512 communities; its repository
additionally includes thirty-seven isolates, so the census and statistics count 549.
DUFMech's 8,296 rows describe 6,127 unknown candidates, 373 historical DUFs and
1,796 EX_DUF families renamed away from former DUF/UPF names. These labels
describe metadata and naming history, not functional validation. All families
remain UNSCORED. Native family records with schema, evidence and history do
not replace the worklist in this census. AIMech counts 442 imported AIO concepts
and 1,490 maintained concepts; their NOT_REVIEWED/DRAFT states do not imply
scientific review. CofactorMech contributes 125 cofactor records (82 prosthetic groups, 31 coenzymes and 17 metal ions, with five records in two categories). The cofactor records include 120 causal graphs across 119 entries. AssayMech contributes 12 assay records (six METPO concepts and six operational assays). The aggregate label includes records, seed families and concepts.
PathwayMech contributes 330 records,
20,666 mechanistic edges and 131 taxa. Its KGX and SSSOM products are available in
the repository; their existence does not establish ingestion into kg-microbe.

CellStructureMech's pin contains 1,022 records, 873 GO-grounded, and TraitMech's
contains 1,162 records with 97.2% embedding coverage and 801 graph-bearing records.
NaturalProductMech records 840 evidence-supported producer claims; 216 records
describe biosynthetic pathways and 317 have causal graphs (815 individual
graphs after resolving 246 referenced components). The census keeps its existing
owner-record globs; it does not separately scan component files. Its
3,136-record total matches its landing page.
Live sites may advance after the pins;
`check_cards.py` applies its documented grace window before declaring them stale.

CultureMech's generated README and landing page now both distinguish 15,915
normalized records from 6,325 merged records. Its documentation requires GitHub
Actions publishing to carry the generated browser data and indexes. The card
checker retains the committed README as its stable count source.

Follow client-side meta refreshes from site roots to `pages/` or `app/`. Read
JavaScript-backed figures from their data files: MediaIngredientMech uses
`data/ingredients.json` (2,956 ingredients; 2,611 MAPPED), and ProteinTraitsMech
uses `data/facets.json` (429,421 records; 34 source labels). ProteinTraitsMech's
landing page, runtime `data/facets.json` and the YAML corpus agree on 429,421.

Reviewed-record counts are reported only where the measured corpus has a
schema-defined status that can mark a record REVIEWED. DUFMech's seed worklist has no such field even
though its separate native FamilyRecord schema does. A Mech without a measured
REVIEWED-bearing status still receives its merged-PR count and pinned
provenance, rather than an invented zero reviewed count. Activity covers 22 repositories.

The [CLAW governance snapshot](data/manifest.json) declares 20 public members (seventeen census
Mechs, GapMech, ScaleupMech and EdgeMech), 26 governed artifacts and 29 capabilities,
including record-review declarations. The added evidence-reference validation contract is
enabled for MediaIngredientMech, CellStructureMech and HabitatMech. The other seventeen
members record explicit reasons for leaving it disabled.
The capability table preserves CLAW's full
catalogue and recorded reasons. Capability adoption does not establish that all
CLAW workflows execute unattended.

The microbial Mechs license project-authored data under CC BY 4.0. ProteinTraitsMech attributes TIGRFAMs material in NCBI PGAP-derived records under CC BY-SA 4.0 and Pfam family data distributed through PGAP under CC0 1.0.
CofactorMech and AssayMech use CC0 for their code and schemas. AIMech's LICENSE-DATA explicitly covers AIO source
data and derived `data/aio` imports under CC BY 4.0; it does not specify a
data-license grant for maintained `data/curated` concepts. AIMech code is
BSD-3-Clause. Redistributed source material retains its applicable terms.

The kg-microbe integration was checked at [`eea8742`](https://github.com/Knowledge-Graph-Hub/kg-microbe/tree/eea874265c1a08d02aa84ed55f61350b30eb4407).
Its reviewed ingredient mappings and optional ingredient-context graph are
candidate inputs; production promotion and a graph release remain separate
review and validation steps. The graph and related pages preserve that
distinction.

The DUF nightly card check resolves the latest dated worklist on `main` through
GitHub directory metadata. Its pinned audit still records the frozen source
used for this page, so a new worklist cannot leave the live freshness check
reading the old snapshot indefinitely.


## Repository inventories and the kg-microbe comparison

CMMMech joins every Mech surface: ladder, card, graph node, vocabulary census,
shared-term edges, statistics and both support tables. The canonical corpus is
`data/records/**/*.yaml` and `*.yml`, matching its native CLI and CLAW manifest;
fixtures, reviews and history sidecars are not additional records. Its 713
records at `000fd9c1bad8e0de32a55b4bc1554d4a86696dae` have no REVIEWED-bearing
status slot. A null statistic makes no claim about scientific review artifacts.
Its record links use the pinned GitHub records, which match the census pin;
its website first deployed on October 12, 2026, and has its own
website-feature row. Its card checker counts a complete Git
tree inventory, rejects truncated API responses, and compares canonical paths
and blob hashes with `git ls-tree` at the pin. It never treats a README's
hand-maintained list as the live corpus size.

AIMech uses the same complete-tree count checker over its two canonical record
directories. Its 1,932 unique concept IDs are split across AIConcept imports and
CuratedAIConcept records. There is no REVIEWED-bearing field. Its website
first deployed on October 12, 2026, and has its own website-feature row. Pinned source links preserve the
directory and filename for each
record, with labels distinguishing imports from maintained concepts.
CofactorMech (`data/cofactors/*.yaml`) and AssayMech (`data/assays/*.yaml`) also use
the complete-tree count checker and pinned repository record links. Both also publish GitHub Pages browsers.

All sixteen corpora were rescanned at their refresh pins. CELEX, AIO,
arXiv and the registry aliases apply consistently to every row. The November 11
refresh reused the existing kg-microbe comparison after verifying its source
and namespace-registry hashes; it did not rescan the archive. Its counts remain
1,379,336 nodes and 64 tracked vocabularies.

kg-microbe is a **heatmap comparison**, outside Mech membership. It never joins
`roots.ORDER`, the Mech statistics, cards, capability table or shared-term edge
index. `_fleet/kg_microbe_source.json` pins the published **2025-03-07 core**
release asset by SHA-256, not current main or a locally rebuilt graph. Reproduce
its counts with:

```bash
python3 scripts/fleet/build_kg_microbe.py /path/to/kg-microbe-core.tar.gz
python3 scripts/fleet/build_data.py
python3 scripts/fleet/assemble_page.py
```

The script verifies the archive hash and reads the nested `merged-kg.tar.gz`
without extracting archive paths. It records the node-table hash and treats
one KGX node as one record. Counts scan all node fields (including xrefs and
prose) with the same prefix regex and normalization registry as Mech records;
repeat identifiers are repeat occurrences. Matching-node totals count each
node once per vocabulary. Edge rows, graph-local identifiers, metamodel terms
and namespaces outside the suite registry are excluded. This is coverage of
the tracked namespaces, not an exhaustive inventory of graph namespaces or a
count of distinct ontology terms. The release has 1,379,336 node records;
headers and blank lines are not nodes.

`data/kg_microbe_census.json` records the counts, source and `registry_sha256`
(the digest of `prefix_census.py`'s matched spellings and normalizations), independently of
Mech commit pins. Rerun `build_kg_microbe.py` whenever prefixes or aliases change
in `prefix_census.py` or `_fleet/kg_microbe_source.json` pins a newer `kg-microbe`
release; `build_data.validate_comparison()` and `tests/test_kg_microbe.py` reject a
census whose `registry_sha256` or `source` does not match. `assets/fleet/comparison-cells/` contains up to 300 node links
per populated cell with total counts and hashes, following the same cell format
as Mech records. Links open external term pages where available, otherwise the
source release with the node identifier shown in the label. Mech cell rebuilds
own only `assets/fleet/cells/` and cannot delete comparison assets.

`build_data.py` merges the comparison into `heat`, `voc` and `cells`, keeping
`order`, `indexed_voc` and `vocab_edges` exclusively Mech-derived. The embedded
`comparisons` metadata supplies the row identity and source note. Columns sort
by dataset coverage after DOI/PMID; Mech rows sort by tracked vocabulary count, with
biological-order ties. kg-microbe is always the final row, with a small gap
above it. Tests check
source and namespace-registry hashes, complete cell coverage, matching counts and isolation from
fleet membership and graph indexes.

See the [KG-Microbe map procedure](kgm-map.md) to refresh the graph-based record positions and the separate EdgeMech sample after generating the text-map labels.
