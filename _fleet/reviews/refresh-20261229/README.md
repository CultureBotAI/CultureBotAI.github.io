# X-Mech refresh on December 29, 2026

The [16 catalogue revisions](../../data/site_audit.json) were captured by
22:39:27 UTC. The census counted 1,088,369 records. The project cards total
1,088,332 because CommunityMech lists 512 communities on its card and includes
37 additional isolates in the census. Both counts are unchanged.

| Question | Where to check |
|---|---|
| Which catalogues changed and how did their records change? | [Source comparison](claims.md) and [Git object checks](claims.json) |
| How do the cards, census, reviewed records, merged PRs, heatmap and overlaps compare with the last edition? | [Per-project comparison](counts.md) |
| Which features can a reader use today? | [Website review](../site-features-20261229/README.md) with 28 criteria for each of 20 sites |
| Which projects belong to CLAW? | [Manifest](../../data/manifest.json) at [the checked revision](https://github.com/CultureBotAI/culturebotai-claw/commit/86b15e0b9ef0e143eca697e1188a735df99cf758) |

The website matrix and the support matrix include all 20 members. The 16
catalogues supply the record data and recent additions. EdgeMech, GapMech,
RNATraitsMech and ScaleupMech have separate website checks. The merged PR total
includes the 16 catalogues, CLAW and this website. GitHub supplies those counts
at build time. They include automated work. The total rose from 8,620 to 8,680.
The catalogues accounted for 40 additional merges, CLAW for 11 and the hub for
nine. A second check against the GitHub GraphQL repository totals agreed on all 18.

The rebuild verified 362 catalogue record lists across the heatmap and 80
overlap files. All 163 vocabulary columns, matching record counts and shared
terms stayed the same. Source links advanced in 19 CultureMech record lists,
12 overlap files and five recent entries. All 80 recent entries still qualify.
We checked 35 paths in Git and received HTML from the other 45 destinations.

## Deployed revisions

Fifteen catalogue deployments matched the frozen revisions at review time.
The [ProteinTraitsMech site](https://culturebotai.github.io/proteintraitsmech/)
served 429,421 records. Its [one newer repository change](https://github.com/CultureBotAI/proteintraitsmech/compare/b6c9489690908a90dddf270969a2fb7cfccb4301...3153e1bf719d75d3d70fdae62fb34c2adf213278)
affected documentation and triage tooling. The website review cites the deployed
revision. The census cites the newer source revision.

The [GapMech explorer](https://culturebotai.github.io/GapMech/) now supports
discussion search, a map and term comparisons. The hub's own knowledge-gap
snapshot keeps its earlier 3,830 discussions and eight candidates. Only the
EdgeMech source reference changed in that build.

## Reproducing the refresh

Use the [refresh procedure](../../../.claude/skills/update-xmech-page/SKILL.md)
with a fresh isolated `SNAP` and full local Git histories. For a replay, create
`$SNAP/revisions.json` from the site audit as described in step 11 and check
out the recorded CLAW revision. Running `--pin` would select today's heads.
For the following checks use `--base d1abbeefd8cf959d15094068502bf90687854a7c`
where a comparison is required.

1. Verify the public manifest. Run [freeze_hub](../../../scripts/adhoc/freeze_hub_20261220.py)
   with `--plan` and then `--only AssayMech`. Check the 12 records and save
   stdout to `$SNAP/freeze-canary.log`. Run `--all` with stdout in `$SNAP/freeze.log`.
2. Run [build_hub](../../../scripts/adhoc/build_hub_20261220.py) with `--plan`
   and `--canary`. The pilot read back 12 AssayMech records and 22 METPO
   occurrences. Only the full run exercises cross-catalogue overlaps and the
   complete heatmap. Use `--run` and then `--verify`. The GitHub totals can
   advance during a replay.
3. Run [claims](../../../scripts/adhoc/claims_20261220.py) and
   [refresh_hub_pins](../../../scripts/adhoc/refresh_hub_pins_20261204.py)
   with the base above and `--snapshot "$SNAP"`. For every claims command add
   `--output _fleet/reviews/refresh-20261229/claims.json`. Preview the claim checks
   with `--plan` and `--only AssayMech` before collecting the full comparison.
   The link update used `--only culturemech.md` before the remaining pages.
   Follow the [website review](../site-features-20261229/README.md) and
   check the gap build against its own [CLAW contract](https://github.com/CultureBotAI/culturebotai-claw/commit/014bbb6324d4c017b2868a4f88bf6acaa00e68d6).
4. Run `scripts/fleet/build_site_audit.py --snapshot "$SNAP"` and
   `scripts/fleet/assemble_page.py`. Use [compare_hub](../../../scripts/adhoc/compare_hub_20261220.py)
   with the base above and `--date 2026-12-29`, first with `--pilot` and then
   with `--write`.
5. Run [verify_hub_data](../../../scripts/adhoc/verify_hub_data_20261220.py)
   with that base and `--screen` on the staged changes. Use `--recent HabitatMech`
   before `--recent all`. This verifies Git paths and delivery of HTML. For dynamic
   routes, the check covers the application shell.
6. Use [check_hub_release](../../../scripts/adhoc/check_hub_release_20261220.cjs)
   with `--preview DIR 390` on the Jekyll CI site, then 320 and 1280. The preview
   uses the branch's cell and overlap assets. Use `--live` after publication to
   compare the two sampled files with the served bytes.
