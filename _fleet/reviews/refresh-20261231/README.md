# X-Mech card refresh, December 31, 2026

The [scheduled Fleet page check](https://github.com/CultureBotAI/CultureBotAI.github.io/actions/runs/52990737283)
flagged growth in two catalogues. The new counts agree with the published listings and the
inventories frozen at 21:04:32 UTC. The [comparison](counts.md) covers all 17 catalogues
and the five other repositories in the activity total.

| Catalogue | Previous | Published | Evidence |
|---|---:|---:|---|
| [RNATraitsMech](https://culturebotai.github.io/RNATraitsMech/) | 4 | 7 | “7 traits · 11 publications · 7 proposed” on [deployment 8982718569](https://github.com/CultureBotAI/RNATraitsMech/commit/7c67e2162c309fc9bfbdbd029c93a72049afdee8) |
| [CofactorMech](https://culturebotai.github.io/CofactorMech/) | 122 | 125 | “Showing 125 of 125 records.” on [deployment 8975517309](https://github.com/CultureBotAI/CofactorMech/commit/931f8bbbc2e400734c55428cc2aa050ca9e336a8) |

The [RNA additions](https://github.com/CultureBotAI/RNATraitsMech/compare/7d0eb2fb94b45553d98e0b1d3f19b38fb4c8115d...7c67e2162c309fc9bfbdbd029c93a72049afdee8)
are the AAUAAA hexamer, invariant small-subunit rRNA nucleotide and RNA-catalyzed
ribonuclease P activity. All four earlier files also changed. The RNase P proposal
uses the Gene Ontology to describe activity. Its [source notes](https://github.com/CultureBotAI/RNATraitsMech/blob/7c67e2162c309fc9bfbdbd029c93a72049afdee8/curation/SOURCE_RIGHTS.md#L31-L41)
distinguish the term from the experimental evidence.
The identifier `GO:0004526` connects the RNA catalogue to
[CellStructureMech](../../../assets/fleet/edges/CellStructureMech--RNATraitsMech.json)
and [ProteinTraitsMech](../../../assets/fleet/edges/ProteinTraitsMech--RNATraitsMech.json).
Those two new pairs bring the overlap count from 80 to 82.

The [cofactor additions](https://github.com/CultureBotAI/CofactorMech/compare/1919112e8b8a824d370def41ea549f67349aca0f...931f8bbbc2e400734c55428cc2aa050ca9e336a8)
add one entry in each category. The published category counts are “82 records” for
prosthetic groups, “31 records” for coenzymes and “17 records” for metal ions.
Five records occur in two categories. The [inventory recount](claims.json) found
120 causal graphs across 119 records and 247 cross-catalogue links. The 41
provisional ingredient links cite 40 paths and 36 distinct identifiers.

[PathwayMech](https://culturebotai.github.io/PathwayMech/pages/index.html) still lists
330 records. Its [pinned landing page](https://github.com/CultureBotAI/PathwayMech/blob/8ba586d69dd6ba321ab78b9de7c888152b369b67/pages/index.html)
shows “Taxa represented” 131, “Mechanistic edges” 20,666 and “Distinct references”
10,359. The [secondary recount](secondary-fleet.json) agrees.
The [PathwayMech cell for the PR prefix](../../../assets/fleet/cells/PathwayMech--PR.json)
contains one pathway with four occurrences. Here `PR` means Protein Ontology.
The heatmap now has 164 vocabularies and 369 populated cells.

## Text map

The [release index](../../../assets/mech-map/index.json) covers 1,088,353 records
and 20 project profiles. The census includes 26 TraitMech records reserved for
aggregate counts. The map includes 37 CommunityMech isolates outside that project's
card count. All 148 map files passed comparison with the local inputs. Independent
cosine checks covered both suggestions for each RNA trait and three records per
other catalogue. All seven RNA destinations returned HTTP 200.

## Browser checks

We compared two sets of Chrome observations for the original 16 catalogues and
checked the four additional sites separately. We refreshed the evidence dates
for RNATraitsMech, CofactorMech and PathwayMech, where published claims changed.

The RNA catalogue showed one match for the GNRA label and one for its identifier.
The publication filters split the seven records into four with multiple publications
and three without. Seven routes were checked in Chrome at 1280 and 390 CSS pixels.
Two Chrome sessions on CofactorMech returned 103 records with links and 22 without.
Reset restored all 125. The catalogue, biotin record and category tree fit 390 pixels.
On PathwayMech all 330 records now have publication IDs. The
[PWY-6543 diagram](https://culturebotai.github.io/PathwayMech/pages/records/MetaCyc_PWY-6543.html)
has 34 directed edges and the
[GO:0036040 diagram](https://culturebotai.github.io/PathwayMech/pages/records/GO_0036040.html)
has 21, excluding SVG markers. The [feature table](../../data/site_features.json)
dates these three rows separately from the December 29 baseline.

## Reproduction

Follow the [refresh procedure](../../../.claude/skills/update-xmech-page/SKILL.md).
Use the revisions from the [site audit](../../data/site_audit.json) for a replay.
The comparison base is [9f1ed65](https://github.com/CultureBotAI/CultureBotAI.github.io/commit/9f1ed659a38e8ca7376a0cad34c26cabeeaccdaf).
Keep new receipts separate from this directory.

1. Run `scripts/adhoc/freeze_hub_20261220.py` and `scripts/adhoc/build_hub_20261220.py`
   with their AssayMech pilots. The census pilot verified 12 records and 22 METPO
   occurrences. Run the full build and verify its outputs. GitHub PR totals can change.
2. Use `scripts/adhoc/claims_20261220.py` with the snapshot, base and a fresh
   `--output` file. Repeat with `--current` for the revised citations. For secondary counts
   use `scripts/adhoc/count_secondary_20261109.py` with `--snapshot` and `--output-dir`.
3. Repeat the [browser checks](../site-features-20261229/README.md) with fresh receipts.
   The RNATraitsMech check uses `verify_directory_sites_20261228.cjs`.
   Rebuild the [text map](../../text-map.md) with the same public record pins.
4. Run `scripts/adhoc/compare_hub_20261220.py` with the base and `--date 2026-12-31`.
   Use the printed result to compare with the saved report.
