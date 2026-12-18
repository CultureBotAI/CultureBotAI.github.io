# Finding records by the content they contain

Give readers two ways to answer the same question. In the sidebar, select records with or without a particular kind of content. On each result card, show a small heatmap strip of those same features in the same order. A user looking for records with citations but without a diagram should be able to make that selection, scan the remaining cards and open a relevant record.

This is a feature of individual Mech catalogues. The existing X-Mech directory rates whole websites. Its “Filters” criterion can be satisfied by filtering on a category, and its presence does not establish per-record content filtering. [Fleet website criteria](../../data/site_features.json) · [Map unification plan](map-unification-plan.md)

## Choosing a Mech’s features

- Start with a reader task and a section or artifact they can actually open. Useful candidates include cited evidence, a drawn diagram, sequence links, a structure, measurements and cross-references. Name the content precisely. “Diagram” means that particular record has a rendered diagram. “Graph data” can refer to a table of nodes and edges. A citation says that the record lists a source.
- Measure each candidate on the full catalogue release. Select a short set, usually three to six, that splits the catalogue into useful groups. A rare feature can earn a slot if people seek it out. Leave invariant fields out of the strip. Keep the chosen order and meaning stable for that release across searches, filters, sorts and pages.
- The Mech owns the data predicate, human-readable label and evidence in the detail view. Use a versioned profile with stable keys and explicit state rules. Build or index each record’s states once and feed both the filter and the card from them. On sharded sites, include these states in the search index or its compact sidecar. Fetching every detail page merely to fill its cells would make corpus-wide filtering unreliable.

Use the second implementation to extract the reusable parts into CLAW: the ordered feature and state format, the visual strip, and fixtures for matching several positive and negative constraints. The native browser keeps its index, search, pagination and record predicates. A common fixture should give the same matching record IDs in a server-rendered table and a sharded card browser.

| State | Example | Filter behaviour |
|---|---|---|
| Recorded | At least one qualifying citation appears on the record. | Matches “Recorded”. |
| Not recorded | The published source for this record was checked and lists no qualifying citation. | Matches “Not recorded”. This describes documentation, not the underlying biology. |
| Not assessed | The relevant source has not been scanned, or the assessment provenance is unknown. | Keep it out of both known-state results. Offer “Not assessed” if there is a useful cohort. |
| Inapplicable | The facet applies to a different entity type in a mixed catalogue. | Label it separately and keep it out of presence and absence counts. |

An index that fails to load needs its ordinary loading or error state. Preserve the distinction between a failed request and an assessed record with missing content.

## Card and filter interaction

Place the strip in the metadata area below the record title or identifier. For a table browser, put it in the record cell or in a compact, labelled column. Keep one fixed slot per feature, including when the state is negative. Use a filled or outlined cell and a visible mark so presence survives monochrome, forced colours and dark themes. Give each feature a recognisable short label or initial keyed to a visible legend. A user should be able to decode any cell on a phone without hover. The strip is informational and contributes a complete text equivalent without adding a tab stop per cell.

Use independently labelled native controls under **Record content**. Each control starts at **Any** and can require **Recorded** or **Not recorded**. Combine constraints across features with AND and with the browser’s existing search, type and taxon filters. Count distinct matching records across the entire index before pagination. Provide a zero-result message and a keyboard-operable reset. Preserve existing query parameters, deep links and return navigation. If a browser supports static browsing, render the strip and its text with the card even when scripting is disabled.

For example, a four-cell strip with the labels **Refs · Diagram · Seq · Links** and the marks **✓ · – · ? · ✓** means the record contains references and links, lists no diagram, and has no completed sequence assessment. It matches **References recorded** plus **Diagram not recorded**. It does not match **Sequence not recorded**.

## Rollout and verification

The 16 corpus catalogues expose different kinds of material. These are candidates to measure in each published index before choosing the default strip.

