# Website features checked on December 29, 2026

The 20 public Mech sites received 560 ratings under the [same 28 criteria](../../data/site_features.json)
as the previous audit. Twenty-seven ratings changed. Of these, 22 describe the
new [GapMech explorer](https://culturebotai.github.io/GapMech/).

| Feature | Present | Partial | Missing | Inapplicable |
|---|---:|---:|---:|---:|
| Record tree | 17 | 2 | 1 | 0 |
| Card features and filters | 18 | 0 | 1 | 1 |
| Causal diagrams with evidence | 11 | 0 | 5 | 4 |
| Shared CLAW map viewer | 2 | 0 | 13 | 5 |

All 16 census catalogues have working record trees and content filters. EdgeMech
also has both. RNATraitsMech has filters and four proposed traits. The GapMech
and ScaleupMech registry trees have no curated entries to open. The diagram
criterion requires one working example and says nothing about the fraction of
records with diagrams. The two shared viewers are on HabitatMech and PathwayMech.

## Evidence and decisions

The [first reviewer](audit/) and [independent reviewer](skeptic/) used separate
Chrome sessions on each catalogue. Both opened the AssayMech tree, reached the
catalase test and found three records with links and nine without. The reviewers
compared rendered controls, record destinations, evidence, narrow layouts and
simulated data failures. The [editorial decisions](decisions.json) reconcile
disagreements and select more precise evidence. The [catalogue changes](changes.json)
and the [other four project rows](../../data/project_sites.json) can be compared
against [the previous hub](https://github.com/CultureBotAI/CultureBotAI.github.io/tree/d1abbeefd8cf959d15094068502bf90687854a7c/_fleet/data).

The [additional site checks](projects/deployments.json) covered 19 routes on four
projects at 1280 and 390 CSS pixels. The checks verified successful deployments
and response modification dates. A separate pass confirmed all 20 deployed revisions
and 159 distinct evidence URLs after removing fragments. A successful HTTP response
checks delivery. The interactive checks sampled records and controls in desktop
Chrome, including narrow viewports. Physical touch and assistive technology were
outside this review.

- **GapMech.** The November 14 explorer snapshot has 3,830 discussions in 2,550
  records. The default map showed 1,187 active discussions. Hover exposed a question
  and its source ID. Enter opened a discussion that survived a reload. These
  discussions are separate from the empty curated registry and the later
  [claims report](https://culturebotai.github.io/GapMech/claims-and-gaps/).
- **Build evidence.** The [CultureMech growth review](https://culturebotai.github.io/CultureMech/pages/media_growth_review.html)
  and [PathwayMech text map](https://culturebotai.github.io/PathwayMech/pages/map.html)
  each identify the deployed revision. Both now meet the version criterion.
- **Licensing and downloads.** EdgeMech states that it has no repository-wide license.
  The site does not supply the two licenses required by the rubric. RNATraitsMech
  and ScaleupMech link repository material, qualifying for partial download credit.
- **Diagram counts.** The earlier capture included reusable SVG markers. The
  [MCSA:1 check](verify-DiagramProtein.json) found 20 directed paths and one marker.
  [Aerobic respiration](verify-DiagramTrait.json) and [Wood–Ljungdahl](verify-DiagramWood.json)
  have 7 and 14 paths. [PWY-6543](verify-DiagramMetaCyc.json) and
  [GO:0036040](verify-DiagramGO.json) have 16 and 17. On the
  [yogurt page](verify-DiagramCommunity.json) the downstream diagram has two paths.
  The separate interaction network has eight. The raw indicator count in the
  first pass is retained as `arrowIndicators`.
- **Search and layout.** [HabitatMech](verify-HabitatSearch.json) showed all 310
  hits after expansion. [TaxonMech](verify-TaxonMech.json) restored Bacteria after
  pagination was ready. [AntibioticMech](verify-AntibioticMech.json) stopped at
  500 of 553 matches. Linked tags widened the [anisomycin page](verify-NaturalProductShort.json)
  to 409 pixels and [another alkaloid page](verify-NaturalProductMech.json)
  to 464 pixels in a 390-pixel window. [NaturalProductMech #1291](https://github.com/CultureBotAI/NaturalProductMech/issues/1291)
  tracks the layout fix.

## Reproducing the checks

From the repository root with Python 3.12 and the fleet requirements installed,
run the following to validate the two saved catalogue reviews and compare all rows.

```sh
python3.12 scripts/adhoc/publish_matrix_20261220.py --date 2026-12-29 --base d1abbeefd8cf959d15094068502bf90687854a7c
python3.12 scripts/adhoc/verify_matrix_20261229.py
```

For live HTTP checks, add `--only GapMech --live` to the second command before
running with `--live` alone. Current deployments may have changed.
For a new browser review, use fresh output directories. This round used
`XMECH_AUDIT_EDITION=20261229` for the [primary browser](../../../scripts/adhoc/web_audit_20261220.cjs)
and [repeat checks](../../../scripts/adhoc/verify_hub_disagreements_20261220.cjs),
and `SKEPTIC_BATCH=20261229` for the [independent browser](../../../scripts/adhoc/web_skeptic_20261220.cjs).
Run the browser plans and AssayMech pilot first. For the four additional sites
start with [the GapMech pilot](../../../scripts/adhoc/verify_directory_sites_20261228.cjs)
and check its receipt before the other three. The [project analysis](../../../scripts/adhoc/directory_review_20261229.py)
checks the saved observations before updating the rows. Reassess dated judgments
against each fresh capture before publishing.
