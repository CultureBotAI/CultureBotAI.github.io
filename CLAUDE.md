# CLAUDE.md

Guidance for Claude Code and other agents working in this repository. It is
tracked, so changes to it go through a pull request like any other file (#173).

## Repository overview

The CultureBotAI organization's GitHub Pages website, showcasing the kg-microbe
knowledge graph and the X-Mech suite of autonomous knowledge factories for
microbial cultivation research. The site is led by Dr. Marcin P. Joachimiak at
Lawrence Berkeley National Laboratory.

- Website: https://culturebotai.github.io
- This directory (`CultureBotAI.github.io/`) is the git repository root. All
  paths below are relative to it.

## Technology stack

- Static site generator: Jekyll on GitHub Pages, Minima theme, Kramdown.
- Deployment: GitHub Pages builds and serves `main`; merging to `main` deploys.
- CI builds the site with Jekyll. Check the deployed HTML when verifying public links and anchors.

```bash
bundle install
bundle exec jekyll serve      # http://localhost:4000
bundle exec jekyll build
```

## Git workflow

Branch before the first edit, open a pull request for every change, review it
adversarially as a separate read-only pass, file each finding as an issue, and
merge only with the maintainer's go-ahead. Changes merged to `main` deploy.

## Site structure

- Content pages: `index.md` (homepage), `about.md`, `research.md`, `resources.md`, `publications.md`
  (papers, preprints and presentations; the canonical numbered bibliography), `kg-microbe.md`,
  `marcin-joachimiak.md`, `culturemech.md`, `mediaingredientmech.md`, `communitymech.md`,
  `microgrowagents.md`, `knowledge-gaps.md` (the knowledge-gap browser; see `_gaps/README.md`) and
  `mechs.md` (the generated X-Mech hub).
- `mech-trees.md` lists native tree pages at `/mechs/trees/` using `_data/mech_trees.json`.
- `IMPLEMENTATION_SUMMARY.md` - internal change log for the X-Mech page additions; listed in
  `exclude:` in `_config.yml`, so it is not deployed.
- `_config.yml` - site configuration, `header_pages` navigation order, plugins, `exclude:`;
  `Gemfile` - Ruby dependencies.
- `_layouts/default.html`, `_layouts/home.html`, `_layouts/page.html`, `_includes/head.html`,
  `_includes/footer.html` - Minima overrides; the site header comes from the Minima theme itself
- `assets/custom.css` defines the site palette. Project card colours live in
  `_fleet/fleet_fragment.html`.
- `.github/workflows/fleet-page.yml` - the only CI; runs the tests, the fleet page and knowledge-gap
  checks and a Jekyll build, and nightly the checks against CLAW's live manifest and the Mech sites
- `.claude/skills/` - `update-xmech-page` (the refresh procedure), `check-xmech-updates` (a
  read-only check of whether GitHub Pages serves `main` and what a refresh would change, using
  `scripts/fleet/check_updates.py`), `check-xmech-activity` (PR and commit counts since the
  hub refresh and individual Pages deployments) and `review-open-issues` (backlog triage)
- The organization profile lives in `CultureBotAI/.github` at `profile/README.md` (#213).

## Architecture notes

### Content management
Content pages use Jekyll front matter with `layout`, `title`, `description` and `permalink`;
`jekyll-seo-tag` generates the metadata from `_config.yml`, overridden per page in front matter.
Navigation follows `header_pages` in `_config.yml`; the X-Mech pages (culturemech,
mediaingredientmech, communitymech) sit between `research.md` and `resources.md` to follow the data
flow from recipes to ingredients to communities.

### The X-Mech Suite page

`mechs.md` (`/mechs/`) is **generated**. Edit its sources, never the page:
`_fleet/mechs_template.md` (prose, cards, the cross-reference list), `_fleet/fleet_fragment.html`
(the self-contained graph: `MECHS`, `XREFS`, `HUB`), and the data in `_fleet/data/`, assembled by
`scripts/fleet/assemble_page.py`. The pipeline is `prefix_census.py` then `build_subsets.py`,
`build_cells.py`, `build_data.py`, `mech_stats.py`, `recent_terms.py`, `build_site_audit.py` and `assemble_page.py`.
`_fleet/README.md` describes it, and `.claude/skills/update-xmech-page/` is the refresh procedure.

Last refreshed on December 31, 2026 (UTC). The catalogue revisions were captured by 21:04:32 UTC.
The [membership snapshot](_fleet/data/manifest.json) records the CLAW commit in `source.revision`. The December 29
[website audit](_fleet/reviews/site-features-20261229/README.md) covers 28 features
on each of 20 sites, including trees, content filters, causal diagrams and shared maps.
The [December 31 refresh](_fleet/reviews/refresh-20261231/README.md) includes the latest RNA and cofactor checks.
Keep this summary and the refresh record in the notes in sync.

Read [_fleet/AGENT_NOTES.md](_fleet/AGENT_NOTES.md) before you refresh, check or audit the suite
page, run a membership-only update, change its pipeline (`_fleet/`, `scripts/fleet/`,
`assets/fleet/`), edit its hand-curated sources (cards, graph panels, cross-reference arrows,
kg-microbe ties, the website feature table), or add or change a Mech's description, figure,
membership, website or licence statement on any page. It holds the dated refresh and membership
record, the infrastructure scope, build and heatmap details, refresh procedures, figures at
the pins, cross-reference evidence rules and the seventeen corpus descriptions and sites.

### Project scope and evidence

- The directory covers all 20 public CLAW members. These include the 17 census
  catalogues (including RNATraitsMech), EdgeMech as infrastructure, and GapMech and ScaleupMech
  as native registries. Both comparison tables and activity cover all 20. The December 31 census
  supplies record totals and graph nodes. The three additional website audits in `_fleet/data/project_sites.json`
  use the same 28 criteria as the baseline and count toward the website totals.
- Derive the relevant roster from `scripts/fleet/participation.py`. Link to `/mechs/` for the full directory.
  Use consistent ontology names (ChEBI, NCBITaxon, METPO, ENVO) and verify groundings against
  records at the relevant pin.
- Read CLAW membership from `_fleet/data/manifest.json`. Apply `FleetManifest.public()` before
  aggregation and serialization. Use that snapshot as the allowlist for fleet data and repository
  requests. Review outside projects individually in `DIRECTORY_LINKS` in the assembler.
  Leave absent declarations undeclared. A listing or a website verdict does not imply admission.
  Do not add a private-name denylist.
- Refresh membership, website evidence and census pins independently. Keep the dates and counts
  of unchanged inputs intact.
- Website features (`_fleet/data/site_features.json`): a later site-only recheck adds that Mech's
  own `checked_on` and `scope` together, backed by a successful deployed revision and browser
  evidence for every feature. Its date and method render separately; leave the baseline date and
  other sites unchanged. Schema-documentation prose reflects the website verdict, never an inference
  about whether a repository has a schema.
- The suite licensing policy is CC BY 4.0 for data and BSD-3-Clause for code. CofactorMech and
  AssayMech dedicate their original code and schemas under CC0 1.0; their curated data is CC BY 4.0.
  Redistributed source material retains its applicable terms. AIMech's data notice explicitly covers
  its AIO imports; do not extend that grant to its maintained concepts without a source that states
  it. For NaturalProductMech, NPAtlas is a cross-reference target only: its CC BY-NC licence (from
  release 2024_09) bars ingestion into a CC BY 4.0 corpus.
- Several Mech site roots are client-side meta-refresh shells that return 200, and `curl -L` does
  not follow them; read the `pages/` or `app/` URL.

### MicroGrowAgents
`microgrowagents.md` documents the multi-agent media-design system. Its repository
is private; its preprint is Naseem et al. (2026) bioRxiv,
https://doi.org/10.64898/2026.06.04.729985.

### Heading anchors (gotcha)
Headings that start with an emoji render with a leading hyphen in their id:
`## 🤖 AI Curation Tools` becomes `id="-ai-curation-tools"`, so in-page links are
written `#-ai-curation-tools`. That is what GitHub Pages emits; verify against the
deployed HTML rather than a local kramdown, which strips the emoji instead:

```bash
curl -s https://culturebotai.github.io/resources/ | grep -oE '<h2[^>]*id="[^"]*"'
```

Headings without an emoji behave normally (`## Bibliography` becomes `#bibliography`).

### Bibliography sections
Every content page ends with a `## Bibliography` section listing its references
and linking to `/publications/#bibliography`. Lists carry the kramdown class
`{: .bibliography}`, styled in `assets/custom.css`. Verify citation metadata
against Crossref, Europe PMC, the bioRxiv API or DOE CODE before adding an entry,
and for preprints check which version matches the title and author list.

## Content guidelines

- kg-microbe: a modular knowledge graph for microbial cultivation, and the site's primary focus.
  Repository https://github.com/Knowledge-Graph-Hub/kg-microbe; publication Santangelo et al. (2026)
  GigaScience, giag077, https://doi.org/10.1093/gigascience/giag077; licence BSD-3-Clause.
- METPO: Microbial Ecophysiological Trait and Phenotype Ontology. BioPortal
  https://bioportal.bioontology.org/ontologies/METPO; repository
  https://github.com/berkeleybop/metpo
- Principal investigator: Dr. Marcin P. Joachimiak, Environmental Genomics and Systems Biology
  Division, LBNL. Contact: the `email` in `_config.yml`. Profile:
  https://biosciences.lbl.gov/profiles/marcin-p-joachimiak/
- Research focus: cultivation of isolated and novel organisms; culture optimization through
  data-driven approaches; growth preference prediction with ML and AI methods.

## Dependencies
- `github-pages`, the meta-gem with GitHub Pages' Jekyll and plugins
- `jekyll-feed`, `jekyll-sitemap`, `jekyll-seo-tag`
- The fleet pipeline needs Python 3.12 and `scripts/fleet/requirements.txt`

The [KG-Microbe map](_fleet/kgm-map.md) joins the census to the June 2026 reference. It shares the text-map viewer and keeps sampled edge occurrences separate.
