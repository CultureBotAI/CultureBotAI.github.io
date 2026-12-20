# X-Mech directory refresh on December 20, 2026

The [card total](counts.md) rose by 13 to 1,088,332. HabitatMech gained 11 records and
AssayMech gained two. The totals cover 16 corpus catalogues. EdgeMech brings CLAW membership
to 17 and the public directory lists 19 projects. The census also covers 37 community
isolates, which the directory excludes from its count of 512 communities.

| Source | Evidence |
|---|---|
| Pinned records, card figures and deployed figures | [Site audit](../../data/site_audit.json) and [count changes](counts.md) |
| Assay categories, habitat status, cofactor diagrams and protein attribution | [Source review](claims.md) and [Git object checks](claims.json) |
| Website features on the served sites | [Two independent browser reviews](../site-features-20261220/README.md) |
| Membership and scope | [CLAW snapshot](../../data/manifest.json) and [infrastructure check](../../infrastructure.json) |

The acquisition time was 08:35:27 UTC. The [CLAW revision](https://github.com/CultureBotAI/culturebotai-claw/commit/eebaea9bbd7b5afbe68ec3f179378ad8c1bbc38f)
is separate from the 16 catalogue pins. Merged pull request counts reflect the GitHub queries
at build time. The knowledge-gap browser retains its own dated source observations. Its
infrastructure reference was regenerated from the updated EdgeMech declaration. Its 3,830
discussion items and eight candidates did not change.

## ProteinTraitsMech deployment

The [six commits since the previous deployment](https://github.com/CultureBotAI/proteintraitsmech/compare/9e47cafc5424d4135582ddd7150f41afddadd1ed...d3cbb624da941fd774ee191ca3f65a02e89f22b4)
did not trigger a Pages publication. After approval, we dispatched the existing Pages workflow
on main. [Run 50602803156](https://github.com/CultureBotAI/proteintraitsmech/actions/runs/50602803156)
published `d3cbb624da941fd774ee191ca3f65a02e89f22b4`. Deployment 8701712670 began at
08:42:18 UTC and succeeded at 08:42:45 UTC. The served document had a Last-Modified time
of 08:42:37 UTC.

The [landing page](https://culturebotai.github.io/proteintraitsmech/) and
[facet index](https://culturebotai.github.io/proteintraitsmech/data/facets.json) agreed on
429,421 entries. The site reports 39,591 reviewed, 388,656 seeded and 1,174 proposed entries.
A [tree](https://culturebotai.github.io/proteintraitsmech/trait-tree.html) test at 320 and
1280 CSS pixels opened CDD:cd00001 in the browser. The evidence filter split the catalogue
into 78,875 entries with references and 350,546 without. The independent checks
[record the deployment and interactions](../site-features-20261220/skeptic/ProteinTraitsMech.json).
The [expanded category list still overflows](https://github.com/CultureBotAI/proteintraitsmech/issues/1117)
on a narrow screen.

## Reproducing the refresh

Use the [refresh procedure](../../../.claude/skills/update-xmech-page/SKILL.md) with
an isolated `SNAP` directory and a complete local Git object store for each corpus.
For this historical snapshot reconstruct `revisions.json` from the committed audit
as described in step 11. The acquisition helper’s `--pin` option queries current main
and belongs only in a new acquisition.

1. Check out the recorded CLAW revision and verify the public manifest. Run
   [freeze_hub_20261220.py](../../../scripts/adhoc/freeze_hub_20261220.py)
   with `--plan`, then `--only AssayMech`, saving stdout to `$SNAP/freeze-canary.log`.
   Reopen the checkout and check 12 records before continuing with `--all` and
   `$SNAP/freeze.log`. The sparse clones borrow objects from the existing repositories.
2. Run [build_hub_20261220.py](../../../scripts/adhoc/build_hub_20261220.py) with `--plan`
   and `--canary`. The pilot read back 12 records and 22 METPO occurrences. It established
   that a single pinned corpus could be read and its counts saved. The full run with
   `--run` separately checks cross-catalogue overlaps, cell assets, statistics and recent entries.
3. Check the [source evidence](claims.md) before applying the dated edits in
   [hub_claims_20261220.py](../../../scripts/adhoc/hub_claims_20261220.py) and
   [refresh_hub_pins_20261204.py](../../../scripts/adhoc/refresh_hub_pins_20261204.py).
   The link check uses `--base 039e1672dd4d60f015b0307c4f216e39a7289522`
   and `--snapshot "$SNAP"`. Both helpers preview their edits without `--apply`.
   A CommunityMech pilot checked 15 links before the remaining pages were updated.
4. Follow the [website review](../site-features-20261220/README.md). Rebuild the site
   audit and assemble the page. Regenerate the [count comparison](counts.md) with
   [compare_hub_20261220.py](../../../scripts/adhoc/compare_hub_20261220.py) and `--write`.
5. Run [verify_hub_data_20261220.py](../../../scripts/adhoc/verify_hub_data_20261220.py)
   with `--screen` for the changed text and `--recent HabitatMech` before `--recent all`.
   Git links resolve against pinned objects. The HTTP check verifies HTML delivery for
   dynamic routes. It cannot establish that every requested record rendered in the browser.
6. Use [check_hub_release_20261220.cjs](../../../scripts/adhoc/check_hub_release_20261220.cjs)
   with `--preview DIR 390` on the Jekyll preview artifact, then 320 and 1280.
   This uses the preview HTML and styles with the branch’s cell and overlap files.
   The `--live` mode checks those bytes against the served site after deployment.
