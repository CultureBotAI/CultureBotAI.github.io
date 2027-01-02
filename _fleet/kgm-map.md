# KG-Microbe map

[Record map](/mechs/kgm/) · [Separate sample of edge occurrences](/mechs/kgm/?mech=EdgeMech)

This map reuses the [CommunityMech reference](https://github.com/CultureBotAI/CommunityMech/blob/d30504698ae9665889461d0af4299b878c230fb9/conf/embedding_references.json)
for the full June 26, 2026 KG-Microbe graph. The degree-normalized DeepWalk SkipGram v3
matrix has 2,433,979 node IDs and 512 dimensions. Its SHA-256 and byte size are pinned
in `scripts/fleet/kgm_reference.py`. The smaller December experiment used a training
split with edges removed. All source vectors and intermediate records stay private.

## Eligibility and interpretation

The December 31 census supplies all 17 denominators and source revisions. The same
logical readers, public record order and destinations power the text map. Two
empty registries have no denominator. The EdgeMech sample has a separate pinned
public manifest, separate total and separate view. Its positions use the same
projection. The census for the older KG-Microbe heatmap comparison is independent.

- Each record must have an exact ID match to a verified vector. Prefer the record's
  own identifier. Next try explicit mappings, then the structured relationships
  allowlisted by field in `kgm_coverage.py`. Only use identifiers from the first
  nonempty tier. Normalize numeric OBO PURLs to CURIEs. Ignore prose, citation
  lists, evidence locators and generic edge predicates. A parent or example taxon
  is a link, never an equivalence assertion. TaxonMech uses only the focal taxon,
  so a common lineage ancestor cannot qualify a missing species.
- Count each public record once. Require at least one in five of all records by
  exact integer comparison. Keep the 26 count-only traits in the denominator.
  Hidden entries, missing IDs and excluded projects produce no public points.
  The coverage table distinguishes matches on the native ID, mapping fields and
  linked IDs. The primary point set contains 806,382 records from 14 catalogues.
- CommunityMech here includes the census isolates and uses any matched taxon.
  The [native view](/CommunityMech/community_umap.html) separately requires half
  of declared taxon IDs and uses the newer community inventory. EdgeMech shows
  7,178 of 10,000 public occurrences with at least one matching endpoint.
  Endpoint similarity conveys neither direction nor a scientific verdict.
- Average the distinct matched vectors and L2-normalize. Sample up to 512 distinct
  input sets per qualifying record catalogue with seed 20261230. Deduplicate
  across catalogues, fit PaCMAP to the resulting 5,692 landmarks, then place each
  other distinct set by weighting its eight nearest landmarks by
  `exp(32 * (cosine - best_cosine))`. Scale both views together. Equal node sets
  share coordinates. The list provides access to coincident records and node IDs.
  A projected distance is exploratory and may distort the original similarity.

## Offline refresh

Use a new private directory under the ignored `.temp/`. Use the census checkout
procedure in [the fleet guide](README.md) with `MECHS_ROOT` pointing at the
frozen clones. Check that the text-map label shards are from the same census.
The EdgeMech checkout goes under `$WORK/sites-src/EdgeMech`. Use its pinned
public sample only. Check the revision and sampling policy again on update.
Use Python 3.13 with NumPy 2.4.2, PyYAML 6.0.3, PaCMAP 0.9.1, faiss-cpu 1.14.3
and jsonschema 4.26.0. Keep OMP, BLAS, Accelerate and Numba at one thread.

```sh
python scripts/fleet/kgm_reference.py "$REFERENCE" "$WORK/kg"
python scripts/fleet/kgm_inputs.py "$WORK/inputs" HabitatMech
python scripts/fleet/kgm_coverage.py "$WORK" HabitatMech
python scripts/fleet/kgm_map.py "$WORK" "$WORK/pilot" --pilot HabitatMech
```

Inspect the pilot's index, coordinates and a label shard before expanding.
Pass all census names from the pinned roster as the final arguments to the input
reader. Then run the coverage join for the roster and EdgeMech, and the map
builder without `--pilot` into a new empty directory. Compare the coverage and
review changes to field choices and matches. Replace `assets/kgm-map` as one unit,
run `python scripts/fleet/assemble_page.py` and the test suite. CI verifies
the public release without accessing private vectors.

Run `scripts/adhoc/kgm_browser_20270102.py --site <built-site> --canary`
and then omit `--canary` for all project routes. Omitting `--site` checks
the published site. Publish the hub first. The native-site links use
`https://culturebotai.github.io/mechs/kgm/?mech=NAME` and require no copies
of the coordinates. The dated site inventory, isolated checkout and link
helpers under `scripts/adhoc/` document this rollout. Check each site's build
and source instructions before reusing them.

After building a native site in `$WORK/sites-src/`, run
`python scripts/adhoc/kgm_check_links_20270102.py "$WORK" HabitatMech --browser`
with Playwright and Chrome. The check tests keyboard focus, viewport bounds and
pointer targets at phone and desktop widths. Use `--live` after deployment to
follow the actual link into the shared map and verify the filtered results.
For a release status check, put each PR URL in `$WORK/NAME-pr` and omit both
flags. Compare the local and remote heads before publishing.
