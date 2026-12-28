"""December 28 X-Mech onboarding PR. Turn the four reviewed Chrome observations
into project_sites.json and record the CLAW observation without changing the census.
Run from the hub root after verify_directory_sites_20261228.cjs for each site.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, "scripts/fleet")
from membership_audit import refresh_membership_audit

root = Path("_fleet")
data = root / "data"
catalogue = json.loads((data / "site_features.json").read_text())["catalogue"]
results = {}


def site(name, revision, scope, rows):
    capture = json.loads(Path(f".temp/site-observations/{name}.json").read_text())
    assert capture["project"] == name and capture["sha"] == revision
    pages = capture["pages"]
    assert all(page["width"] == 390 for page in pages)
    if name == "EdgeMech":
        assert capture["checks"]["unassessed"].startswith("9,900 ")
        assert "could not be loaded" in capture["checks"]["loadError"]
    if name == "RNATraitsMech":
        assert capture["checks"]["missing"][1] == "3 of 4 traits"
        assert capture["checks"]["present"][1] == "1 of 4 traits"
    verdicts = {}
    for line in rows.strip().splitlines():
        if not line.strip():
            continue
        key, status, page, note = line.split(" ", 3)
        assert key not in verdicts
        verdicts[key] = {"status": {"yes": "present", "some": "partial", "no": "missing",
                                    "na": "not_applicable", "?": "unknown"}[status],
                         "note": note, "url": pages[int(page)]["url"]}
    assert verdicts.keys() == catalogue.keys()
    results[name] = {"site": pages[0]["url"], "repository": f"https://github.com/CultureBotAI/{name}",
                     "checked_on": "2026-12-28", "deployed_revision": revision,
                     "scope": scope, "features": verdicts}


site("EdgeMech", "1dbc29388063999f7e44cdedb2ef4d65430c2512",
     "Chrome at 1280 and 390 pixels. The unit is a published sample occurrence. The review history covers two selected cohorts of 50. The separate release census has a different denominator.", """
catalogue_tree yes 1 The disposition tree groups 8,500 retained and 1,500 omitted occurrences and provides record links.
content_profile yes 0 The assessed and unassessed views returned 100 and 9,900. The missing-change filter returned 8,441. The sampled row shows separate change, review and applicability marks.
causal_diagrams na 0 This browser presents edge occurrences and their review scope. It does not model causal mechanisms.
shared_map na 0 The sample has no corpus map.
search yes 0 Both the first occurrence URN and its bacdive_171442 label matched one result.
facets yes 0 Source, disposition and assessment filters have a reset button.
result_counts yes 0 The count changed with the query and kept the denominator of 10,000.
sorting no 0 The result table offers paging and filters without a sort control.
shareable_state yes 0 Opening the content-review query for unassessed records restored 9,900 results.
full_catalogue yes 0 The public sample spans 200 pages of 50. Next opened page two. A static paginated catalogue is also linked.
record_pages yes 0 The occurrence ID in the URL opened its detail panel directly.
term_links some 0 The first occurrence pairs METPO:2000511 with a label but its detail links lead to evidence files rather than term resolvers.
evidence yes 0 The sampled detail links its retained ledger and full source manifest with a one-based line number.
review_status yes 0 The results distinguish source fidelity and scientific support and identify unassessed occurrences.
curation_history some 0 The sampled assessment includes a cohort date, reviewer and finding. This history covers the reviewed subset.
source_link yes 0 The sampled occurrence links the pinned source manifest with the exact row.
domain_view yes 0 The detail separates the original edge, transform, release disposition, sampling weight and review decisions.
cross_mech_links no 0 The sample detail links led to evidence files without a sibling record destination.
corpus_stats yes 0 The browser reports the sample size and historical assessment counts.
category_browse yes 1 The tree offers retained and omitted groups for the derivative release.
suite_nav yes 0 The header links back to all Mech projects.
downloads yes 0 The downloads section offers JSON and CSV for the full public sample.
schema_docs no 0 The browser identifies its schema version without a LinkML documentation link.
license ? 0 The reviewed browser sections did not establish both code and data licensing.
build_provenance yes 0 The sample is dated November 12, 2026. The site lists source hashes separately.
theme_toggle no 0 No theme selector was visible in the browser or the tree.
responsive yes 0 The sample browser and tree fit 390 pixels. The wide results table scrolls inside its container.
load_failure yes 0 Blocking sample.json triggered a visible error and pointed readers to the static catalogue and downloads.
""")

empty = """
catalogue_tree some {tree} The published tree identifies its grouping and explicitly reports zero curated records. A record link cannot yet be tested.
content_profile na {list} There are no record cards to mark or filter.
causal_diagrams na {list} No native records are published from which to draw a mechanism.
shared_map na {list} An empty registry has no corpus map.
search na {list} There are no record identifiers or labels to look up.
facets na {list} No record properties are populated for filtering.
result_counts na {list} The zero-record message is an inventory count. There is no result set.
sorting na {list} There are no records to order.
shareable_state na {list} There is no record search or filter state to restore.
full_catalogue na {list} The registry contains zero records so record reachability cannot be assessed.
record_pages na {list} There is no native record to open.
term_links na {list} No record is available to test term resolution.
evidence na {list} No record is available to test citation links.
review_status na {list} There is no record with a review status.
curation_history na {list} No record has published events.
source_link na {list} No record is available for checking a source link.
domain_view na {list} A domain view requires at least one record.
cross_mech_links na {list} There is no native record from which to follow a sibling record link.
category_browse na {tree} No populated categories can be opened.
"""
site("GapMech", "a9feb35f66ed54632888cafc9c866ff42bb442d8",
     "Chrome at 1280 and 390 pixels on the home, registry, status tree, corpus, download and schema pages. The cross-project gap browser and documentation search are separate from the empty native registry.",
     empty.format(tree=2, list=1) + """
