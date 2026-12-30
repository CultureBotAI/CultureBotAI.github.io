"""X-Mech refresh on 2026-12-29. Apply reviewed changes to the four project rows.

Input is the Chrome output of verify_directory_sites_20261228.cjs for each
project and the pre-refresh project matrix at the merge of #806. With --write
save deployment checks and the reviewed project matrix.
"""
import argparse
from datetime import datetime
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import subprocess

BASE = "d1abbeefd8cf959d15094068502bf90687854a7c"
OBSERVATIONS = Path(".temp/site-observations")
OUT = Path("_fleet/reviews/site-features-20261229/projects")
DAY = "2026-12-29"
REVISIONS = {
    "EdgeMech": "0a3d6d72becb31c877ddc320097b98bb0570c087",
    "GapMech": "95dd8e7ce52938f5ebc9d2239e1353e890988f43",
    "ScaleupMech": "0e3e8bd09573e7559623e5fa664cc7f0cb2dac73",
    "RNATraitsMech": "08fd862341830a1005b6c8b67b5348b80e0b6157",
}


def gap_reviews(row, check):
    assert check["exported"] == [3830, 3830] and check["candidates"].startswith("8 ")
    assert check["map"][0] == 1187 and check["narrow"] == 390
    assert check["recordRestored"] in check["hover"] and "CommunityMech:000210" in check["hover"]
    assert check["restored"] == ["traitmech:000314", check["id"]["count"]]
    assert check["label"]["count"] == check["id"]["count"] and check["id"]["count"].startswith("1 ")
    assert "GO:0040007" in check["termSelection"] and "proteintraitsmech" in check["termLinks"][0]
    assert "could not load" in check["failure"]
    row["scope"] = (
        "Chrome at 1280 and 390 pixels. The explorer indexes 3,830 discussions "
        "from a November 14 snapshot. The separate native registry and status tree "
        "still contain zero curated gaps. The December 28 claims report uses another harvest."
    )
    destinations = {
        "detail": check["opened"], "query": check["id"]["url"], "order": check["sorted"][0],
        "all": row["site"] + "?view=all&status=", "home": row["site"],
    }
    lines = """
catalogue_tree partial records/tree.html The native status tree reports zero curated gaps. It does not group the indexed discussions.
content_profile missing #gap-results-title Discussion cards show status badges and a proposed-experiments flag. They have no strip marking which sections are present or absent.
causal_diagrams not_applicable detail This explorer presents questions and proposed experiments. Its term network shows co-occurrence without modeling causal mechanisms.
shared_map missing #gap-map-title The discussion map uses GapMech’s copy of the X-Mech embedding viewer. It renders points locally without the shared CLAW viewer.
search present query Both the label 6A-MBL system and the identifier traitmech:000314 returned the same single discussion.
facets present #gap-form The view, lifecycle, review, source and other filters have a Clear all filters button.
result_counts present all Including all kinds and lifecycle states raised the result count from 1,187 to 3,830. The candidate filter found eight.
sorting present order Choosing Record name ordered results starting with (+)-citrinin.
shareable_state present query Reloading the ID search restored the query and one match.
full_catalogue present all All 3,830 discussions are available in pages of 50. The second page showed 51–100 and the full JSON download contained 3,830 distinct discussion IDs.
record_pages present detail Opening a map point and reloading its discussion URL restored the same question about sulfur exchange.
term_links partial #gap-terms-title Selecting growth displayed GO:0040007 and a pinned ProteinTraitsMech record. The GO identifier had no resolver link.
evidence present detail The sulfur discussion links to PubMed for PMID:26885935.
review_status present detail The sample shows an open lifecycle and explicitly marks its review state as unspecified.
curation_history missing detail The detail lists when the question was posed, its attribution and source version. It lacks an event history with named curators.
source_link present detail The source section links to the exact CommunityMech YAML at the recorded revision.
domain_view present #gap-map-title The default map showed 1,187 active discussions. Hover revealed the question and source ID, and Enter opened the detail. The term view counted 887 entities.
cross_mech_links present detail The sulfur question links to the pinned CommunityMech record for the Zymomonas and E. coli coculture.
corpus_stats present home The explorer counts 1,220 indexed gaps across lifecycle states within 3,830 discussion items. It labels unsupported sources separately.
category_browse partial #gap-form Readers can narrow discussions by source and kind using filters in the explorer.
suite_nav present home The X-Mech link in the header opens the suite directory.
downloads present all Export all matches downloaded 3,830 unique discussions as JSON with all kinds and lifecycle states selected.
schema_docs present elements/ The schema reference documents the curated registry’s classes, slots and enumerations.
license present guide/ The guide states CC BY 4.0 for GapMech records and BSD-3-Clause for code. Discussion details credit their original sources separately.
build_provenance present home The explorer dates its snapshot November 14, 2026 and links the pinned source and snapshot manifest.
theme_toggle partial guide/ The documentation offers a palette control. The discussion explorer follows the system color scheme.
responsive present home All eight checked routes and the opened discussion fit 390 pixels.
load_failure present home Blocking the explorer manifest displayed a search error and retry button. The static source summary remained available.
"""
    row["features"] = {}
    for line in lines.strip().splitlines():
        key, status, route, note = line.split(" ", 3)
        assert key not in row["features"]
        row["features"][key] = dict(status=status, note=note, url=destinations.get(route, row["site"] + route))
    return ["initial", "all", "next", "candidates", "exported", "label", "id", "restored",
            "map", "hover", "recordRestored", "termSelection", "termLinks", "narrow", "failure"]


