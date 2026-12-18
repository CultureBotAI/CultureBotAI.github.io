#!/usr/bin/env python3
"""Retain the evidence used for the 24 judgments on five changed browsers.

Inputs are the November and December Chrome captures and current feature table.
Output is a compact per-site JSON receipt for the December hub refresh PR.
Hashes compare whole observed text, link sequences and row order without
copying scientific record bodies into the public audit.
"""
import argparse
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
OLD = ROOT / "_fleet/reviews/site-features-20261119"
OBS = ROOT / "_fleet/reviews/site-features-20261204"
GROUP = {"AIMech":"root", "CellStructureMech":"group-a", "PathwayMech":"group-a",
         "DUFMech":"group-b", "MediaIngredientMech":"group-b"}
ASPECT = {
    **dict.fromkeys(("search","facets","result_counts","sorting","shareable_state"), "actions"),
    **dict.fromkeys(("full_catalogue","downloads"), "downloads"),
    **dict.fromkeys(("record_pages","evidence","review_status","curation_history","term_links","source_link","cross_mech_links",
                     "domain_view","corpus_stats","category_browse","suite_nav","schema_docs","license","build_provenance"), "route"),
    "theme_toggle":"routes", "responsive":"routes", "load_failure":"failures",
}


def load(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)


def digest(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def counts(state):
    texts = [obj.get("text", "") if isinstance(obj, dict) else str(obj) for obj in state.get("counts", [])]
    # Lengths and numeric totals are enough to compare catalogue filters.
    return [re.findall(r"\b[\d,]+\b", t)[:10] for t in texts[:14] if re.search(r"\d", t)]


def route(item, name):
    page = item.get("desktop", item)
    observed = {}
    if "error" in item:
        return {"error":item["error"].splitlines()[0][:140]}
    body = page.get("body", "")
    footer = page.get("footer", "")
    links = [link for field in ("all_links", "relevant_links", "links")
             for link in page.get(field, [])]
    hrefs = sorted({a["url"] for a in links if isinstance(a, dict) and isinstance(a.get("url"), str)})
    indicators = {
        "curation_history":r"curation history|change log|curation event|history event",
        "review_status":r"curation status|review status|workflow status|\bSEEDED\b|\bREVIEWED\b",
        "attribution":r"curator|curated by|actor", "data_license":r"CC.BY|Creative Commons",
        "code_license":r"BSD.3.Clause|BSD 3-Clause", "source_file":r"\.ya?ml\b"}
    observed["text_indicators"] = [key for key, pattern in indicators.items() if re.search(pattern,body,re.I)]
    urls = {
        "citation":r"pubmed\.ncbi|doi\.org|europepmc\.org|arxiv\.org",
        "resolver":r"purl\.obolibrary|identifiers\.org|uniprot\.org|ebi\.ac\.uk|ncbi\.nlm\.nih\.gov/taxonomy|w3id\.org",
        "record_yaml":r"\.ya?ml([?#]|$)",
        "schema":r"/schema[./]|/schemas/|/schema$",
        "category":r"/categor|/branch|/kinds/|/source/",
    }
    observed["links_by_type"] = {key:sum(bool(re.search(pattern,url,re.I)) for url in hrefs)
                                 for key,pattern in urls.items()}
    sibling_records = [url for url in hrefs
        if (re.search(r"culturebotai\.github\.io/[^/]*mech/(?:pages/)?(?:normalized|traits|families|records|communities)/[^?#]+",url,re.I)
            or re.search(r"github\.com/CultureBotAI/[^/]*mech/blob/[^/]+/(?:data|kb)/[^?#]+\.ya?ml$",url,re.I))
        and not re.search(rf"/{re.escape(name)}/", url, re.I)]
    observed["links_by_type"]["other_mech_records"] = len(sibling_records)
    observed["sibling_record_examples"] = sibling_records[:2]
    observed.update(http=item.get("status", item.get("http_status")), body_length=page.get("body_length",len(body)),
                    body_sha256=digest(body), body_without_footer_sha256=digest(body.replace(footer, "") if footer else body),
                    rendered_links_sha256=digest(hrefs), observed_links=len(hrefs), suite_links=page.get("suite_links"),
                    visible_rows=page.get("visible_rows"), unique_record_links=page.get("unique_record_links"),
                    counts=counts(page), svg=page.get("svg"), canvas=page.get("canvas"),
                    theme=(item.get("after_theme_toggle") or page).get("theme"),
                    dark_choice=(item.get("after_theme_toggle") or page).get("saved_theme"),
                    background=page.get("background", page.get("styles",{}).get("background")),
                    resized_width=item.get("resized_390",{}).get("scroll_width"),
                    fresh_width=item.get("fresh_390",{}).get("scroll_width"),
                    data_requests=sum(r.get("kind",r.get("type")) in ("fetch","xhr") for r in item.get("requests",[])))
    return observed


def action(state):
    if state.get("error"):
        return {"error":state["error"].splitlines()[0][:140]}
    leading = state.get("visible_result_links") or state.get("first_results") or state.get("first_rows", [])
    return {"counts":counts(state), "visible_rows":state.get("visible_rows",state.get("rows")),
            "url":state.get("url"), "leading_rows_sha256":digest(leading)}


def failure_records(raw):
    result = {}
    for url, entry in raw.get("failures",raw.get("failure_cases",{})).items():
        details = {"blocked":len(entry.get("blocked",entry.get("aborted",[])))}
        for key,state in entry.items():
            if isinstance(state,dict):
                body = state.get("body", "")
                details[key] = {"counts":counts(state), "message_indicators":[m for m in
                    ("could not load","unable to load","failed to fetch","unavailable","retry","load error") if m in body.lower()]}
        if entry.get("error"):
            details["error"] = entry["error"].splitlines()[0][:140]
        result[url]=details
    return result


def captures(name, attempt):
    root = ROOT / ".temp/feature-verdicts-20261204" / f"attempt-{attempt}" / name
    group = GROUP[name]
    if group == "root":
        return OLD/group/"aimech-auditor-v2.json.gz", root/"raw.json"
    if group == "group-a":
        previous = "audit-2" if name in ("CellStructureMech","PathwayMech") else "audit-1"
        return OLD/group/name/previous/"raw.json.gz", root/name/"audit/raw.json"
    return OLD/group/(name.lower()+".json.gz"), root/(name.lower()+".json")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mech",choices=GROUP)
    parser.add_argument("--attempt",type=int,default=1)
    parser.add_argument("--postflight", action="store_true",
                        help="Bracket a fully persisted Group B capture if Chrome stalls during shutdown")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    name=args.mech
    old_path,new_path=captures(name,args.attempt)
    old,raw=load(old_path),load(new_path)
    before=raw["deployment_before"]
    if args.postflight:
        from check_feature_routes_20261204 import current_deployment
        normal = load(OBS / f"{name}.json")
        if GROUP[name] != "group-b" or "deployment_after" in raw:
            raise ValueError("Postflight applies only to unfinalized Group B captures")
        if (not raw["licenses"] or len(raw["pages"]) < len(normal["routes"])
            or not {"initial","reset","cold_url","reload_state"} <= set(raw["actions"])
            or not raw["failure_cases"] or not all("recovered" in x for x in raw["failure_cases"].values())
            or len(raw["bulk"]) != 2):
            raise ValueError("Browser evidence has not finished writing")
        site = normal["deployment_after"].get("site") or next(iter(normal["routes"]))
        after = current_deployment(name, site)
        finished = dt.datetime.now(dt.timezone.utc).isoformat()
    else:
        after=raw["deployment_after"]
        finished=raw["finished_at"]
    if before["sha"]!=after["sha"] or before["id"]!=after["id"] or after["state"]!="success":
        raise ValueError("Incomplete deployment bracket")
    if not (args.postflight or raw.get("complete") or raw.get("deployment_stable")):
        raise ValueError("Incomplete browser audit")
    rows=load(ROOT/"_fleet/data/site_features.json")["mechs"][name]["features"]
    if set(ASPECT)!=set(rows):
        raise ValueError("Unexpected criterion set")
    old_routes={u:route(v,name) for u,v in old["pages"].items()}
    new_routes={u:route(v,name) for u,v in raw["pages"].items()}
    for url,state in new_routes.items():
        earlier=old_routes.get(url,{})
        if state.get("http")==200 and earlier.get("http")==200:
            state["baseline_comparison"]={k:state[k]==earlier[k] for k in
                ("body_sha256","body_without_footer_sha256","rendered_links_sha256","links_by_type","text_indicators")}
    result={"mech":name,"revision":after["sha"],"deployment_id":after["id"],
            "began_utc":raw["started_at"],"completed_utc":finished,
            "deployment_after":after, "separate_postflight":args.postflight,
            "raw_sha256":hashlib.sha256(new_path.read_bytes()).hexdigest(),
            "baseline_capture":str(old_path.relative_to(ROOT)),"routes":new_routes,
            "actions":{k:action(v) for k,v in raw["actions"].items()},"failures":failure_records(raw),
            "downloads":{k:{key:v[key] for key in ("status","http_status","bytes","sha256","lines") if key in v}
                         for k,v in raw.get("downloads",raw.get("bulk",{})).items()},
            "source_inventory":raw.get("source_inventory",{}),
            "license_files":list(raw.get("licenses",raw.get("license_sources",{}))),
            "features":{}}
    for k,v in rows.items():
        u=v["url"]
        primary=u if u in new_routes else u.split("?")[0].split("#")[0]
        if primary not in new_routes:
            raise ValueError(f"{k}: missing primary route {primary}")
        result["features"][k]={"status":v["status"], "primary_route":primary, "observations":ASPECT[k]}
    with args.output.open("x") as dest:
        json.dump(result,dest,indent=2)
        dest.write("\n")
    assert load(args.output)==result
    print(f"{name}: {len(rows)} criteria, {len(new_routes)} routes, {len(raw['actions'])} actions")


if __name__=="__main__":
    main()
