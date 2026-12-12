# Record-content browser measurements

Across complete catalogues, the content-facet candidates added 6,276 compressed bytes before filtering became usable in DUFMech (+2.6%), 82,877 in TaxonMech (+1.0%) and 125,330 in ProteinTraitsMech (+0.74%). Five paired trials exercised each complete index. A separate ProteinTraitsMech route measured the smaller download for a 64-record category. [Fleet acceptance plan](https://github.com/CultureBotAI/CultureBotAI.github.io/pull/658) · [Rollout tracker](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/663)

## Opening the browser

“First link” is the first linked record in the DOM. “Search ready” requires visible native controls and the first batch of results. The DUF and Taxon pages publish linked static rows before the interactive index is available. ProteinTraitsMech loads one native shard for the selected category. Its unscoped search opens the bookmarked `ECOD:` query with native label sorting and loads all 73 listing shards.

| Browser | Encoded bytes at first link, baseline → candidate | Encoded bytes at search ready, baseline → candidate | Change at search ready | Median time to search ready, baseline → candidate |
| --- | ---: | ---: | ---: | ---: |
| DUFMech, 8,296 records | 12,192–19,198 → 14,932–22,391 | 240,758 → 247,034 | +6,276 (+2.6%) | 89.1 → 97.3 ms |
| TaxonMech, 626,048 records | 10,663–24,225 → 12,168–30,281 | 8,054,452 → 8,137,329 | +82,877 (+1.0%) | 752.1 → 781.2 ms |
| ProteinTraitsMech, 64 records in the selected category | 37,654 → 45,046 | 37,654 → 45,046 | +7,392 (+19.6%) | 73.4 → 77.6 ms |
| ProteinTraitsMech, 429,421 records | 16,870,145 → 16,995,475 | 16,870,145 → 16,995,475 | +125,330 (+0.74%) | 1,079.1 → 1,097.2 ms |

Each first-link byte range gives the minimum and maximum observed. Script downloads, including TaxonMech's 12,562-byte decompression library, can finish on either side of that DOM update. The complete compressed HTML shells grew from 9,169 to 9,673 bytes in DUFMech and from 5,977 to 6,994 in TaxonMech. Each search-ready byte count was stable across all five trials. [DUFMech receipt](record-content-duf-20261212.json) · [TaxonMech receipt](record-content-taxon-20261212.json) · [ProteinTraitsMech category receipt](record-content-proteintraits-20261212.json)

## Query response

The native query timer starts at the input event. It stops after the browser displays the expected cohort count, mounts the complete first batch of linked results and shows the expected record link in the first row. The receipts give the exact first URL and row count for every trial. The values below give the median in milliseconds, followed by the observed range. Asynchronous updates are sampled on animation frames. The ProteinTraits measurements include its native input scheduling. A separate Chrome fixture exercises counts that arrive ahead of replacement links and first links that arrive ahead of the remaining rows. [Query fixture](../../scripts/adhoc/check_record_content_benchmark_query.cjs)

| Browser and scope | Input | Matches | Baseline, ms | Candidate, ms |
| --- | --- | ---: | ---: | ---: |
| DUFMech, complete catalogue | `PF28257` | 1 | 2.9 (2.8–3.1) | 3.8 (3.5–4.1) |
| DUFMech, complete catalogue | `DUF` | 6,532 | 6.2 (6.1–6.4) | 8.0 (7.5–8.3) |
| TaxonMech, complete catalogue | `NCBITaxon:3796088` | 1 | 39.6 (36.9–40.4) | 40.3 (38.9–43.5) |
| TaxonMech, complete catalogue | `NCBITaxon:3` | 86,718 | 40.6 (40.4–41.0) | 47.1 (46.7–50.5) |
| ProteinTraitsMech, structure-architecture category | `CATH:` | 43 | 129.2 (126.3–140.4) | 129.4 (126.2–140.0) |
| ProteinTraitsMech, structure-architecture category | `ECOD:` | 21 | 132.9 (131.8–134.1) | 133.3 (132.0–133.7) |
| ProteinTraitsMech, complete catalogue | `CATH:1.10` | 1,423 | 278.5 (276.6–279.2) | 280.2 (277.0–280.8) |
| ProteinTraitsMech, complete catalogue | `ECOD:` | 45,113 | 350.8 (347.4–356.4) | 351.2 (343.9–363.9) |

Each unscoped ProteinTraitsMech run observed all 73 listing responses and verified 60 linked cards for each search. The median navigation-to-first-link time was 1,073.7 ms on baseline and 1,087.3 ms on the candidate. [ProteinTraitsMech complete-catalogue receipt](record-content-proteintraits-global-20261212.json)

## Sources and method

| Browser | Baseline | Candidate |
| --- | --- | --- |
| DUFMech | [949a822](https://github.com/CultureBotAI/DUFMech/commit/949a82228cd25b2d03fbc6616860b79c849d743a) | [882aeb6, PR #490](https://github.com/CultureBotAI/DUFMech/pull/490/commits/882aeb62b8816304ce418b47468d714541348020) |
| TaxonMech | [6eda22d](https://github.com/CultureBotAI/TaxonMech/commit/6eda22d06bbe7133713428ec9ffa7118d7e61d0b) | [48ea6cc, PR #286](https://github.com/CultureBotAI/TaxonMech/pull/286/commits/48ea6cce26c26d40566e0b3dd924add227c701d5) |
| ProteinTraitsMech | [9417f97](https://github.com/CultureBotAI/proteintraitsmech/commit/9417f9784445fd6683823daeadc3565e34161644) | [dd9e6d5, PR #1565](https://github.com/CultureBotAI/proteintraitsmech/pull/1565/commits/dd9e6d558502f8dd0cb3d28cd63c0673c2957603) |

The command served both versions from the same loopback server and GitHub Pages project path. A real cold-browser canary checked the persisted bytes and query results before each timed collection. Each batch warmed server-side file reads and compression, then ran five pairs in alternating order. Each measured trial used a fresh Chrome 159.0.8154.58 context at 1,280 × 850, with the HTTP cache and service workers disabled. The site pairs ran serially. The receipts record each resource and its SHA-256 digest. The harness verified each DUFMech and TaxonMech response against its pinned Git blob. For ProteinTraitsMech it checked the revision, browser code, release manifest and expected listing shards against a frozen digest manifest. Its native baseline rebuild reproduced the published 429,421-record manifest. Twenty deliberate input mismatches exercised both releases and both ProteinTraits routes. [ProteinTraits input contract](../../scripts/adhoc/benchmark_record_content_proteintraits_inputs.json) · [Provenance check](../../scripts/adhoc/check_record_content_proteintraits_inputs.cjs)

Byte counts include the complete encoded HTML body and other same-origin response bodies Chrome had finished receiving at the milestone. The server used gzip level 6 for text and transferred existing gzip artifacts as stored. Each encoded byte count was checked against the actual response body on the server. These measurements exclude HTTP headers, TLS, partially received subresources and external traffic. Timings end at DOM readiness and are sensitive to local CPU scheduling. The five observations characterize this Chrome version on one host.

### Reproduction

The benchmark accepts two directories containing the exact site artifacts and their source revisions. Set `PLAYWRIGHT_MODULE` to the installed Playwright package and `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to the Chrome executable. For DUFMech and TaxonMech, use the `pages/` directories from separate Git checkouts of the revisions above.

```sh
node scripts/adhoc/benchmark_record_content_browsers.cjs \
  --adapter taxon --baseline "$BASELINE_PAGES" --candidate "$CANDIDATE_PAGES" \
  --baseline-ref 6eda22d06bbe7133713428ec9ffa7118d7e61d0b \
  --candidate-ref 48ea6cce26c26d40566e0b3dd924add227c701d5 \
  --canary baseline --out .temp/taxon-canary.json
```

Replace `--canary baseline` with `--runs 5` and choose a different output path for paired measurements. The `duf`, `proteintraits` and `proteintraits-global` adapters take the same arguments. For ProteinTraits, point the command at each complete native `docs/` release, including `data/facets.json` and the listing shards. Run `jq -f scripts/adhoc/summarize_record_content_benchmarks.jq RECEIPT.json` to reproduce medians and ranges. [Benchmark helper](../../scripts/adhoc/benchmark_record_content_browsers.cjs) · [Category adapter](../../scripts/adhoc/benchmark_record_content_proteintraits.cjs) · [Whole-catalogue adapter](../../scripts/adhoc/benchmark_record_content_proteintraits_global.cjs)

To rebuild the ProteinTraits releases, run `python scripts/build_docs_index.py` in each pinned checkout with its tracked `docs/data/chebi.json` lookup present. Both versions use Git blob `9798eb118bc1f31a38a012490414b1867d09ec6c`. Run `node scripts/adhoc/check_record_content_proteintraits_inputs.cjs BASE_DOCS CANDIDATE_DOCS` to check the reconstructed releases and the deliberately altered inputs.

### Additional project-path checks

The project-path Chrome check covered all 12 AssayMech, 122 CofactorMech and 512 CommunityMech records and verified the HTTP status, record title and ID on sampled linked details. A 404 at the expected AssayMech or CofactorMech URL failed the check. CultureMech's no-JavaScript link reached its 15,915-row normalized index. Its interactive index returned seven records with a publication tag and retained the selection after opening a matching detail and going back. EdgeMech returned 9,900 unassessed occurrences and reached its static catalogue under `/EdgeMech/catalogue/1.html`. [Project-path check](../../scripts/adhoc/check_record_content_project_paths.py)

Tested revisions were [Assay e84b3d9](https://github.com/CultureBotAI/AssayMech/commit/e84b3d98a956ede117f4e6fcd75b410cf2c63ef9), [Cofactor d4333b2](https://github.com/CultureBotAI/CofactorMech/commit/d4333b20e14f005484cec136555ef25330ffdf42), [Community 0dbc540](https://github.com/CultureBotAI/CommunityMech/commit/0dbc540e1e5e30e4bf633915aabb6006a5ab284c), [Culture 9ee3cc3](https://github.com/CultureBotAI/CultureMech/commit/9ee3cc3a48372024e667dda7f4fa5102d029a0e0) and [Edge 417206b](https://github.com/CultureBotAI/EdgeMech/commit/417206b57d9d9fb53f75998f163eb02fac912d03).
