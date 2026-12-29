---
name: check-xmech-activity
description: Count new PRs, merges and commits across the public X-Mech fleet since the hub refresh and each member's GitHub Pages deployment. Show overall totals, a Mech-by-MacBook table, then a MacBook breakdown with local branches and worktrees. Include the M5 and Intel when available. Use for activity reports or how many commits each site trails its default branch.
---

# Check X-Mech activity

Work read-only from a full CultureBotAI.github.io checkout. Use authenticated
`gh` and Python 3.12 with `scripts/fleet/requirements.txt`. Keep sibling
checkouts untouched. Use the published manifest for membership, including
infrastructure. Report the catalogue subtotal separately when useful.

1. Check the planned roster offline. Run one member through the live query
   and verify the release time, PR numbers, deployment and machine coverage.
   Use the same command and output location for the full fleet after that passes.

   ```bash
   activity=scripts/adhoc/xmech_pages_activity.py
   if ! test -f "$activity"; then
     activity="$HOME/.codex/skills/check-xmech-activity/scripts/xmech_pages_activity.py"
   fi
   python3.12 -B "$activity" --plan
   python3.12 -B "$activity" --json --only ProteinTraitsMech
   ```

2. Run `python3.12 -B "$activity"` for Markdown tables. To keep the evidence,
   save `--json` output privately, then run
   `python3.12 -B "$activity" --from-json REPORT.json` on that same snapshot.
   This renders the tables offline without contacting GitHub or the Macs again.
   The start is the first successful build carrying the last published change
   to `mechs.md` or the audit pins, even if that change's own build failed.
   Later unrelated hub builds leave that start time intact. If the published
   revision is missing locally, use a current full hub checkout. Keep unknown
   fields marked unverified and cite any failed checks. GitHub failures exit 1
   and leave affected totals null. Optional Mac failures are reported separately.

3. Use the table order below in the answer as well as in the saved report. Lead
   with the UTC interval, verified count and fleet size. Link the published
   hub commit. Each interval excludes its start and
   includes the cutoff. Opened and merged PRs overlap by `both`. Merges include
   earlier PRs and other base branches. `to_default` counts merges into the
   default branch. Never add these categories together.

4. Distinguish three commit counts. `hub.commits` counts default-branch history
   by committer time, including merge commits. `native.commits` compares the
   verified deployed SHA to the observed head. Each site's PR window starts
   at its own deployment success. `since_pin` compares catalogue heads with
   the census revisions, which can predate the hub release. Link nonzero gaps
   using `https://github.com/OWNER/REPO/compare/BASE...HEAD`.

A commit gap alone cannot establish a visible change. For a content audit use
`check-xmech-updates`. Do not dispatch a workflow or edit the site during this check.

## Report tables

1. **Overall.** Give the totals since the hub refresh and separately since
   each site's own deployment. Include PRs opened and merged, merges to the
   default branch, default-branch commits and distinct local commits.
2. **By Mech.** Show every selected public member, including zero-activity
   members, with GitHub counts and one local commit column per configured
   MacBook. Include distinct commits across Macs, those outside the default
   branch and a total row. Preserve unavailable columns.
3. **By MacBook.** Include each configured machine, its coverage, active Mechs,
   local commits, commits seen only there, commits outside the default branch,
   new PR head matches and a distinct total. Give the number of commits shared
   between machines. Use unknown for unread histories and zero for measured
   inactivity. Call out partial coverage. Skip this table in GitHub-only mode.
4. **Individual deployments.** Keep the per-site dates, PR counts and commit
   gaps in the report. Link that report when summarizing the first three tables.

## Activity on the Macs

Include the configured machines by default. Report every machine's coverage
and availability, with a separate deduplicated total across reachable Macs.
Read `machines` and `machine_union` in the JSON. Keep individual machine
data private. Use `--github-only` when the user wants only published activity.

- Check the canonical checkout in `~/Documents/VIMSS/ontology/Mechs` on each
  machine, sibling clones with a Mech-name prefix and checkouts in the
  corresponding `~/agent-work` folders or their immediate children. Also check
  `.temp/claw/.temp/<Mech>` in registered onboarding worktrees immediately under
  the hub's `.temp` directory. Skip archived copies and symlinked release paths.
  Include linked worktrees even when their shared Git directory is elsewhere.
  Skip registered submodules inside agent and release checkouts. Verify
  each origin. Include local branches and registered worktree heads, including
  detached heads. Exclude remote-tracking refs and uncommitted edits. Report
  shallow or skipped clones as partial. The probe reads Git history directly
  without fetching or writing files.
- Report commits by committer time since the hub update and since each site's
  deployment. Count a commit once per repository and SHA. The GitHub report
  already includes the default-branch commits. Never add the two totals.
- A new PR matches a machine when its current head appears in the recent local
  history. This establishes presence only. A commit outside main can be part of a
  squashed PR. `unmatched` means outside main with no observed ancestry from PR
  heads updated in the time window. Check the relevant branch before calling
  anything unpushed. Keep unavailable hosts distinct from zero activity.

The private file `~/.codex/skills/check-xmech-activity/machines.json` maps
labels to connections. For example, `{"Local":{"local":true},"Lab":{"ssh":["lab","lab.local"],"host_key":"lab.local"}}`
uses two routes to the same trusted SSH identity. Without this file the skill
checks GitHub only. Each run retries configured routes using noninteractive
SSH and strict host key checks. Remote Macs need Python 3.9+ and Git 2.37+
with access to their checkouts. Keep connection details out of the repository.
