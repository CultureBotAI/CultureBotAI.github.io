# December 4 website feature checks

The November 19 audit rates 24 features on sixteen corpus sites. Nine sites subsequently deployed a different revision. Each site-named JSON file records the successful deployment before and after its December 4 Chrome check, the served HTTP Last-Modified date, desktop and 390-pixel browser measurements, and the results of a known-identifier search, unmatched query, filter, sort and reset. The nine checks opened 63 distinct site evidence URLs. Audit dates use America/Los_Angeles.

The four files ending in `-counts.json` add focused measurements. AIMech and PathwayMech include downloaded index cardinalities. PathwayMech includes the counts declared by its KGX export manifest. MediaIngredientMech records the NaCl canonical URL and the detail URL reached by following it. DUFMech records the five different leading family identifiers obtained by selecting the five sort orders directly on the family table.

The files ending in `-verdicts.json` reconcile all 216 criteria across the nine sites.

- For AntibioticMech, HabitatMech, NaturalProductMech and TraitMech, 28 live evidence URLs returned the same Git blob as both deployments. The full published pages trees and root redirects matched across revisions, apart from HabitatMech’s separate term-request report. Each criterion identifies its published resource and November browser evidence. The December catalogue controls and layout checks supplement this comparison.
- For AIMech, CellStructureMech, DUFMech, MediaIngredientMech and PathwayMech, the complete Chrome checks exercised desktop and fresh and resized mobile views, query and sort controls, URL restoration, theme persistence, and data-request failure and recovery where applicable. The compact receipts preserve measurements for each evidence route, content and link comparisons with the previous audit, and a reference from every verdict to its observations. Complete working captures stay in the ignored audit directory. AIMech’s earlier schema-documentation URL still returns 404. The MediaIngredientMech bulk download used in the feature judgment is `data/ingredients.json`; the older candidate `all_ingredients.json` still returns 404.

Three Chrome drivers stalled during shutdown. CellStructureMech had already saved its closing deployment check. DUFMech and MediaIngredientMech had saved their last requested download. A separate postflight verified that both captures contained the requested pages, actions, recovered failures and downloads and that the same successful deployments still served the sites. The compact receipts include the postflight time, deployment status and raw-capture checksum. The November Group B helper writes a historical `checked_on` literal in its raw output. The December observation dates come from the actual UTC start and postflight timestamps.

To repeat a check from the repository root, use a Python environment with Playwright, installed Chrome and authenticated GitHub read access. Use a new output file for each observation.

```sh
python scripts/adhoc/check_feature_routes_20261204.py AIMech --output .temp/AIMech-routes.json --plan
python scripts/adhoc/check_feature_routes_20261204.py AIMech --output .temp/AIMech-routes.json
python scripts/adhoc/check_feature_counts_20261204.py AIMech --output .temp/AIMech-counts.json
```

For one of the four sites with unchanged evidence, run `scripts/adhoc/verify_feature_byte_identity_20261204.py` with a Mech name, `--mechs-root` pointing to local clones and a new `--output` path. For one of the five full checks, run `scripts/adhoc/recheck_feature_verdicts_20261204.py` with the Mech name and a fresh integer `--attempt`. Run `scripts/adhoc/summarize_feature_verdicts_20261204.py` with the same name and attempt and a new `--output` file. The supplemental `--postflight` mode applies only to a fully populated Group B capture awaiting its closing deployment check.