| Catalogue | Optional content worth checking |
|---|---|
| AIMech, CMMMech | AIMech has aliases, cited claims and ontology mappings. For CMMMech, check criticality assessments, cited observations and rendered diagrams. |
| AssayMech, CofactorMech | Check linked records, cited evidence and documented research gaps independently in each catalogue. An intentionally empty section should leave its cell unfilled. |
| CommunityMech, CultureMech, MediaIngredientMech | For communities, check interaction descriptions and linked resources. For media recipes, check parent or variant links and references. For ingredients, check aliases, mappings, component lists and dataset links. |
| HabitatMech, TaxonMech | For habitats, check associated taxa, broader habitats and rendered diagrams. For taxa, check synonyms, strain entries and external references. |
| CellStructureMech, TraitMech | Check illustrations or evidence in a structure entry and synonyms or cross-references in a trait entry. In either catalogue, count a displayed diagram separately from a native graph field. |
| AntibioticMech, NaturalProductMech | Check chemical depictions, cited sources and record cross-references. A depiction that appears on every card has little value as a filter. |
| DUFMech, ProteinTraitsMech | For families, check linked datasets and documented assertions. For protein traits, consider linked domains, cited evidence and available diagrams. Determine these from a complete index or explicit assessment status. |
| PathwayMech | The pilot selects four varying fields. Of 330 records, 211 list a PMID or DOI publication identifier, 321 have protein participants, one has a detailed reaction mechanism, and four have biosynthetic gene clusters. All 330 have curated edges, so that legacy filter stays out of the strip. Participants can qualify by type or accession. Sequence availability is a separate property. [Working pilot and checks](https://github.com/CultureBotAI/PathwayMech/pull/903) |

EdgeMech’s public sample browser would need an occurrence-specific profile for provenance and review. ScaleupMech can define its profile when it has curated entries to browse. GapMech can do so when it publishes a catalogue. [Scope of the 19-Mech audit](README.md)

1. Pilot on PathwayMech’s compact result cards. Its current generator already emits per-record content flags and links the cards to stable record pages. Measure the actual variation before choosing the visible features, and preserve bookmarks for the current positive-only grounding filter. [Existing record predicates](https://github.com/CultureBotAI/PathwayMech/blob/782f2dba25c9cace9a32858a11e023d041ca4d90/src/pathwaymech/cli.py#L191)
2. Test a table catalogue, such as AIMech or CMMMech, against the same state and layout rules. Their row data already contain counts. Test curated and imported records separately where the applicable content differs. [AIMech rows](https://github.com/CultureBotAI/AIMech/blob/main/src/aimech/templates/record_table.html) · [CMMMech rows](https://github.com/CultureBotAI/CMMMech/blob/main/src/cmmmech/templates/record_table.html)
3. Test a partially assessed catalogue and a sharded browser before a fleet rollout. DUFMech distinguishes unscored evidence from a known count. ProteinTraitsMech and TaxonMech require tests where matches lie beyond the first loaded page. Benchmark the full-index query and the amount of data needed for the first usable result against the current browser. [DUFMech dashboard](https://github.com/CultureBotAI/DUFMech/blob/main/src/dufmech/dashboard.js) · [ProteinTraitsMech browser](https://culturebotai.github.io/proteintraitsmech/browse.html) · [TaxonMech browser](https://culturebotai.github.io/TaxonMech/pages/browse.html)
4. For each subsequent browser, record the chosen predicates, source revision, full-corpus distribution and known gaps. Verify the built site, then the deployed default browser, before recording adoption. Track the three results separately: filters operate on presence and absence, each card shows the corresponding states, and navigation and counts work across the whole catalogue.

**Acceptance on every browser**. Compare the rendered cells and filter counts to independently counted source records. Exercise one combined positive and negative query, a zero-result query, search, sort, reset, direct URL reload and back navigation. Test a mobile and desktop viewport, keyboard-only operation, and a textual reading of the strip. Open records on opposite sides of a facet and verify the content that justified each state. Check unknown and inapplicable rows explicitly where supported.