corpus_stats some 1 The registry shows zero knowledge gaps. The homepage describes the empty scaffold in prose.
suite_nav no 0 The homepage points to the cross-project gap browser without a direct directory link.
downloads no 4 The download guide lists local export commands and explicitly says no release attaches those files.
schema_docs yes 5 The schema index documents classes, slots and enumerations.
license yes 0 The home page identifies CC BY 4.0 for records and BSD-3-Clause for code.
build_provenance no 0 No current site revision or build date is shown on the homepage.
theme_toggle some 0 Documentation has a palette control. The standalone registry and status tree lack that control.
responsive yes 0 All six checked routes fit 390 pixels.
load_failure na 1 The registry and tree render their empty state directly without a record data request.
""")
site("ScaleupMech", "9152d1bca15f2f15419a2c59ff51b1cd0f6880c8",
     "Chrome at 1280 and 390 pixels on the landing page and record-kind tree. The tree reports zero curated records. The linked repository directory is not a published catalogue.",
     empty.format(tree=1, list=1) + """
corpus_stats some 1 The tree displays a generated zero. The landing page describes the project without totals.
suite_nav no 0 Navigation links to the repository and native tree without a direct X-Mech directory link.
downloads no 0 The site points to the source directory without a bulk download.
schema_docs some 0 The record schema link opens the LinkML YAML file. No rendered reference is linked.
license no 0 The landing page and tree do not state code and data terms.
build_provenance no 0 The landing page and tree show no build date or revision.
theme_toggle no 0 The two published pages offer no theme control.
responsive yes 0 Both the home page and record-kind tree fit 390 pixels.
load_failure na 1 The landing page and tree display directly without fetching a record payload.
""")
site("RNATraitsMech", "e7de33d1aec6fb3d796f0c52a650bef56e514b46",
     "Chrome at 1280 and 390 pixels on the home, catalogue, GNRA record, guide, exports, corpus and schema pages. Tested search, both content states, reload and sorting. All four traits are proposed.",
     """
catalogue_tree no 1 The catalogue lists four traits and offers an axis selector without a tree link.
content_profile yes 1 The multiple-publications filter found one card with the feature and three without. The corresponding strip marks agreed.
causal_diagrams no 2 The GNRA view shows evidence and sequence features without a directed mechanism diagram.
shared_map na 1 This catalogue has no corpus map.
search yes 1 Searching for the GNRA label and its complete record ID each found one of four traits.
facets yes 1 Trait axis and content filters can be cleared with Reset.
result_counts yes 1 The result count changed from four to one and three under complementary filters.
sorting yes 1 Sorting by axis put GNRA and UNCG together. Name, category and status are also available.
shareable_state no 1 The filter left the URL unchanged. Reload discarded the selected content state.
full_catalogue yes 1 Four record links correspond to the four traits counted on the landing page.
record_pages yes 2 GNRA tetraloop has its own static record URL.
term_links yes 2 The GNRA record labels tetraloop and links SO:0001008 to Bioregistry.
evidence yes 2 The definition and sequence feature link to separate PubMed articles.
review_status yes 2 The record marks proposed status and explains that a human review is pending.
curation_history no 2 Creation and update dates appear without a history of individual changes and curators.
source_link some 2 The footer opens the repository root rather than the trait file.
domain_view some 0 The landing page illustrates the stem and loop. The sample detail describes the sequence feature in text.
cross_mech_links no 2 The sampled record links to the directory but has no link to a specific sibling record.
corpus_stats yes 0 The landing page reports four traits, four publications and four proposed records.
category_browse some 1 Axis filtering groups traits without separate category pages.
suite_nav yes 0 The header links to X-Mech.
downloads no 4 The downloads page explains local exports and says no release provides those files.
schema_docs yes 6 The Schema link leads to a browsable class, slot and enumeration reference.
license yes 3 The guide states CC BY 4.0 for original curation and BSD-3-Clause for code and distinguishes imported material.
build_provenance no 0 The landing page counts traits but does not state a build date or source revision.
theme_toggle some 3 The documentation has a palette control. It is absent from the catalogue and GNRA record.
responsive yes 0 All seven checked routes fit 390 pixels.
load_failure na 1 The catalogue filters inline records and detail pages are static.
""")
snapshot = json.loads((data / "manifest.json").read_text())
audit = json.loads((data / "site_audit.json").read_text())
notes = json.loads((root / "audit_notes.json").read_text())
revision = snapshot["source"]["revision"]
assert revision == "67d47940aa9e94e5dd783f8e514b6628bdfcc0cd"
notes["notes"]["culturebotai-claw"] = (
    f"The canonical public projection at {revision} declares 18 members and 26 applicable governed artifacts. "
    "The December 20 census covers sixteen catalogues. EdgeMech supplies infrastructure. "
    "RNATraitsMech joined for governed files after that census.")
audit, notes = refresh_membership_audit(audit, notes, snapshot, "2026-12-27T16:30:28Z", "2026-12-28T20:19:20Z")
for path, document, indent in ((data / "site_audit.json", audit, 1), (root / "audit_notes.json", notes, 2),
                               (data / "project_sites.json", results, 2)):
    path.write_text(json.dumps(document, indent=indent, ensure_ascii=False) + "\n")
