# Integrating the public Mechs into X-Mech

## What the December 29 refresh missed

The public CLAW snapshot has 20 members. The record readers used a separate
16-project glob dictionary, and the recent-additions validator required every
catalogue to have five entries. A second roster limited cumulative PR counts to
those 16 projects plus CLAW and the hub. This omitted the RNA traits even though
the [browser](https://culturebotai.github.io/RNATraitsMech/) published all four.

The [first three RNA traits](https://github.com/CultureBotAI/RNATraitsMech/commit/01b0658da9b9c47a0fbb259dbb20d45d2d1224dd)
were added on December 25 UTC. [UNCG tetraloop](https://github.com/CultureBotAI/RNATraitsMech/commit/9538285efc465db7ba256f29b7f1e889c987f0eb)
followed on December 26. CLAW [admitted the project](https://github.com/CultureBotAI/culturebotai-claw/pull/1529)
on December 27. These are three different observations. Website deployments and
edits to an existing record do not establish when a concept was added.

## Plan and acceptance checks

1. Assign each public member a role and record source. Refuse missing decisions
   and unknown members. Compare the published matrices, cards, trees and activity
   against the manifest independently of the census.
2. Verify the two native registry trees before each acquisition. Count curated
   records only. Use the first nonempty inventory in the normal record pipeline
   and surface the change in the drift check. Never turn a failed read into zero.
3. Use a single frozen set of source revisions. Check AssayMech first, then RNA
   and the full fleet. Compare record totals, review fields, prefix counts, links,
   overlap examples and the PR subtotal for every participating repository.
4. Show distinct sections for CLAW admissions, additions and record updates.
   Describe EdgeMech's native comparisons separately from biological term
   overlaps. Test the rendered page and keyboard navigation at 320, 390 and 1280
   CSS pixels.
5. Exercise missing and duplicate members, empty registries, a first record,
   shortened recent lists and stale evidence in CI. Review the PR independently,
   record and correct findings, then request a merge decision before release.

The public website is the scope of this change. CLAW capability declarations,
native review decisions, source rights and the independently dated knowledge-gap
harvest keep their own meanings.

## Evidence for the additions

| Section | Check and evidence |
|---|---|
| Public scope | The [pinned CLAW manifest](../../data/manifest.json) has 20 public members. [Admission evidence](../../data/admissions.json) records the first main-branch entry for each public repository. ScaleupMech was the single-commit pilot before the full history scan. |
| RNA inventory | [Four native files](https://github.com/CultureBotAI/RNATraitsMech/tree/7d0eb2fb94b45553d98e0b1d3f19b38fb4c8115d/data/traits) at the [published revision](https://github.com/CultureBotAI/RNATraitsMech/commit/7d0eb2fb94b45553d98e0b1d3f19b38fb4c8115d). All four were proposed. [Schema](https://github.com/CultureBotAI/RNATraitsMech/blob/7d0eb2fb94b45553d98e0b1d3f19b38fb4c8115d/src/rnatraitsmech/schema/rnatraitsmech.yaml) uses the top-level status. |
| RNA navigation | The [browser](https://culturebotai.github.io/RNATraitsMech/) and seven routes were checked in Chrome at 390 and 1280 pixels, including the four trait links. [The classification rule](https://github.com/CultureBotAI/RNATraitsMech/blob/7d0eb2fb94b45553d98e0b1d3f19b38fb4c8115d/docs/DOMAIN.md#L37-L47) comes from ProteinTraitsMech. This is a schema relationship. |
| RNA evidence | The four records contain 17 PMID occurrences and four SO occurrences across three records. Only SO:0001008 qualifies for exact term comparison. [Sequence Ontology credit and rights](https://github.com/CultureBotAI/RNATraitsMech/blob/7d0eb2fb94b45553d98e0b1d3f19b38fb4c8115d/curation/SOURCE_RIGHTS.md#L24-L29) apply to the term and label. |
| EdgeMech | [Ten exports](https://github.com/CultureBotAI/EdgeMech/blob/0a3d6d72becb31c877ddc320097b98bb0570c087/docs/validation/full-native-overlap-20261107.md#L98-L109) contributed 1,082,786 assertions from four sources. [Review routing](https://github.com/CultureBotAI/EdgeMech/blob/0a3d6d72becb31c877ddc320097b98bb0570c087/conf/routing.yaml#L3-L12) is distinct from term matching. None of the 116 exact candidate occurrences inherited approval. |
| Sample | [The separate browser sample](https://github.com/CultureBotAI/EdgeMech/blob/0a3d6d72becb31c877ddc320097b98bb0570c087/docs/public-sample-browser.md) has 10,000 occurrences and 9,975 distinct triples. Its denominator is separate from both the native comparison and the record census. |
| Empty registries | The [GapMech](https://github.com/CultureBotAI/GapMech/tree/95dd8e7ce52938f5ebc9d2239e1353e890988f43/data/knowledge_gaps) and [ScaleupMech](https://github.com/CultureBotAI/ScaleupMech/tree/0e3e8bd09573e7559623e5fa664cc7f0cb2dac73/data/scale_transfers) trees contained zero native records. The discussion harvest retains 16 separately licensed sources. |

## Interpretation

Git history supplies a reproducible proxy for new records. Dates reflect the
author time of file additions or modifications in UTC. A metadata correction
counts as an edit. Git can miss a rename or a record replaced in place.
DUFMech uses first worklist appearances. Whole worklist edits cannot establish
a family-level change. The latest panels each select at most one record per
catalogue. These panels do not count scientific discoveries.

The acquisition pilot verified 12 AssayMech records and 22 METPO occurrences
on disk. An independent RNA run checked all four records, the review field,
two heatmap cells, the SO term, and the dates and destinations of recent entries.
The full refresh used the same pinned revisions across all record readers.

## Measured results

[Counts and dated examples by repository](../refresh-20261230/counts.md) · [Source checks at all 17 pins](claims.json)

| Measurement | Before | After |
|---|---:|---:|
| Public Mechs | 20 | 20 |
| Measured catalogues | 16 | 17 |
| Published card totals | 1,088,332 | 1,088,336 |
| Records in the underlying inventories | 1,088,369 | 1,088,373 |
| Positive Mech heatmap cells | 362 | 364 |
| Vocabularies including the independent KG-Microbe comparison | 163 | 163 |
| Pairs sharing at least one structured term | 80 | 80 |
| Repositories included in PR totals | 18 | 22 |
| Merged PRs | 8,680 | 8,762 |

CommunityMech has 37 additional isolate files outside its published count.
ProteinTraitsMech advanced three merged PRs and the website one. The remaining
78 reflect the wider scope, including 35 for RNATraitsMech, 28 for EdgeMech,
ten for GapMech and five for ScaleupMech. GitHub repository totals independently
matched all 22 search counts. The counts reflect the refresh time and exclude
this change.

The exact Sequence Ontology matcher adds four shared identifiers to the
CellStructureMech and ProteinTraitsMech pair. The other 79 overlaps retained
their identifiers and examples. No second catalogue cites the RNA term, so
RNA has a measured node without a term overlap. Its relationship with
ProteinTraitsMech appears under shared record formats.

The source checks reconciled 64 directed catalogue references and 13 hub
relationships. The existing inventories and cited files retained their content.
The recent-link check verified 41 Git paths at the pins and 59 public Pages
responses, covering 84 additions and 16 edits. A successful response from a
dynamic browser establishes the route. The RNA links were also opened in Chrome.

## Review checks

- [First-record release checks](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/824)
  now use the measured roster. Each registry fixture goes through an empty edit
  history, a move, a combined edit and move and a final move. The expanded page
  is checked with 13 existing release assertions, including repository counts,
  membership, capability rows and the website comparison.
- [Rename history](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/825)
  follows detected Git moves backwards. Recomputing all additions and updates
  reproduced the published inputs byte for byte. A move that Git classifies as
  deletion and addition can still get a new date.
- The [merge check](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/826)
  verified first-parent history and reproduced all 20 dates. The reported
  [missing import](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/827)
  did not reproduce. The monitor now imports the registry set directly and
  rejects a partial inventory.
- The [RNA browser check](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/828)
  uses the complete cell list. The [initial registry test](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/829)
  verifies the supported review count before and after the first edit and
  ignores README and directory placeholder files.
