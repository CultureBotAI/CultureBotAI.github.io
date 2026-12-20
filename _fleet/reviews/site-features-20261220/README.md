# Website features checked on December 20, 2026

All 16 corpus catalogues have a working tree and filters for the content shown on record cards.
Eleven sites display a directed mechanism on at least one record. Fourteen have a corpus map.
Two of those use the shared CLAW viewer.

The [matrix](../../data/site_features.json) records 448 verdicts. Each one has a URL and a short
explanation. The [changes](changes.json) compare them with the [previous table](https://github.com/CultureBotAI/CultureBotAI.github.io/blob/039e1672dd4d60f015b0307c4f216e39a7289522/_fleet/data/site_features.json).
A null previous value indicates a new criterion.

## What the four new columns measure

| Column | What worked | Scope |
|---|---|---|
| Record tree | 16 of 16 | A category leads to an entry and its record. A link to a category subset also counts as category browsing when it can be opened directly. |
| Card features | 16 of 16 | A selected feature agrees with the card strip in both filter states. Unassessed content has a separate interpretation where available. This check samples a feature per browser. |
| Causal diagrams | 11 of 16 | An example record shows directed relationships and links or nearby evidence. The examples do not measure how many records have diagrams. AntibioticMech, CellStructureMech, CultureMech and MediaIngredientMech lacked qualifying examples. Biological mechanisms are outside AIMech’s scope. |
| CLAW maps | 2 of 14 map sites | The public view loads the shared viewer and a result opens a record. Twelve sites have their own viewers. AssayMech and CofactorMech have no corpus map, so this criterion does not apply. |

[HabitatMech](https://culturebotai.github.io/HabitatMech/pages/text-map/) shows 3,220 habitats.
[PathwayMech’s text map](https://culturebotai.github.io/PathwayMech/pages/map.html) covers 270
of 330 pathways. Its [sequence map](https://culturebotai.github.io/PathwayMech/pages/sequence-map.html)
can show 216 pathway centroids or 994 protein points. Opening a result with Enter worked in
each of the four views. A shared viewer does not require common embeddings or comparable distances.

The [directory](../../../_data/mech_trees.json) also links three projects outside the
scientific catalogue totals. At 320 and 1280 CSS pixels the
[edge tree](https://culturebotai.github.io/EdgeMech/tree.html) opened an occurrence, and the
[gap registry](https://culturebotai.github.io/GapMech/records/tree.html) and
[scale registry](https://culturebotai.github.io/ScaleupMech/tree.html) showed their empty states.
These routes have no weight in the 448 verdicts.

## Changes to existing criteria

Fourteen verdicts changed across the original 24 columns. Seven sites gained a route to
browse by category and three restored bookmarked filters. HabitatMech gained credit for
search and visible load errors. PathwayMech now reports map loading failures. CofactorMech
now has a domain-specific visualization.

The [first review](audit/) and [independent review](skeptic/) used separate Chrome sessions.
Both checked the deployment revision, the latest successful status and the served document’s
modification time. The first review recorded the deployment before and after each session.
Controls were exercised with real queries, filters, links, reloads, narrow viewports and
simulated data failures. A 390-pixel viewport tests layout. It cannot establish usability
on a physical touch device or with assistive technology.

The AssayMech pilot opened a tree record and tested the filter with three positive and
nine negative results. Rechecking category links and bookmarks resolved the initial
disagreements before the other 15 sites were checked. The pilot alone could not test
large catalogues, asynchronous search indexes or map loading.

[Editorial decisions](decisions.json) explain which evidence settled disputed results or
supplied a more specific example. The files named `verify-*.json` record the repeat checks.
On TaxonMech we waited for dynamic pagination to become visible before setting the domain.
A new tab then restored Bacteria. On HabitatMech, Show more reached all 310 water results,
including a working final link. The browser offered Retry for failed category loads, both
with a typed query and when opening a link.

## Follow-up issues

| Finding | Tracking issue |
|---|---|
| Long text extends beyond 390 pixels on two detail pages | [AIMech 510](https://github.com/CultureBotAI/AIMech/issues/510) and [HabitatMech 2527](https://github.com/CultureBotAI/HabitatMech/issues/2527) |
| Expanding all categories widens the browser by 10 pixels | [ProteinTraitsMech 1117](https://github.com/CultureBotAI/proteintraitsmech/issues/1117) |
| The antibiotic query displays 500 of 553 matches without a visible expansion control | [AntibioticMech 1400](https://github.com/CultureBotAI/AntibioticMech/issues/1400) |
| Typing after a sequence-map request fails replaces the error with a zero count | [AntibioticMech 1401](https://github.com/CultureBotAI/AntibioticMech/issues/1401) and [NaturalProductMech 1284](https://github.com/CultureBotAI/NaturalProductMech/issues/1284) |
| The Copper Biomining link to taxon 920 returned HTTP 404 | [CommunityMech 2716](https://github.com/CultureBotAI/CommunityMech/issues/2716) |
| Changing the theme leaves the body background unchanged | [PathwayMech 809](https://github.com/CultureBotAI/PathwayMech/issues/809) |

## Reproduction

Use Python 3.12, Node with Playwright, Chrome and the GitHub CLI. The checkout must include
the previous hub commit. From its root, run `python3 scripts/adhoc/publish_matrix_20261220.py`
to validate the two saved reviews and report the totals. Add `--write` only to regenerate
the dated matrix and changes. Check the rendered table with
`python3 -m unittest discover -s tests -p test_site_features.py` after assembling the hub.

For a fresh review use a separate worktree. The browser commands write dated evidence.
Run [the first browser](../../../scripts/adhoc/web_audit_20261220.cjs) and
[the independent browser](../../../scripts/adhoc/web_skeptic_20261220.cjs) with
`AssayMech --plan` then `AssayMech`. Check both JSON files before continuing.
Each launcher describes its observation and follow-up modes. Review each capture before
applying the site-specific judgment scripts. Repeat disputed checks with
[the targeted browser](../../../scripts/adhoc/verify_hub_disagreements_20261220.cjs).
The dated notes describe these deployments. Later observations require new judgments.
