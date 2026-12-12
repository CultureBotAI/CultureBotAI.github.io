# Record-content browser measurements

The content-facet candidates added 6,276 compressed bytes before filtering became usable in DUFMech and 82,877 bytes in TaxonMech. Five paired trials exercised the complete index in each browser. A separate ProteinTraitsMech comparison measured its 64-record structure-architecture category. [Fleet acceptance plan](https://github.com/CultureBotAI/CultureBotAI.github.io/pull/658) · [Rollout tracker](https://github.com/CultureBotAI/CultureBotAI.github.io/issues/663)

## Opening the browser

“First link” is the first linked record in the DOM. “Search ready” requires visible native controls and the first batch of results. The DUF and Taxon pages publish linked static rows before the interactive index is available. The ProteinTraits category loads its first 60 records through its native shard.

| Browser | Encoded bytes at first link, baseline → candidate | Encoded bytes at search ready, baseline → candidate | Change at search ready | Median time to search ready, baseline → candidate |
| --- | ---: | ---: | ---: | ---: |
| DUFMech, 8,296 records | 12,192–19,198 → 13,211 | 240,758 → 247,034 | +6,276 (+2.6%) | 113.7 → 118.0 ms |
| TaxonMech, 626,048 records | 10,663–23,225 → 12,168–24,730 | 8,054,452 → 8,137,329 | +82,877 (+1.0%) | 781.7 → 765.7 ms |
| ProteinTraitsMech, 64 records in the selected category | 37,654 → 45,046 | 37,654 → 45,046 | +7,392 (+19.6%) | 82.6 → 84.2 ms |

Each first-link byte range gives the minimum and maximum observed. Script downloads can finish on either side of that DOM update. TaxonMech's 12,562-byte decompression library explains the spread within both versions. The complete compressed HTML shells grew from 9,169 to 9,673 bytes in DUFMech and from 5,977 to 6,994 in TaxonMech. Each search-ready byte count was stable across all five trials. [DUFMech receipt](record-content-duf-20261212.json) · [TaxonMech receipt](record-content-taxon-20261212.json) · [ProteinTraitsMech category receipt](record-content-proteintraits-20261212.json)

## Query response

These are native text searches available in both versions. The interval starts with the input event and ends when the browser shows the expected full result count and a matching card. The values give the median in milliseconds, followed by the observed range. Async results are sampled on animation frames, so the ProteinTraits measurements include its native input scheduling.

| Browser and scope | Input | Matches | Baseline, ms | Candidate, ms |
| --- | --- | ---: | ---: | ---: |
| DUFMech, complete catalogue | `PF28257` | 1 | 2.8 (2.8–3.3) | 3.8 (3.6–4.0) |
| DUFMech, complete catalogue | `DUF` | 6,532 | 6.3 (6.2–6.7) | 8.0 (7.7–8.5) |
| TaxonMech, complete catalogue | `NCBITaxon:3796088` | 1 | 36.7 (35.2–39.0) | 40.5 (39.4–44.1) |
| TaxonMech, complete catalogue | `NCBITaxon:3` | 86,718 | 33.0 (32.2–33.5) | 35.1 (34.9–39.1) |
| ProteinTraitsMech, structure-architecture category | `CATH:` | 43 | 127.3 (126.0–138.9) | 135.1 (124.2–138.7) |
| ProteinTraitsMech, structure-architecture category | `ECOD:` | 21 | 131.0 (130.1–131.8) | 131.4 (130.6–132.0) |

## Sources and method

| Browser | Baseline | Candidate |
| --- | --- | --- |
| DUFMech | [949a822](https://github.com/CultureBotAI/DUFMech/commit/949a82228cd25b2d03fbc6616860b79c849d743a) | [882aeb6, PR #490](https://github.com/CultureBotAI/DUFMech/pull/490/commits/882aeb62b8816304ce418b47468d714541348020) |
| TaxonMech | [6eda22d](https://github.com/CultureBotAI/TaxonMech/commit/6eda22d06bbe7133713428ec9ffa7118d7e61d0b) | [48ea6cc, PR #286](https://github.com/CultureBotAI/TaxonMech/pull/286/commits/48ea6cce26c26d40566e0b3dd924add227c701d5) |
| ProteinTraitsMech | [9417f97](https://github.com/CultureBotAI/proteintraitsmech/commit/9417f9784445fd6683823daeadc3565e34161644) | [dd9e6d5, PR #1565](https://github.com/CultureBotAI/proteintraitsmech/pull/1565/commits/dd9e6d558502f8dd0cb3d28cd63c0673c2957603) |

The command served both versions from the same loopback server and GitHub Pages project path. One real cold-browser canary checked the persisted bytes and query results before timed collection. Each batch warmed server-side file reads and compression, then ran five pairs in alternating order. Each measured trial used a fresh Chrome 159.0.8154.58 context at 1,280 × 850, with the HTTP cache and service workers disabled. The site pairs ran serially. The receipts record each resource and its SHA-256 digest. DUFMech and TaxonMech were also checked against their immutable Git blobs. The ProteinTraits receipt identifies the published baseline manifest and category shard.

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

Replace `--canary baseline` with `--runs 5` and choose a different output path for paired measurements. The `duf` and `proteintraits` adapters take the same arguments. Run `jq -f scripts/adhoc/summarize_record_content_benchmarks.jq RECEIPT.json` to reproduce medians and ranges. [Benchmark helper](../../scripts/adhoc/benchmark_record_content_browsers.cjs) · [ProteinTraits category adapter](../../scripts/adhoc/benchmark_record_content_proteintraits.cjs)

### Additional project-path checks

The recorded-content browsers were also exercised under their production-style project paths. AssayMech, CofactorMech and CommunityMech covered all 12, 122 and 512 current records respectively. CultureMech returned seven records with a publication tag and retained the selection through record navigation. EdgeMech returned 9,900 unassessed occurrences and reached its static catalogue under `/EdgeMech/catalogue/1.html`. [Project-path check](../../scripts/adhoc/check_record_content_project_paths.py)
