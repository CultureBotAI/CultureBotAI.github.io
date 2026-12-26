---
name: check-xmech-activity
description: Count new PRs, merges and commits across the public X-Mech fleet since the last published X-Mech refresh and since each member's own GitHub Pages deployment. Use for activity totals, per-repository breakdowns, or how many commits each site trails its default branch.
---

# Check X-Mech activity

Work read-only from a full CultureBotAI.github.io checkout. Use authenticated
`gh` and Python 3.12 with `scripts/fleet/requirements.txt`. Keep sibling
checkouts untouched. Use the published manifest for membership, including
infrastructure. Report the catalogue subtotal separately when useful.

1. Check the planned roster offline. Run one member through the live query
   and verify the release time, PR numbers, head, deployment and error fields.
   Use the same command and output location for the full fleet after that passes.

   ```bash
   activity=scripts/adhoc/xmech_pages_activity.py
   if ! test -f "$activity"; then
     activity="$HOME/.codex/skills/check-xmech-activity/scripts/xmech_pages_activity.py"
   fi
   python3.12 -B "$activity" --plan
   python3.12 -B "$activity" --json --only ProteinTraitsMech
   ```

2. Run `python3.12 -B "$activity" --json`. Omit `--json` for a Markdown table.
   The start is the first successful build carrying the last published change
   to `mechs.md` or the audit pins, even if that change's own build failed.
   Later unrelated hub builds leave that start time intact. If the published
   revision is missing locally, use a current full hub checkout. Keep unknown
   fields marked unverified and cite any failed checks. A partial run exits 1
   and leaves affected totals null.

3. Lead with the UTC interval, verified count, fleet size and totals. Link the published
   hub commit and give per-member counts. Each interval excludes its start and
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
