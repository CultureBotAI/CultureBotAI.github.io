# X-Mech text map

The [map](/mechs/map/) puts records from different catalogues in one text
embedding space. The link next to Graph in `fleet_fragment.html` is part of the
generated hub navigation. The map has its own page so visiting the directory
does not download any coordinates or record shards.

## What a point represents

- The public record view uses every eligible census record except entries
  reserved for counts. The map uses the census readers for DUF families,
  native record IDs, public pages and pinned Git fallbacks. It includes
  CommunityMech isolate files even though the public card counts communities.
- The project view embeds each card's summary with the corresponding tree
  grouping. It includes EdgeMech and the two empty registries. Their profiles
  supply context without contributing record dots. Edge occurrences, gaps
  harvested from discussions and KG-Microbe comparison nodes are separate
  datasets.
- New members need the explicit decisions in `scripts/fleet/participation.py`.
  The release check compares membership in both directions. A nonempty
  registry enters the record view on refresh with the rest of the census.
- Each record contributes its label and up to 420 characters of an available
  top-level description. A taxon contributes its name and up to three lineage
  labels. Some records have only a name. Text is truncated to 64 tokens,
  including special tokens. Four protein display names collapse the repeated
  symbol in HAMAP template markup. The encoder reads the original name.
- Each input runs through the same pinned MiniLM model offline. The encoder
  mean-pools nonpadding tokens and normalizes the 384-dimensional vector.
  This keeps protein sequences, chemical fingerprints, individual website
  layouts and distances out of the cross-catalogue comparison.

## Interpreting neighbourhoods

A fixed seed selects up to 1,536 reference records per catalogue. This limits
the influence of the two largest catalogues on the layout. PaCMAP uses
Euclidean distance on unit vectors, which orders neighbours by cosine
similarity. Every other point is the weighted mean of the positions of its
eight nearest references, with weights proportional to
`exp(32 × cosine similarity)`. Positions are quantized to unsigned 16-bit
coordinates with the same scale on both axes. Several points can occupy
the same pixel. Use search and the result list to inspect them individually.

Suggestions use a separate inner product search in the original embedding
space. For each other catalogue, the best reference supplies a candidate.
The two highest scoring catalogues appear with scores rounded to three
decimals. Each pair also shows the hub's reviewed schema notes from
`XREFS`, including their evidence links. If the hub lists none, the
message is scoped to this comparison. A similar label may be incidental.
A causal link requires independent evidence. The 20 project positions come from
a separate PCA of the profile vectors.

The pinned CLAW web reader resolves destinations within one catalogue.
This hub needs links to multiple Pages sites and pinned Git files, incremental
label loading and a compact coordinate array for more than a million points.
The custom reader in `assets/mech-map.js` accepts only the hub's Pages host
and the organization's GitHub paths. It fetches the small position file first,
then loads compressed labels by catalogue and range. A full search can load
all ranges. Search stays in the browser.

## Build and release

Use a fresh worktree and the complete census snapshot. Keep the previous
`assets/mech-map` directory in a separate unused path under `.temp` while
rebuilding. Keep all cache files private. Install the optional environment
and use the [local model snapshot](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf).
The reader and CI need neither Torch nor model credentials.

```sh
uv venv .temp/mapenv --python 3.12
uv pip install --python .temp/mapenv/bin/python -r scripts/gaps/requirements-embeddings.txt -r scripts/fleet/requirements.txt
export MECHS_ROOT="$SNAP/mechs"
export NUMBA_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 VECLIB_MAXIMUM_THREADS=4
PY=.temp/mapenv/bin/python
"$PY" -B scripts/fleet/map_inputs.py plan
"$PY" -B scripts/fleet/map_inputs.py extract --only AssayMech
"$PY" -B scripts/fleet/map_inputs.py embed --only AssayMech
```

Verify 12 input lines and 12 unit vectors at the December 31 snapshot.
On a CPU host use `--device cpu` for both the pilot and the remaining
embeddings. The release uses Apple MPS. Float rounding can vary by runtime.
Vectors and source text remain local. Public revisions, hash commitments,
positions and suggestions identify the saved build.

```sh
"$PY" -B scripts/fleet/map_inputs.py extract --skip AssayMech
"$PY" -B scripts/fleet/map_inputs.py embed --skip AssayMech
"$PY" -B scripts/fleet/map_assets.py --plan
"$PY" -B scripts/fleet/map_assets.py --pilot AIMech
```

Verify the AIMech position and name counts and all profiles, then move
the pilot under `.temp` before running the full projection. The builder
refuses to mix builds. A multi-catalogue pilot can also exercise suggestions
with `--pilot AIMech RNATraitsMech TraitMech`.

```sh
"$PY" -B scripts/fleet/map_assets.py
"$PY" -B scripts/fleet/check_text_map.py --compare-cache
"$PY" -B scripts/adhoc/audit_text_map_20261230.py matches --only RNATraitsMech
"$PY" -B scripts/adhoc/audit_text_map_20261230.py matches
python3 scripts/fleet/assemble_page.py --check
python3 -m unittest discover -s tests
node scripts/adhoc/check_mech_map_20261230.cjs --preview .temp/preview 390
node scripts/adhoc/check_mech_map_20261230.cjs --preview .temp/preview 320 1280
```

The preview checks need Playwright with Chrome and the Fleet page workflow's
Jekyll artifact at the path shown. After release use `--live 390`, then
`--live 320 1280`. The route audit accepts `routes --only RNATraitsMech`
and `routes`. It checks one destination per catalogue plus all seven RNA
records, and each profile link. An HTTP response can be a client-side shell.
The browser test verifies actual interactions on the map.