def review(name, row):
    obs = json.loads((OBSERVATIONS / (name + ".json")).read_text())
    assert obs["project"] == name and obs["sha"] == REVISIONS[name]
    assert obs["state"] == "success" and obs["finished"].startswith(DAY)
    assert obs["after"] == {k: obs[k] for k in ("sha", "created", "published", "id", "state")}
    pages, check = obs["pages"], obs["checks"]
    assert pages[0]["url"] == row["site"]
    for page in pages:
        assert page["url"].startswith(row["site"]) and page["width"] == 390
        assert parsedate_to_datetime(page["modified"]) >= datetime.fromisoformat(obs["created"])
    row.update(checked_on=DAY, deployed_revision=obs["sha"])
    features = row["features"]
    if name == "GapMech":
        keys = gap_reviews(row, check)
    elif name == "EdgeMech":
        assert all(check[k].startswith(n) for k, n in [
            ("unassessed", "9,900 "), ("assessed", "100 "), ("absent", "8,441 ")])
        assert "could not be loaded" in check["loadError"]
        assert check["tree"]["id"].startswith("urn:kg-microbe:occurrence:")
        assert row["site"] + "sample.json" in check["downloads"]
        assert "No repository-wide license is declared" in check["license"]
        features["license"].update(
            status="missing", note="The footer says no repository-wide license is declared and directs readers to upstream terms.")
        features["catalogue_tree"]["note"] = (
            "The tree groups 8,500 retained and 1,500 omitted sample occurrences. "
            "The first category led to a full record with the selected occurrence ID.")
        keys = ["tree", "next", "absent", "assessed", "unassessed", "loadError", "license"]
    elif name == "RNATraitsMech":
        assert check["present"][1:] == ["1 of 4 traits", ["++-"]]
        assert check["missing"][1:] == ["3 of 4 traits", ["+--", "---", "+-+"]]
        assert check["restored"] == "" and "4 traits · 4 publications · 4 proposed" in pages[0]["text"]
        features["downloads"].update(
            status="partial", note="The downloads page links the repository and explains local exports. No release offers a bulk record file.")
        keys = ["GNRA tetraloop", "present", "missing", "restored", "sorted"]
    elif name == "ScaleupMech":
        assert "0 curated records" in pages[1]["text"]
        features["downloads"].update(
            status="partial", note="The site links the record directory on GitHub. It offers no bulk record file.")
        keys = []
    return {
        "deployment": obs["after"], "started": obs["started"], "finished": obs["finished"],
        "routes": [{k: page[k] for k in ("url", "width", "modified")} for page in pages],
        "observations": {k: check[k] for k in keys},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--only", choices=REVISIONS)
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    rows = json.loads(subprocess.check_output(["git", "show", BASE + ":_fleet/data/project_sites.json"]))
    keys = json.loads(Path("_fleet/data/site_features.json").read_text())["catalogue"].keys()
    assert rows.keys() == REVISIONS.keys() and len(keys) == 28
    if args.plan:
        print("Review", list(rows), len(keys), "features each")
        return
    names = [args.only] if args.only else rows.keys()
    checks = {name: review(name, rows[name]) for name in names}
    for name in names:
        assert rows[name]["features"].keys() == keys
    target = OBSERVATIONS if args.only else OUT
    target.mkdir(exist_ok=True, parents=True)
    for file, data in (("deployments", checks), ("project_sites", {n: rows[n] for n in names})):
        path = (Path("_fleet/data/project_sites.json") if file == "project_sites" and args.write
                else target / (file + ".json"))
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        assert json.loads(path.read_text()) == data
        print(path, len(data), "sites")


if __name__ == "__main__":
    main()
