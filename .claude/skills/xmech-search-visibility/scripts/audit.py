"""Read public X-Mech landing, navigation and example URLs. No crawler impersonation.

The 2026-12-30 search visibility audit uses the hub checkout as its input.
Run from that checkout. Writes private observations and optional HTML snapshots.
"""

import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urljoin, urldefrag
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree as ET

HOST = "https://culturebotai.github.io"
LIMIT = 32 * 1024 * 1024


def browsing_url(row):
    tree = (row.get("tree") or "").strip()
    if row.get("published") and tree:
        return tree
    return (row.get("catalogue") or "").strip()


def urls():
    def read(name):
        return json.loads(Path(name).read_text())

    data = "_fleet/data/"
    members = read(data + "manifest.json")["mechs"]
    sites = {
        **read(data + "site_features.json")["mechs"],
        **read(data + "project_sites.json"),
    }
    trees = {r["name"]: r for r in read("_data/mech_trees.json")}
    recent = {
        r["mech"]: r["records"] for r in read(data + "recent_terms.json")["mechs"]
    }
    if set(members) != set(sites) or set(members) != set(trees):
        raise ValueError(
            "Reconcile public membership, reviewed sites and tree directory"
        )
    routes = {
        "X-Mech": {
            "home": HOST + "/mechs/",
            "map": HOST + "/mechs/map/",
            "tree": HOST + "/mechs/trees/",
            "gaps": HOST + "/knowledge-gaps/",
            "sitemap": HOST + "/sitemap.xml",
        }
    }
    for name in sorted(members):
        home = sites[name]["site"]
        base = HOST + "/" + members[name]["github"].split("/")[1] + "/"
        if not home.startswith(base):
            raise ValueError("Unreviewed host or project path for " + name)
        group = {"home": home, "sitemap": base + "sitemap.xml"}
        nested = urljoin(home, "sitemap.xml")
        if nested != group["sitemap"]:
            group["nested_sitemap"] = nested
        tree = browsing_url(trees[name])
        if tree:
            if not tree.startswith(base):
                raise ValueError("Unexpected browsing route for " + name)
            group["tree"] = tree
        for row in recent.get(name, []):
            if row["url"].startswith(base):
                group["record"] = row["url"]
                break
        routes[name] = group
    return routes


class Restricted(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith(HOST + "/"):
            raise ValueError("Redirect leaves public Pages host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    if not url.startswith(HOST + "/"):
        raise ValueError("Unexpected URL")
    with build_opener(Restricted).open(
        Request(
            url,
            headers={
                "User-Agent": "XMech-Discovery-Audit/1.0",
                "Accept-Encoding": "identity",
            },
        ),
        timeout=35,
    ) as response:
        raw = response.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("Oversize response")
        return (
            raw,
            response.url,
            ", ".join(response.headers.get_all("X-Robots-Tag", [])),
        )


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonical, self.links, self.text, self.title, self.ld = [], [], [], [], []
        self.meta = {}
        self.head_values = {}
        self.titles = 0
        self.in_head = self.ignored = self.in_title = self.in_ld = False
        self.h1 = 0
        self.invalid = False

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "head":
            self.in_head = True
        elif self.in_head and tag == "title":
            self.titles += 1
            self.in_title = True
        elif tag == "meta":
            key = (a.get("name") or a.get("property", "")).strip().lower()
            content = a.get("content", "").strip()
            if (
                key in {"robots", "googlebot", "bingbot", "oai-searchbot"}
                and key in self.meta
            ):
                content = self.meta[key] + ", " + content
            self.meta[key] = content
            if self.in_head:
                self.head_values.setdefault(key, []).append(content)
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical.append(a.get("href", ""))
            if self.in_head:
                self.head_values.setdefault("canonical-link", []).append(
                    a.get("href", "")
                )
        elif tag in ("style", "script"):
            self.ignored = True
            self.in_ld = (
                tag == "script" and a.get("type", "").lower() == "application/ld+json"
            )
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "h1":
            self.h1 += 1

    def handle_endtag(self, tag):
        if tag in ("head", "body"):
            self.in_head = False
        if tag in ("style", "script"):
            self.ignored = self.in_ld = False
        if tag == "title":
            self.in_title = False

    def handle_data(self, value):
        if self.in_ld:
            try:
                self.ld.append(json.loads(value))
            except ValueError:
                self.invalid = True
        elif self.in_title:
            self.title.append(value)
        elif not self.ignored and value.strip():
            self.text.append(value.strip())


def types(value):
    if isinstance(value, list):
        for obj in value:
            yield from types(obj)
    elif isinstance(value, dict):
        item = value.get("@type", [])
        if isinstance(item, str):
            yield item
        elif isinstance(item, list):
            yield from (x for x in item if isinstance(x, str))
        yield from types(value.get("@graph", []))


def page_entities(value):
    """Only page identities, never nested site or publisher references."""
    if isinstance(value, list):
        for item in value:
            yield from page_entities(item)
    elif isinstance(value, dict):
        kind = value.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        if "WebPage" in kinds or "CollectionPage" in kinds:
            yield value
        yield from page_entities(value.get("@graph"))


def identity_findings(doc, home, landing):
    pages = list(page_entities(doc.ld))
    if not landing:
        # A sibling may have its own canonical URL and structured data.
        claims = (
            doc.canonical
            + doc.head_values.get("og:url", [])
            + [p.get("url") for p in pages]
        )
        return ["sibling claims the project root"] if home in claims else []
    findings = []
    title = "".join(doc.title).strip()
    summary = doc.meta.get("description", "")
    if doc.titles != 1 or not title or doc.h1 != 1:
        findings.append("missing or multiple titles or main headings")
    if not summary:
        findings.append("missing description")
    if doc.canonical != [home] or doc.head_values.get("canonical-link") != [home]:
        findings.append("wrong or duplicate canonical")
    for key, expected in {
        "description": summary,
        "og:description": summary,
        "og:title": title,
        "og:type": "website",
        "og:url": home,
    }.items():
        if doc.head_values.get(key) != [expected]:
            findings.append("missing, inconsistent or duplicate " + key)
    if (
        doc.invalid
        or len(pages) != 1
        or any(
            pages[0].get(key) != expected
            for key, expected in (
                ("name", title),
                ("description", summary),
                ("url", home),
            )
        )
    ):
        findings.append("invalid, inconsistent or duplicate structured page identity")
    return findings


def examine(raw, url, header="", *, home=None, landing=False):
    doc = Document()
    doc.feed(raw.decode("utf-8"))
    doc.close()
    meta = doc.meta
    robots = " ".join(
        [header]
        + [meta.get(k, "") for k in ("robots", "googlebot", "bingbot", "oai-searchbot")]
    )
    return dict(
        identity_findings=identity_findings(doc, home, landing) if home else [],
        title=" ".join(doc.title).strip()[:200],
        h1=doc.h1,
        description=meta.get("description", "")[:350],
        canonical=doc.canonical,
        og=meta.get("og:url", ""),
        types=sorted(set(types(doc.ld))),
        invalid=doc.invalid,
        blocked=bool(re.search(r"\b(noindex|none)\b", robots, re.I)),
        robots=robots,
        links=len({s for s in doc.links if not s.startswith(("#", "javascript:"))}),
        chars=len(" ".join(doc.text)),
        url=url,
    )


def scan(name, group, output, policy, save, verify_native=False):
    results = {}
    folder = output / name
    folder.mkdir(exist_ok=True, parents=True)
    for kind, url in group.items():
        result = {"requested": url}
        try:
            raw, final, header = fetch(urldefrag(url)[0])
            if kind.endswith("sitemap"):
                doc = ET.fromstring(raw)
                if doc.tag.split("}")[-1] not in ("urlset", "sitemapindex"):
                    raise ValueError("Unexpected sitemap root")
                locs = [n.text for n in doc.findall(".//{*}loc")]
                result.update(
                    entries=len(locs),
                    included=group["home"] in locs,
                    index=doc.tag.endswith("sitemapindex"),
                )
            else:
                home = group["home"] if name != "X-Mech" else None
                result.update(
                    examine(raw, final, header, home=home, landing=kind == "home")
                )
                if home and kind == "home" and (final != home or result["blocked"]):
                    result["identity_findings"].append(
                        "redirected or index-restricted home"
                    )
                if save:
                    (folder / (kind + ".html")).write_bytes(raw)
                result["allowed"] = {
                    bot: policy.can_fetch(bot, final)
                    for bot in ("Googlebot", "bingbot", "OAI-SearchBot")
                }
            result["status"] = 200
        except HTTPError as exc:
            result.update(status=exc.code)
        except (OSError, ValueError, ET.ParseError) as exc:
            result["error"] = str(exc)[:160]
        results[kind] = result
        time.sleep(0.15)
    results["checked"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    target = folder / "audit.json"
    target.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    h = results["home"]
    print(
        name,
        h.get("status", "?"),
        "title",
        bool(h.get("title")),
        "description",
        bool(h.get("description")),
        "canonical",
        h.get("canonical"),
        "types",
        h.get("types"),
        "sitemap",
        results["sitemap"].get("entries"),
        flush=True,
    )
    findings = [
        (kind, issue)
        for kind, row in results.items()
        if kind != "checked"
        for issue in row.get("identity_findings", [])
    ]
    if verify_native and findings:
        print(name, findings, file=sys.stderr)
        return True
    return any(
        r.get("status") != 200
        for k, r in results.items()
        if k not in ("checked", "sitemap", "nested_sitemap")
    )


def main():
    routes = urls()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(".temp/search-audit"))
    parser.add_argument("--only", choices=routes)
    parser.add_argument("--skip", choices=routes)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--save-html", action="store_true")
    parser.add_argument(
        "--verify-native",
        action="store_true",
        help="Fail on native landing identity or sibling conflicts",
    )
    a = parser.parse_args()
    jobs = {
        k: v for k, v in routes.items() if (not a.only or k == a.only) and k != a.skip
    }
    if a.plan:
        print(json.dumps(jobs, indent=2))
        return 0
    url = HOST + "/robots.txt"
    policy = RobotFileParser(url)
    robots = fetch(url)[0]
    policy.parse(robots.decode("utf-8").splitlines())
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "robots.txt").write_bytes(robots)
    return int(
        any(
            [
                scan(k, v, a.out, policy, a.save_html, a.verify_native)
                for k, v in jobs.items()
            ]
        )
    )


if __name__ == "__main__":
    sys.exit(main())
