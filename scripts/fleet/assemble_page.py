"""Assemble mechs.md from the page sources and pinned fleet snapshot."""
import argparse
import datetime
from dataclasses import dataclass
from html import escape
import json
from pathlib import Path
import re

from card_markup import REGISTRY_INFO, card_figures, card_names, card_scales, markup_problems, registry_cards
from infrastructure import validate_infrastructure_site
from mech_stats import ADDITIONAL_REPOS, GH_REPO
from participation import REGISTRIES, eligible, registry_state
from project_sites import project_sites, reviewed_site
from recent_terms import highlights
from refresh_manifest import validate
from roots import ORDER, SITE_URL, contains_unlisted_mech, is_withheld, validate_public_sources

REPO = Path(__file__).resolve().parents[2]
FLEET = REPO / "_fleet"


@dataclass(frozen=True)
class DirectoryProject:
    name: str
    url: str
    description: str
    action: str
    color: str
    topic: str


# Empty registries have a public card without a numeric census tile.
DIRECTORY_LINKS = {
    "<!--KNOWLEDGE_GAP_PROJECT-->": DirectoryProject(
        "GapMech", "https://culturebotai.github.io/GapMech/",
        "Search open questions across the Mechs, explore the discussion map and compare terms across projects.",
        "Explore knowledge gaps", "questions", "Open questions"),
    "<!--SCALE_TRANSFER_PROJECT-->": DirectoryProject(
        "ScaleupMech", "https://culturebotai.github.io/ScaleupMech/",
        "A registry for evidence about microbial cultivation at different scales.",
        "Project website", "scale-transfer", "Process scale-up"),
}
# Words the capability keys abbreviate, spelled as the fleet writes them.
ACRONYMS = {"id": "ID", "kgx": "KGX", "sssom": "SSSOM", "metpo": "METPO"}


# Compound modifiers the page has always hyphenated (#318).
HYPHENATED = {"knowledge_gap_scan": "knowledge-gap scan", "causal_graph_coverage": "causal-graph coverage"}


def capability_label(key):
    """A capability key as a column heading: kgx_export -> KGX export."""
    words = [ACRONYMS.get(word, word) for word in HYPHENATED.get(key, key).replace(" ", "_").split("_")]
    return " ".join([words[0][:1].upper() + words[0][1:]] + words[1:])


def capability_columns(snapshot):
    """Every capability CLAW's catalogue declares, in its order. The table used
    to show a hand-picked eleven, so a capability CLAW added never appeared
    (#305); it now shows the whole catalogue (#310)."""
    return list(snapshot["capability_catalogue"])


def capability_head(snapshot):
    cells = ['<th scope="col">Mech</th>'] + [f'<th scope="col"><span>{escape(capability_label(key))}</span></th>'
                                             for key in capability_columns(snapshot)]
    return "<tr>" + "".join(cells) + "</tr>"


def capability_rows(snapshot, suite_order=None):
    rows = []
    for name in suite_order if suite_order is not None else snapshot["mechs"]:
        mech = snapshot["mechs"].get(name)
        cells = [f'<th scope="row">{escape(name)}</th>']  # #314
        for key in capability_columns(snapshot):
            if mech is None:
                # Suite coverage is independent of CLAW admission. An absent
                # declaration says neither disabled nor not applicable.
                css = "u"
                label = f"{capability_label(key)}: not declared in CLAW manifest"
            else:
                declaration = mech["capabilities"][key]
                status = declaration["status"]
                css = {"enabled": "e", "disabled": "d", "not_applicable": "n"}[status]
                label = f"{capability_label(key)}: {status.replace('_', ' ')}"  # #314
                if declaration.get("reason"):
                    label += ". " + declaration["reason"].strip()
            label = escape(label, quote=True)
            cells.append(f'<td><i class="{css}" role="img" title="{label}" aria-label="{label}"></i></td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join(rows)


# Website features are judged on each Mech's live site, unlike the capabilities
# above, which CLAW declares. Each status has a marker class; the half marker
# shows partial support and the dash a feature that does not apply.
SITE_STATUSES = {"present": ("e", "present"), "partial": ("p", "partial"),
                 "missing": ("m", "missing"), "not_applicable": ("na", "not applicable"),
                 "unknown": ("u", "not verified")}
SITE_KEY = {"present": "present", "partial": "partial, as its note explains",
            "missing": "missing", "not_applicable": "does not apply to this site",
            "unknown": "not verified"}
# Classes for the table's structure. They must never equal a marker class: the
# missing marker once shared the Mech column's class and turned sticky (#365).
MECH_CELL = "mech"
GROUP_START = "grp"
NO_SITE = "none"
SHA = re.compile(r"[0-9a-f]{40}")
REPOSITORY = re.compile(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?")


def _text(value):
    """A non-empty string, or None: str() would pass null as "None" (#377)."""
    return value.strip() if isinstance(value, str) and value.strip() else None


def _audit_date(value, label):
    if not isinstance(value, str):
        raise ValueError(f"{label}: checked_on must be an ISO date")
    try:
        day = datetime.date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{label}: checked_on must be an ISO date") from None
    if day.isoformat() != value:
        raise ValueError(f"{label}: checked_on must be YYYY-MM-DD")
    return day


def site_feature_columns(features):
    """(group title, feature key) pairs in display order. Every catalogue
    feature sits in exactly one group, so no column can go unshown."""
    columns = [(group["title"], key) for group in features["groups"] for key in group["features"]]
    keys = [key for _, key in columns]
    if len(keys) != len(set(keys)) or set(keys) != set(features["catalogue"]):
        raise ValueError("Site feature groups must list every catalogue feature exactly once")
    return columns


def validate_site_features(features, names, *, include_projects=False):
    """Fail closed: every suite Mech has a row, every row judges every feature."""
    baseline = _audit_date(features.get("checked_on"), "Site features")
    if not _text(features.get("scope")):
        raise ValueError("Site features need a scope saying what was checked and how")
    columns = site_feature_columns(features)
    for key, entry in features["catalogue"].items():
        if not (_text(entry.get("label")) and _text(entry.get("definition"))):
            raise ValueError(f"Catalogue feature {key} needs a label and a definition")
        if "criteria" in entry and not _text(entry["criteria"]):
            raise ValueError(f"Catalogue feature {key} has empty criteria")
    if set(features["mechs"]) != set(names):
        raise ValueError("Site features must cover every suite Mech exactly once")
    for name, mech in features["mechs"].items():
        external = include_projects and name in REGISTRIES and reviewed_site(name, mech)
        if not external and is_withheld(name):
            raise ValueError(f"{name}: withheld Mech repository must not appear in site features")
        if "checked_on" in mech or "scope" in mech:
            checked = _audit_date(mech.get("checked_on"), name)
            if checked < baseline:
                raise ValueError(f"{name}: site-specific check cannot predate the baseline audit")
            if not _text(mech.get("scope")):
                raise ValueError(f"{name}: site-specific check needs its own scope")
            if mech.get("site") is None:
                raise ValueError(f"{name}: site-specific check needs a published site")
        if mech.get("site") is None:
            # A Mech without a website gets one explanatory cell, not a row of
            # markers that would read as twenty-four separate judgements.
            if "features" in mech or not _text(mech.get("note")):
                raise ValueError(f"{name}: a Mech without a site needs a note and no feature verdicts")
            # It may record a Pages deployment an audit judged not to be a website;
            # the update check then reports only a later one (#409).
            if "deployed_revision" in mech and not (
                    isinstance(mech["deployed_revision"], str) and SHA.fullmatch(mech["deployed_revision"])):
                raise ValueError(f"{name}: deployed_revision must be the full SHA of the deployment judged")
        # Every entry names its repository: the update check reads it to notice
        # when a Mech without a site starts publishing one (#405, #410).
        if not (isinstance(mech.get("repository"), str) and REPOSITORY.fullmatch(mech["repository"])):
            raise ValueError(f"{name}: repository must be a GitHub repository URL")
        if not external and is_withheld(mech["repository"]):
            raise ValueError(f"{name}: repository must be in canonical public membership")
        if mech.get("site") is None:
            repository = mech["repository"].removeprefix("https://github.com/").rstrip("/")
            validate_public_sources([{"name": name, "repository": repository}])
            continue
        # The rule check_updates.site_feature_check applies before reading the site (#439, #459).
        if not (isinstance(mech["site"], str) and SITE_URL.fullmatch(mech["site"])):
            raise ValueError(f"{name}: site must be an https URL in printable ASCII, with no spaces")
        if not (isinstance(mech.get("deployed_revision"), str) and SHA.fullmatch(mech["deployed_revision"])):
            raise ValueError(f"{name}: deployed_revision must be the full SHA of the deployment checked")
        verdicts = mech.get("features")
        if not isinstance(verdicts, dict) or set(verdicts) != {key for _, key in columns}:
            raise ValueError(f"{name}: every site feature needs a verdict")
        for key, verdict in verdicts.items():
            if verdict.get("status") not in SITE_STATUSES:
                raise ValueError(f"{name}: unknown status for {key}")
            if not _text(verdict.get("note")):
                raise ValueError(f"{name}: {key} needs a note giving the evidence")
            if not (isinstance(verdict.get("url"), str) and verdict["url"].startswith("https://")):
                raise ValueError(f"{name}: {key} needs an https evidence URL")
    return columns


def _groups(columns):
    """[title, span] runs of consecutive columns."""
    groups = []
    for title, _ in columns:
        if not groups or groups[-1][0] != title:
            groups.append([title, 0])
        groups[-1][1] += 1
    return groups


def _starts_group(columns, i):
    return i == 0 or columns[i - 1][0] != columns[i][0]


def _cls(*names):
    names = [name for name in names if name]
    return f' class="{" ".join(names)}"' if names else ""


def site_feature_colgroups(features):
    """One column group per feature group, which scope="colgroup" headings need
    to be anchored in (#382); the first group holds the Mech column."""
    return "<colgroup></colgroup>" + "".join(
        f'<colgroup span="{span}"></colgroup>' for _, span in _groups(site_feature_columns(features)))


def site_feature_head(features):
    columns = site_feature_columns(features)
    top = [f'<th scope="col" rowspan="2"{_cls(MECH_CELL)}>Mech</th>'] + [
        f'<th scope="colgroup" colspan="{span}"{_cls(GROUP_START)}>{escape(title)}</th>'
        for title, span in _groups(columns)]
    labels = []
    for i, (_, key) in enumerate(columns):
        entry = features["catalogue"][key]
        labels.append(f'<th scope="col"{_cls(GROUP_START if _starts_group(columns, i) else "")} '
                      f'title="{escape(entry["definition"], quote=True)}"><span>{escape(entry["label"])}</span></th>')
    return "<tr>" + "".join(top) + "</tr>\n<tr>" + "".join(labels) + "</tr>"


def site_feature_rows(features, suite_order):
    columns = site_feature_columns(features)
    rows = []
    for name in suite_order:
        mech = features["mechs"][name]
        if mech.get("site") is None:
            rows.append(f'<tr><th scope="row"{_cls(MECH_CELL)}>{escape(name)}</th>'
                        f'<td colspan="{len(columns)}"{_cls(NO_SITE, GROUP_START)}>{escape(mech["note"])}</td></tr>')
            continue
        cells = [f'<th scope="row"{_cls(MECH_CELL)}><a href="{escape(mech["site"], quote=True)}">{escape(name)}</a></th>']
        for i, (_, key) in enumerate(columns):
            verdict = mech["features"][key]
            css, word = SITE_STATUSES[verdict["status"]]
            label = escape(f'{features["catalogue"][key]["label"]}: {word}. {verdict["note"].strip()}', quote=True)
            cells.append(f'<td{_cls(GROUP_START if _starts_group(columns, i) else "")}>'
                         f'<i class="{css}" role="img" title="{label}" aria-label="{label}"></i></td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join(rows)


def site_feature_totals(features):
    """How many published sites offer each feature, as the table's last row.
    The tooltip accounts for every site, so no verdict goes unmentioned (#374)."""
    columns = site_feature_columns(features)
    sites = [mech for mech in features["mechs"].values() if mech.get("site") is not None]
    cells = [f'<th scope="row"{_cls(MECH_CELL)}>Sites with it</th>']
    for i, (_, key) in enumerate(columns):
        count = {status: sum(mech["features"][key]["status"] == status for mech in sites) for status in SITE_STATUSES}
        label = f'{features["catalogue"][key]["label"]}: present on {count["present"]} of {len(sites)} sites'
        label += "".join(f", {SITE_STATUSES[status][1]} on {count[status]}"
                         for status in ("partial", "missing", "not_applicable", "unknown") if count[status])
        label = escape(label, quote=True)
        cells.append(f'<td{_cls(GROUP_START if _starts_group(columns, i) else "")} title="{label}" '
                     f'aria-label="{label}">{count["present"]}</td>')
    return "<tr>" + "".join(cells) + "</tr>"


def site_feature_evidence(features, suite_order, *, include_definitions=True):
    """The feature definitions and every verdict's note and evidence link, for
    readers who cannot hover: tooltips never appear on touch screens (#376)."""
    columns = site_feature_columns(features)
    terms = []
    for _, key in columns:
        entry = features["catalogue"][key]
        terms.append(f'<dt>{escape(entry["label"])}</dt><dd>{escape(entry["definition"])}'
                     + (f' {escape(entry["criteria"])}' if entry.get("criteria") else "") + "</dd>")
    parts = [f'<h4>Baseline audit</h4><p>{escape(features["scope"].strip())}</p>',
             "<h4>Features</h4><dl>" + "".join(terms) + "</dl>"]
    if not include_definitions:
        parts = []
    for name in suite_order:
        mech = features["mechs"][name]
        if mech.get("site") is None:
            parts.append(f"<h4>{escape(name)}</h4><p>{escape(mech['note'])}</p>")
            continue
        items = []
        for _, key in columns:
            verdict = mech["features"][key]
            items.append(f'<li><b>{escape(features["catalogue"][key]["label"])}</b> '
                         f'<span>{escape(SITE_STATUSES[verdict["status"]][1])}</span>: '
                         f'{escape(verdict["note"].strip())} <a href="{escape(verdict["url"], quote=True)}">Evidence</a></li>')
        recheck = ""
        if "checked_on" in mech:
            day = _audit_date(mech["checked_on"], name).strftime("%B %-d, %Y")
            revision = mech["deployed_revision"]
            source = f'{mech["repository"].rstrip("/")}/tree/{revision}'
            recheck = (f'<p>Site-specific check on {day}, '
                       f'<a href="{escape(source, quote=True)}">deployed revision {revision[:7]}</a>. '
                       f'{escape(mech["scope"].strip())}</p>')
        parts.append(f'<h4><a href="{escape(mech["site"], quote=True)}">{escape(name)}</a></h4>'
                     f'{recheck}<ul>{"".join(items)}</ul>')
    return "\n".join(parts)


def site_feature_rechecks(features, suite_order):
    checks = [f'{escape(name)} ({_audit_date(features["mechs"][name]["checked_on"], name):%B %-d, %Y})'
              for name in suite_order if "checked_on" in features["mechs"][name]]
    if not checks:
        return ""
    note = "Site-specific rechecks: " + "; ".join(checks) + ". Their methods and deployed revisions are recorded below."
    if len(checks) < sum(m.get("site") is not None for m in features["mechs"].values()):
        note += " Other sites retain the baseline audit date and method."
    return note


def site_schema_note(features, name):
    verdict = features["mechs"][name].get("features", {}).get("schema_docs")
    if verdict is None:
        return f"There is no website feature verdict for {escape(name)}'s schema documentation."
    status = SITE_STATUSES[verdict["status"]][1]
    return (f"The website audit records {escape(name)}'s schema documentation as "
            f'<a href="{escape(verdict["url"], quote=True)}">{escape(status)}</a>.')


def project_check_dates(rows):
    dates = sorted({_audit_date(row["checked_on"], name) for name, row in rows.items()
                    if row.get("site")})
    if not dates:
        return ""
    if len(dates) > 1:
        return "Each additional site's check date appears with its evidence."
    count = sum(bool(row.get("site")) for row in rows.values())
    noun = "site" if count == 1 else "sites"
    return f"We checked {number_word(count)} additional {noun} on {dates[0]:%B %-d, %Y}."


def site_feature_key(features):
    """A legend for the statuses the table actually uses."""
    used = {verdict["status"] for mech in features["mechs"].values()
            for verdict in (mech.get("features") or {}).values()}
    return "".join(f'<span><i class="{SITE_STATUSES[status][0]}"></i>{escape(SITE_KEY[status])}</span>'
                   for status in SITE_STATUSES if status in used)


def script_json(value):
    # A reason containing markup must remain data inside the inline script.
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


# The fleet size reads as prose almost everywhere it appears — a heading, an
# intro sentence, an SVG title — where the site's other pages write "ten". Only
# the stat tile wants a numeral, so the count is offered in both forms rather
# than spelled out at every call site (CultureBotAI.github.io#93).
WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
         "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
         "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty")


def number_word(value: int) -> str:
    """The count as prose. Past the short words a numeral reads better anyway."""
    return WORDS[value] if 0 <= value < len(WORDS) else f"{value:,}"


def fleet_records(template):
    """What the Mech cards add up to, one figure per card.

    The tile used to carry its own typed figure and drifted away from the
    cards it was meant to total: it read 448,724 while the ten cards summed to
    1,059,170, short by roughly the whole of TaxonMech, which was admitted
    after the tile was last edited (CultureBotAI.github.io#76). Summing the
    cards keeps the two true to each other by construction, and it is the
    right source because the cards cite each Mech's published browser (or, for
    CultureMech, its committed README), which
    the record-corpus census does not measure the same way.

    These are not counts of the same thing: the cards call theirs taxon
    records, published recipes, natural product structures, seed families and
    AI concepts. The tile names these units instead of claiming that all
    entries are curated mechanisms.

    Keyed by Mech and read card by card through card_markup, the parser
    check_cards.py also uses, so the total and the nightly check cannot read the
    markup differently (#114).
    """
    # Exactly one figure per card, and none outside the cards: a second stat
    # tile used to replace a card's headline in the total without failing (#218).
    problems = markup_problems(template)
    if problems:
        raise ValueError("Every counted Mech card must carry a record count, exactly once: "
                         + "; ".join(f"{mech}: {why}" for mech, why in problems))
    figures = card_figures(template)
    if not figures:
        raise ValueError("No Mech card record counts found")
    return figures


def pr_activity(stats):
    """Validate the distinct repositories behind the displayed activity total."""
    extra = stats.get("additional_repositories", [])
    if (len(extra) != len(ADDITIONAL_REPOS)
            or {row["repo"] for row in extra} != set(ADDITIONAL_REPOS)):
        raise ValueError("PR activity must include CLAW and the project website exactly once, plus every remaining public Mech")
    rows = stats["mechs"] + extra
    if any(is_withheld(row.get("mech")) or is_withheld(row.get("repo")) for row in rows):
        raise ValueError("PR activity must not include a withheld Mech")
    if {row["mech"] for row in stats["mechs"]} != set(ORDER):
        raise ValueError("Activity requires all participating catalogues")
    if any(row["repo"] != GH_REPO.get(row["mech"], row["mech"]) for row in stats["mechs"]):
        raise ValueError("PR activity repository must match its Mech")
    repos = [row["repo"] for row in rows]
    expected = {GH_REPO.get(row["mech"], row["mech"]) for row in stats["mechs"]} | set(ADDITIONAL_REPOS)
    if len(set(repos)) != len(repos) or set(repos) != expected:
        raise ValueError("PR activity must count each repository exactly once")
    if any(type(row["merged_prs"]) is not int or row["merged_prs"] < 0 for row in rows):
        raise ValueError("PR activity counts must be nonnegative integers")
    total = sum(row["merged_prs"] for row in rows)
    if type(stats["merged_prs_total"]) is not int or stats["merged_prs_total"] != total:
        raise ValueError("PR activity total must equal the sum across all repositories")
    return total, len(repos)


def validate_recent_terms(recent, names, stats=None):
    """Require up to five additions and a distinct history of edits per catalogue."""
    count = recent.get("count_per_mech")
    if type(count) is not int or count != 5:
        raise ValueError("Recent terms count_per_mech must be 5")
    mechs = recent.get("mechs")
    if not isinstance(mechs, list):
        raise ValueError("Recent terms must include a list of Mechs")
    if any(isinstance(e, dict) and (is_withheld(e.get("mech")) or is_withheld(e.get("repo")))
           for e in list(mechs) + list(recent.get("latest_across_suite") or [])):
        raise ValueError("Recent terms must not include a withheld Mech")
    by_name = {entry.get("mech"): entry for entry in mechs if isinstance(entry, dict)}
    if len(by_name) != len(mechs) or set(by_name) != set(names):
        raise ValueError("Recent terms must cover every suite Mech exactly once")
    stats_rev = {}
    if stats and isinstance(stats.get("mechs"), list):
        stats_rev = {m["mech"]: m["source_revision"] for m in stats["mechs"]
                     if isinstance(m, dict) and "mech" in m and "source_revision" in m}
    edits_allowed = set(eligible("updates"))
    for name, entry in by_name.items():
        if entry.get("repo") != GH_REPO.get(name, name):
            raise ValueError(f"{name}: recent terms repo must match its Mech")
        rev = entry.get("source_revision")
        if not (isinstance(rev, str) and SHA.fullmatch(rev)):
            raise ValueError(f"{name}: recent terms source_revision must be a 40-char SHA")
        if name in stats_rev and stats_rev[name] != rev:
            raise ValueError(f"{name}: recent terms source_revision must match mech_stats.json")
        records = entry.get("records")
        available = next((m["records"] for m in (stats or {}).get("mechs", [])
                          if m["mech"] == name and "records" in m), None)
        if (not isinstance(records, list) or not 0 < len(records) <= count
                or (available is not None and len(records) != min(count, available))):
            raise ValueError(f"{name}: recent terms must list {count} records")
        updates = entry.get("updates")
        if not isinstance(updates, list) or len(updates) > 1 or (name not in edits_allowed and updates):
            raise ValueError(f"{name}: invalid updated records")
        for rec in records + updates:
            if not (_text(rec.get("id")) and _text(rec.get("label")) and _text(rec.get("path"))):
                raise ValueError(f"{name}: every recent record needs id, label and path")
            if not (isinstance(rec.get("url"), str) and SITE_URL.fullmatch(rec["url"])):
                raise ValueError(f"{name}: recent record URL must be a valid https URL")
            event = "updated" if rec in updates else "added"
            date = _audit_date(rec.get(event + "_date"), f"{name} recent record")
            moment = datetime.datetime.fromisoformat(rec[event + "_at"])
            if (not moment.tzinfo or (name != "DUFMech"
                                     and moment.astimezone(datetime.timezone.utc).date() != date)
                    or not re.fullmatch("[0-9a-f]{7,40}", rec.get("commit", ""))):
                raise ValueError(f"{name}: invalid history date or commit")
    latest = recent.get("latest_across_suite")
    if not isinstance(latest, list) or len(latest) != count:
        raise ValueError(f"Recent terms latest_across_suite must list {count} records")
    for rec in latest:
        if rec.get("mech") not in by_name:
            raise ValueError("Recent terms latest_across_suite must reference a suite Mech")
        if not (_text(rec.get("id")) and _text(rec.get("label"))):
            raise ValueError("Recent terms latest_across_suite entry needs id and label")
        if not (isinstance(rec.get("url"), str) and SITE_URL.fullmatch(rec["url"])):
            raise ValueError("Recent terms latest_across_suite entry needs an https URL")
        _audit_date(rec.get("added_date"), "latest_across_suite")
    if latest != highlights(mechs) or recent.get("latest_updates") != highlights(mechs, "updates"):
        raise ValueError("Highlights must be the newest eligible additions and edits from distinct Mechs")
    return by_name


def recent_terms_markup(recent, suite_order, stats=None):
    """Keep the two timelines distinct, even for a recently edited new record."""
    by_name = validate_recent_terms(recent, suite_order, stats=stats)
    suite_items = []
    for rec in recent["latest_across_suite"]:
        mech = rec["mech"]
        slug = mech.lower()
        suite_items.append(
            f'<li><span class="fleet-recent-pill" style="--c: var(--mech-{slug}); --ci: var(--mech-{slug}-ink)">'
            f'{escape(mech)}</span> '
            f'<a href="{escape(rec["url"], quote=True)}">{escape(rec["label"])}</a> '
            f'<code>{escape(rec["id"])}</code> '
            f'<time datetime="{escape(rec["added_date"], quote=True)}">({escape(rec["added_date"])})</time></li>'
        )
    suite_box = (
        '<div class="fleet-recent-suite" role="region" aria-labelledby="fleet-recent-highlights">\n'
        '  <h3 id="fleet-recent-highlights">Recent additions from five Mechs</h3>\n'
        '  <ol>\n    ' + "\n    ".join(suite_items) + '\n  </ol>\n'
        '</div>'
    )
    cards = []
    for name in suite_order:
        entry = by_name[name]
        slug = name.lower()
        rev = entry["source_revision"]
        repo = entry["repo"]
        tree_url = f"https://github.com/CultureBotAI/{repo}/tree/{rev}"
        items = []
        for rec in entry["records"]:
            items.append(
                f'<li><a href="{escape(rec["url"], quote=True)}">{escape(rec["label"])}</a> '
                f'<code>{escape(rec["id"])}</code> '
                f'<time datetime="{escape(rec["added_date"], quote=True)}">({escape(rec["added_date"])})</time></li>'
            )
        cards.append(
            f'<article class="fleet-recent-card" data-recent-mech="{escape(name, quote=True)}" '
            f'style="--c: var(--mech-{slug}); --ci: var(--mech-{slug}-ink)">\n'
            f'  <header><h3>{escape(name)}</h3>'
            f'<span><a href="{escape(tree_url, quote=True)}">{escape(rev[:7])}</a> · latest {len(entry["records"])}</span></header>\n'
            f'  <ol class="fleet-recent-list">\n    ' + "\n    ".join(items) + '\n  </ol>\n'
            f'</article>'
        )
    edits = []
    for row in recent["latest_updates"]:
        name = row["mech"]
        repo = by_name[name]["repo"]
        slug = name.lower()
        edits.append(
            f'<li data-update-mech="{name}"><span class="fleet-recent-pill" '
            f'style="--c: var(--mech-{slug}); --ci: var(--mech-{slug}-ink)">{name}</span> '
            f'<a href="{escape(row["url"], quote=True)}">{escape(row["label"])}</a> '
            f'<a href="https://github.com/CultureBotAI/{repo}/commit/{row["commit"]}">'
            f'<time datetime="{row["updated_date"]}">{row["updated_date"]}</time></a></li>')
    suite_box += ('<section id="updated-records" class="fleet-edits fleet-section-target">'
                  '<h3>Updated records</h3><p>Latest modifications to existing record files, one per '
                  'catalogue for up to five catalogues. Dates link to the edits. DUFMech publishes '
                  'whole worklists, so individual family edits are excluded.</p><ol>'
                  + "".join(edits) + '</ol></section><h3>Additions by catalogue</h3>')
    return suite_box + '\n<div class="fleet-recent-grid">\n' + "\n".join(cards) + '\n</div>'


def infrastructure_markup(document, snapshot):
    """Describe explicit infrastructure members without fabricating corpus data."""
    if set(document) != {"version", "members"} or document["version"] != 1:
        raise ValueError("Invalid infrastructure metadata version or fields")
    entries = document["members"]
    if not isinstance(entries, dict) or set(entries) & set(ORDER):
        raise ValueError("Infrastructure members must remain separate from corpus membership")
    rows = []
    required = {"repository", "description", "scope_note", "corpus", "site", "checked_on", "evidence_url"}
    for name, item in entries.items():
        if is_withheld(name) or (isinstance(item, dict) and is_withheld(item.get("repository"))):
            raise ValueError(f"{name}: withheld Mech must not appear in infrastructure")
        if not _text(name) or not isinstance(item, dict) or set(item) != required:
            raise ValueError("Incomplete infrastructure declaration")
        repository = item["repository"]
        url = "https://github.com/" + repository if isinstance(repository, str) else ""
        if not REPOSITORY.fullmatch(url):
            raise ValueError("Invalid infrastructure repository")
        member = snapshot["mechs"].get(name)
        if member is not None and member["github"] != repository:
            raise ValueError("Infrastructure repository differs from canonical membership")
        if item["corpus"] is not None:
            raise ValueError("Infrastructure corpus requires a separate reviewed admission")
        site_link = ""
        site = item["site"]
        validate_infrastructure_site(repository, site)
        if site is not None:
            site_link = f'<p><a href="{escape(site, quote=True)}">Open the {escape(name)} browser</a></p>'
        if not _text(item["description"]) or not _text(item["scope_note"]):
            raise ValueError("Infrastructure description and scope must be explicit")
        _audit_date(item["checked_on"], "infrastructure checked_on")
        if not isinstance(item["evidence_url"], str) or not item["evidence_url"].startswith("https://"):
            raise ValueError("Infrastructure evidence must have an HTTPS locator")
        badge = "in fleet manifest" if member is not None else "not yet in fleet manifest"
        rows.append(
            f'<article class="fleet-infrastructure" data-infrastructure="{escape(name, quote=True)}">'
            f'<h3><a href="{escape(url, quote=True)}">{escape(name)}</a></h3>'
            f'<p><span class="badge">{badge}</span> {escape(item["description"])}</p>'
            f'<p>{escape(item["scope_note"])}</p>'
            f'{site_link}'
            f'<p><small>Infrastructure scope checked {escape(item["checked_on"])}. '
            f'<a href="{escape(item["evidence_url"], quote=True)}">Infrastructure scope evidence</a>'
            '</small></p></article>'
        )
    return "\n".join(rows)


def directory_item(name, url, label, color=None):
    if color:
        accent = f'class="project-{escape(color, quote=True)}"'
    else:
        accent = f'style="--c: var(--mech-{escape(name.lower(), quote=True)})"'
    # Prefer word boundaries for long names on the narrowest two-column grids.
    title = re.sub(r"(?<=[a-z])(?=[A-Z])", "<wbr/>", escape(name)) if len(name) > 13 else escape(name)
    return (f'    <li {accent}><a href="{escape(url, quote=True)}">{title}</a>'
            f'<span>{escape(label)}</span></li>')


def directory_items(features, scales, infrastructure):
    items = {name: directory_item(name, item["site"] or item["repository"], scales[name])
             for name, item in features["mechs"].items() if name in scales}
    for name, item in infrastructure.items():
        url = item["site"] or "https://github.com/" + item["repository"]
        items[name] = directory_item(name, url, "Shared infrastructure", "infrastructure")
    items.update({project.name: marker for marker, project in DIRECTORY_LINKS.items()})
    return "\n".join(items[name] for name in sorted(items, key=str.casefold))


def project_card(name, role, description, url, action, color, *, member=False):
    """A directory card for a project outside the numeric corpus census."""
    badge = '<span class="badge">in fleet manifest</span> ' if member else ''
    return (f'  <article class="mech-card project-{escape(color, quote=True)}">\n'
            f'    <header><h3>{escape(name)}</h3><span class="scale">{escape(role)}</span></header>\n'
            f'    <p class="tag">{badge}{escape(description)}</p>\n'
            f'    <div class="row"><a class="primary" href="{escape(url, quote=True)}">{escape(action)}</a></div>\n'
            '  </article>')


def validate_public_output(text):
    if re.search(r"<!--FLEET_|/\*FLEET_", text):
        raise ValueError("Unresolved fleet placeholder")
    if "{{" in text or "{%" in text:
        raise ValueError("Liquid tags would be interpreted by Jekyll")
    if contains_unlisted_mech(text):
        raise ValueError("withheld Mech must not appear in public output")


def registry_card(project, *, member):
    fields = (project.description, project.action, project.color, project.topic)
    if not all(_text(value) for value in fields):
        raise ValueError("Directory card description, action and color must be non-empty text")
    copy = "\n".join(fields)
    # An HTML comment in plain-text metadata would be escaped by the renderer,
    # hiding a misplaced template marker from the generated-markup check.
    if "<!--" in copy or not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", project.color):
        raise ValueError("Invalid directory card text or color class")
    validate_public_output(copy)
    card = project_card(project.name, project.topic if member else "Outside CLAW",
                        "0 curated records. " + project.description, project.url, project.action, project.color, member=member)
    # Only the exact project heading and link destination are approved here.
    # The renderer's remaining markup must pass the same check as the full page.
    screened = card.replace(f"<h3>{escape(project.name)}</h3>", "<h3></h3>", 1)
    screened = screened.replace(f'href="{escape(project.url, quote=True)}"', 'href=""', 1)
    validate_public_output(screened)
    return card


def insert_public_section(page, marker, region, markup):
    """Keep directory-only names in one reviewed region per insertion."""
    matches = re.findall(region, page, re.S)
    if len(matches) != 1 or page.count(marker) != 1 or marker not in matches[0]:
        raise ValueError(f"Expected one public section marker in its designated region: {marker}")
    return page.replace(marker, markup)


def add_registry_nodes(fragment, active, inventory, data):
    nodes = []
    for name in sorted(active):
        topic, unit, root = REGISTRY_INFO[name]
        node = {
            "key": name.lower(), "scale": topic, "tag": f"Curated {unit}.",
            "records": inventory[name]["records"], "unit": "records", "root": root,
            "vocab": [v for v, n in data["heat"][name].items() if n],
            "github": "https://github.com/CultureBotAI/" + name,
            "site": f"https://culturebotai.github.io/{name}/", "page": "",
            "license": "See the native repository", "sources": "Native registry", "extra": "",
        }
        nodes.append(f"    {name}: {script_json(node)},")
        project = next(p for p in DIRECTORY_LINKS.values() if p.name == name)
        slug = name.lower()
        fragment = fragment.replace("    --mech-edgemech-ink:",
                                    f"    --mech-{slug}: var(--project-{project.color}); "
                                    f"--mech-{slug}-ink: var(--mech-{slug});\n    --mech-edgemech-ink:", 1)
        fragment = fragment.replace("var MECH_FOCUS = {",
                                    f'var MECH_FOCUS = {{\n    {name}: "{unit}",', 1)
    return fragment.replace("var MECHS = {", "var MECHS = {\n" + "\n".join(nodes), 1)


def activity_markup(stats):
    rows = []
    for item in sorted(stats["mechs"] + stats["additional_repositories"], key=lambda r: r["repo"].lower()):
        name = item.get("mech") or item["repo"]
        repo = item["repo"]
        rows.append(f'<li data-repo="{repo}"><a href="https://github.com/CultureBotAI/{repo}'
                    f'/pulls?q=is%3Apr+is%3Amerged">{escape(name)}</a>'
                    f'<b>{item["merged_prs"]:,}</b></li>')
    return ('<details id="repository-activity" class="fleet-section-target">'
            f'<summary>Merged pull requests by repository ({len(rows)})</summary>'
            f'<p>All merged pull requests counted on {_audit_date(stats["as_of"], "PR activity"):%B %-d, %Y} '
            'UTC, including software and curation.</p>'
            '<ul class="fleet-activity">' + "".join(rows) + '</ul></details>')


def admission_rows():
    return json.loads((FLEET / "data/admissions.json").read_text())


def onboarding_markup(members):
    admissions = admission_rows()
    if set(admissions) != members:
        raise ValueError("Every public member must have admission evidence")
    items = []
    for name, row in sorted(admissions.items(), key=lambda item: item[1]["date"], reverse=True):
        date = _audit_date(row["date"], name)
        sha = row["revision"]
        if not SHA.fullmatch(sha):
            raise ValueError(f"{name}: invalid admission revision")
        slug = name.lower()
        color = next(("--project-" + p.color for p in DIRECTORY_LINKS.values() if p.name == name),
                     f"--mech-{slug}-ink")
        items.append(f'<li data-admission="{name}" style="--ci: var({color})">'
                     f'<a href="https://github.com/CultureBotAI/culturebotai-claw/commit/{sha}">'
                     f'<strong>{name}</strong> <time datetime="{date}">{date:%b %-d, %Y}</time></a></li>')
    return ('<ul class="fleet-joined">' + "".join(items[:3]) + '</ul>'
            '<details><summary>Earlier admissions</summary><ul class="fleet-joined">'
            + "".join(items[3:]) + '</ul></details>')


def assemble(template, fragment, data, snapshot, stats, census, features, recent=None, infrastructure=None):
    if recent is None:
        recent = json.loads((FLEET / "data/recent_terms.json").read_text())
    validate(snapshot)
    members = set(snapshot["mechs"])
    if infrastructure is None:
        infrastructure = json.loads((FLEET / "infrastructure.json").read_text())
    infrastructure_html = infrastructure_markup(infrastructure, snapshot)
    infrastructure_names = set(infrastructure["members"])
    registries = {project.name for project in DIRECTORY_LINKS.values()}
    if not registries <= REGISTRIES or not (members & REGISTRIES) <= registries:
        raise ValueError("Check the reviewed registry links against CLAW membership")
    active = registries & set(ORDER)
    empty = registries - active
    names = (set(ORDER) | members) - infrastructure_names - empty
    matrix_names = names | infrastructure_names
    project_names = matrix_names | registries
    inventory = registry_state()
    template = registry_cards(template, inventory)
    if active:
        fragment = add_registry_nodes(fragment, active, inventory, data)
    undeclared = project_names - members
    badges = re.findall(r"<!--FLEET_BADGE:([^>]+)-->", template)
    cards = card_names(template)
    metadata = fragment.split("var MECHS = {", 1)[1].split("\n  };", 1)[0]
    node_names = re.findall(r"^\s+([A-Za-z]+Mech):\s*\{", metadata, re.MULTILINE)
    if any(is_withheld(n) for n in (
            list(names) + badges + cards + node_names + list(data.get("order", ()))
            + [k for k in data.get("heat", ()) if k != "kg-microbe"] + [k for k in census if not k.startswith("_")])):
        raise ValueError("Withheld Mech must not appear on the X-Mech page or in its statistics")
    if len(badges) != len(names) or set(badges) != names:
        raise ValueError("Mech cards must match declared suite membership exactly")
    if len(cards) != len(names) or set(cards) != names:
        raise ValueError("Actual Mech cards must match declared suite membership exactly")
    if len(node_names) != len(names) or set(node_names) != names:
        raise ValueError("Graph metadata must match declared suite membership exactly")
    for variable, fields in (("XREFS", ("from", "to")), ("HUB", ("mech",))):
        block = fragment.split("var " + variable + " = [", 1)[1].split("\n  ];", 1)[0]
        for field in fields:
            identities = re.findall(r"\b" + field + r':\s*"([^"\n]+)"', block)
            if any(identity not in names for identity in identities):
                raise ValueError("Graph references must use public corpus members")
    measured = set(data["order"])
    if set(eligible("activity")) != members:
        raise ValueError("Activity must cover every public member")
    if set(eligible("census")) != names:
        raise ValueError("Census must reflect the participation decisions")
    if not measured or len(data["order"]) != len(measured) or measured != names:
        raise ValueError("Census order must cover the eligible catalogues exactly once")
    comparisons = data.get("comparisons", {})
    if set(comparisons) - {"kg-microbe"} or set(comparisons) & names:
        raise ValueError("Heatmap comparisons must be separate from Mech membership")
    heat_rows = measured | set(comparisons)
    if set(data["heat"]) != heat_rows or any(set(data["heat"][m]) != set(data["voc"]) for m in heat_rows):
        raise ValueError("Census heat rows must cover the measured members and vocabularies")
    measured_mechs = {name: mech for name, mech in census.items() if not name.startswith("_")}
    if set(measured_mechs) != measured:
        raise ValueError("Census members must match the measured graph and heat rows")
    positive_cells = {m + "--" + v for m in heat_rows for v, n in data["heat"][m].items() if n}
    if set(data["cells"]) != positive_cells:
        raise ValueError("Every populated heatmap cell must have a matching-record count")
    if any(type(n) is not int or n < 1 for n in data["cells"].values()):
        raise ValueError("Heatmap matching-record counts must be positive integers")
    if any(edge["a"] not in measured or edge["b"] not in measured for edge in data["vocab_edges"]):
        raise ValueError("Census edges must connect measured members")
    replacements = {
        "/*FLEET_DATA*/{}/*END*/": script_json(data),
        "/*FLEET_MANIFEST*/{}/*END_MANIFEST*/": script_json(snapshot),
    }
    for token, value in replacements.items():
        if fragment.count(token) != 1:
            raise ValueError(f"Expected one {token}")
        fragment = fragment.replace(token, value)
    if template.count("<!--FLEET_FRAGMENT-->") != 1:
        raise ValueError("Expected one fleet fragment")
    page = template.replace("<!--FLEET_FRAGMENT-->", fragment)
    source = snapshot["source"]
    counted = {m["mech"] for m in stats["mechs"]}
    if counted != names or len(stats["mechs"]) != len(names):
        raise ValueError("Mech stats must cover every suite member exactly once")
    prs_total, pr_repo_count = pr_activity(stats)
    additional = project_sites()
    if active:
        for row in stats["mechs"]:
            name = row["mech"]
            if name in active and (row["records"] != inventory[name]["records"]
                                   or row["source_revision"] != inventory[name]["source_revision"]):
                raise ValueError(f"{name}: registry and census inventories disagree")
    # Keep the independently dated site audits in their original groups even
    # when a registry joins (or leaves) the measured record catalogue.
    site_cards = [name for name in cards if name not in registries]
    validate_site_features(features, site_cards)
    project_order = sorted(infrastructure_names | registries)
    extra = {name: additional[name] for name in project_order}
    for name, item in infrastructure["members"].items():
        if not item["site"]:
            extra[name] = {"repository": additional[name]["repository"], "site": None,
                           "note": "No published infrastructure browser was declared."}
    all_sites = {**features, "mechs": {**features["mechs"], **extra}}
    validate_site_features(all_sites, project_names, include_projects=True)
    scales = card_scales(template)
    counts = fleet_records(template)
    if set(counts) != names:
        raise ValueError("Every counted Mech card must carry a record count")
    # The census is a dated scan, so its vocabulary tally is labelled with its own
    # run date rather than as current, and its coverage is stated below.
    # Keys beginning with an underscore are the scan's own metadata, not Mechs.
    # Read rather than pop: assemble() is handed a parsed document and must not
    # consume it, or a second call with the same object fails (#81).
    as_of = census["_as_of"]
    vocabularies = set(data["voc"])
    kg = comparisons.get("kg-microbe")
    kg_note = ""
    if kg:
        kg_note = ('<p class="fleet-heat-note"><b>kg-microbe comparison:</b> '
                   f'{kg["records"]:,} KGX node records from the '
                   f'<a href="{escape(kg["source"]["release_url"], quote=True)}">'
                   f'{escape(kg["source"]["release"])} core release</a>. '
                   'Counts include identifiers in node fields, cross-references and descriptions, '
                   'using the same namespace registry as the Mechs. They exclude edges, graph-local '
                   'identifiers and namespaces outside that registry. Links open external term pages '
                   'or the source release. This comparison does not add a Mech or scientific records '
                   'to the suite totals.</p>')
    infra = infrastructure["members"]
    tokens = {
        "<!--FLEET_PUBLIC_PROJECT_COUNT-->": str(len(project_names)),
        "<!--FLEET_SUPPORT_COVERAGE-->": (
            f"The pinned CLAW manifest lists {len(members)} of the {len(project_names)} public projects. "
            "Dashed circles mark projects outside the manifest." if undeclared else
            f"The pinned CLAW manifest lists all {len(project_names)} public projects."),
        "<!--FLEET_UNDECLARED_KEY-->": (
            '<span><i class="u"></i>not declared in CLAW</span>' if undeclared else ""),
        "<!--FLEET_PUBLIC_MEMBER_COUNT-->": str(len(members)),
        "<!--FLEET_INFRASTRUCTURE_INTRO-->": (
            " and [shared infrastructure](#shared-curation-infrastructure)" if infrastructure_names else ""),
        "<!--FLEET_DIRECTORY-->": directory_items(all_sites, scales, infra),
        "<!--FLEET_INFRASTRUCTURE_SCOPE-->": "".join(
            f'<a href="#shared-curation-infrastructure">{escape(name)}</a> provides shared infrastructure. '
            for name in sorted(infra)),
        "<!--FLEET_PR_BREAKDOWN-->": activity_markup(stats),
        "<!--FLEET_ONBOARDING-->": onboarding_markup(members),
        "<!--FLEET_INFRASTRUCTURE_CARDS-->": "\n".join(
            project_card(name, "Shared infrastructure", item["description"],
                         item["site"] or "https://github.com/" + item["repository"],
                         "Open browser" if item["site"] else "GitHub repository", "infrastructure")
            for name, item in sorted(infrastructure["members"].items(), key=lambda entry: entry[0].casefold())),
        "<!--FLEET_COUNT-->": str(len(names)),
        "<!--FLEET_COUNT_WORD-->": number_word(len(names)),
        "<!--FLEET_RECORDS_TOTAL-->": f"{sum(counts.values()):,}",
        "<!--FLEET_VOCAB_COUNT-->": f"{len(vocabularies):,}",
        "<!--FLEET_KG_CENSUS_NOTE-->": kg_note,
        # State coverage from the measured corpus and suite membership.
        "<!--FLEET_CENSUS_COVERAGE-->": (f"all {number_word(len(names))} corpus catalogues" if len(measured_mechs) == len(names)
                                         else f"{number_word(len(measured_mechs))} of the {number_word(len(names))} corpus catalogues"),
        # The scan's own run date, carried in the file it writes. Not the file's
        # mtime: git neither records nor restores those, so a fresh clone would
        # date the census to the day somebody cloned it.
        "<!--FLEET_CENSUS_DATE-->": datetime.date.fromisoformat(as_of).strftime("%-d %B %Y"),
        "<!--FLEET_PRS_TOTAL-->": f"{prs_total:,}",
        "<!--FLEET_PR_REPO_COUNT-->": str(pr_repo_count),
        "<!--FLEET_ARTIFACT_COUNT-->": str(snapshot["artifact_count"]),
        "<!--FLEET_INFRASTRUCTURE-->": infrastructure_html,
        "<!--FLEET_EDGE_SAMPLE-->": (
            f'<a href="{escape(infra["EdgeMech"]["site"], quote=True)}#browse">November 12 sample</a>'
            if infra.get("EdgeMech", {}).get("site") else "November 12 sample"),
        "<!--FLEET_INFRASTRUCTURE_NOTE-->": (
            f'The manifest also declares {number_word(len(members & infrastructure_names))} '
            'infrastructure member' + ('s' if len(members & infrastructure_names) != 1 else '') +
            ': ' + ", ".join(escape(name) for name in sorted(members & infrastructure_names)) + '.'
            if members & infrastructure_names else "No infrastructure member has a manifest declaration."),
        "<!--FLEET_UNDECLARED_NOTE-->": (
            " The support matrix has no CLAW declaration for "
            + ", ".join(escape(name) for name in cards + sorted(infrastructure_names) if name not in members) + "."
            if matrix_names - members else ""),
        "<!--FLEET_MANIFEST_SOURCE-->": f'<a href="{escape(source["url"], quote=True)}">CLAW fleet manifest at {escape(source["revision"][:7])}</a>',
        "<!--FLEET_CAPABILITIES-->": capability_rows(snapshot, cards + sorted(infrastructure_names)),
        "<!--FLEET_CAPABILITY_HEAD-->": capability_head(snapshot),
        "<!--FLEET_SITE_COLGROUPS-->": site_feature_colgroups(features),
        "<!--FLEET_SITE_HEAD-->": site_feature_head(features),
        "<!--FLEET_SITE_ROWS-->": site_feature_rows(features, site_cards),
        "<!--FLEET_SITE_TOTALS-->": site_feature_totals(all_sites),
        "<!--FLEET_SITE_KEY-->": site_feature_key(all_sites),
        "<!--FLEET_SITE_EVIDENCE-->": site_feature_evidence(features, site_cards),
        "<!--FLEET_SITE_DATE-->": datetime.date.fromisoformat(features["checked_on"]).strftime("%B %-d, %Y"),
        "<!--FLEET_SITE_RECHECKS-->": site_feature_rechecks(features, site_cards),
        "<!--FLEET_PROJECT_DATES-->": project_check_dates(extra),
        "<!--FLEET_DUF_SCHEMA_NOTE-->": site_schema_note(features, "DUFMech"),
        "<!--FLEET_SITE_COUNT_WORD-->": number_word(sum(m.get("site") is not None for m in all_sites["mechs"].values())),
        "<!--FLEET_SITE_FEATURE_COUNT_WORD-->": number_word(len(features["catalogue"])),
        "<!--FLEET_RECENT_TERMS-->": recent_terms_markup(recent, cards, stats=stats),
    }
    tokens.update({f"<!--FLEET_BADGE:{name}-->": '<span class="badge">' +
                   ('in fleet manifest' if name in members else 'not yet in fleet manifest') + '</span>'
                   for name in names})
    for mech in stats["mechs"]:
        prs = f"{mech['merged_prs']:,} merged PRs"
        # A null reviewed count means the Mech's schema has no status that can
        # say REVIEWED, which is not the same as nothing having been reviewed,
        # so the card says nothing rather than zero. See mech_stats.py.
        line = prs if mech["reviewed"] is None else f"{mech['reviewed']:,} reviewed \u00b7 {prs}"
        tokens[f"<!--FLEET_STATS:{mech['mech']}-->"] = line
    for token, value in tokens.items():
        if token not in page:
            raise ValueError(f"Missing source token {token}")
        page = page.replace(token, value)
    validate_public_output(page)
    # Project names are inserted only after screening the data-backed page.
    # Each slot must remain inside its intended section, including the two
    # display-only table extensions. No new website verdicts or counts.
    directories = re.findall(r'<nav\b[^>]*\bid="projects"[^>]*>.*?</nav>', page, re.S)
    if len(directories) != 1:
        raise ValueError("Expected one named project directory")
    for marker, project in DIRECTORY_LINKS.items():
        if page.count(marker) != 1 or marker not in directories[0]:
            raise ValueError(f"Expected one directory link marker {marker}")
        page = page.replace(marker, directory_item(project.name, project.url, project.topic, project.color))
    projects = [p for p in DIRECTORY_LINKS.values() if p.name in empty]
    coverage = []
    for admitted in (True, False):
        links = [f'<a href="{escape(p.url, quote=True)}">{escape(p.name)}</a>'
                 for p in DIRECTORY_LINKS.values() if (p.name in members) == admitted]
        if not links:
            continue
        names_text = " and ".join(links)
        if admitted:
            noun = "registry" if len(links) == 1 else "registries"
            coverage.append(f"The website comparison also includes the {names_text} {noun}.")
        else:
            verb = "is" if len(links) == 1 else "are"
            coverage.append(f"{names_text} {verb} outside the CLAW manifest.")
    page = insert_public_section(
        page, "<!--PUBLIC_COVERAGE-->", r'<p id="project-coverage"[^>]*>.*?</p>',
        " ".join(coverage))
    # Screen all free text before inserting these two bounded sections. Only
    # exact, reviewed public names and evidence under their Pages roots qualify.
    for marker, region, markup in (
        ("<!--PUBLIC_SITE_ROWS-->", r'<tbody class="project-sites">.*?</tbody>',
         site_feature_rows(all_sites, project_order)),
        ("<!--PUBLIC_SITE_EVIDENCE-->", r'<details class="fleet-site-notes">.*?</details>',
         site_feature_evidence(all_sites, project_order, include_definitions=False)),
    ):
        screened = markup
        for project in projects:
            screened = re.sub(rf"(?<![A-Za-z0-9]){re.escape(project.name)}(?![A-Za-z0-9])", "", screened)
        validate_public_output(screened)
        page = insert_public_section(page, marker, region, markup)
    page = insert_public_section(
        page, "<!--PUBLIC_SUPPORT_ROWS-->", r'<table class="fleet-caps">.*?</table>',
        capability_rows(snapshot, [p.name for p in projects]))
    card_slot = "<!--PUBLIC_DIRECTORY_CARDS-->"
    if (template.count(card_slot) != 1 or page.count(card_slot) != 1
            or page.count('<div class="mech-cards">') != 1
            or not re.search(r'<div class="mech-cards">\s*' + card_slot, page)):
        raise ValueError("Expected one directory card marker at the start of the project grid")
    page = page.replace(card_slot, "\n".join(registry_card(p, member=p.name in members) for p in projects))
    coverage = json.loads((REPO / "assets/kgm-map/index.json").read_text())["coverage"]

    def add_map_link(match):
        card = match[0]
        heading = re.search(r"<h3\b[^>]*>(\w+Mech)</h3>", card)
        if heading and coverage.get(heading[1], {}).get("included"):
            link = f'<a href="/mechs/kgm/?mech={heading[1]}">KG-Microbe map</a>'
            return re.sub(r'(<a class="primary"[^>]+>.*?</a>)', lambda m: m[0] + link, card, count=1)
        return card

    return re.sub(r'<article class="mech-card[^"]*".*?</article>', add_map_link, page, flags=re.S)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    page = assemble((FLEET / "mechs_template.md").read_text(),
                    (FLEET / "fleet_fragment.html").read_text(),
                    json.loads((FLEET / "data/fleet_data.json").read_text()),
                    json.loads((FLEET / "data/manifest.json").read_text()),
                    json.loads((FLEET / "data/mech_stats.json").read_text()),
                    json.loads((FLEET / "data/prefix_census.json").read_text()),
                    json.loads((FLEET / "data/site_features.json").read_text()),
                    json.loads((FLEET / "data/recent_terms.json").read_text()))
    target = REPO / "mechs.md"
    if args.check:
        if target.read_text() != page:
            raise SystemExit("mechs.md is stale; run scripts/fleet/assemble_page.py")
        print("Generated mechs.md is current")
    else:
        target.write_text(page)
        print(f"Wrote mechs.md ({len(page.encode())} bytes)")


if __name__ == "__main__":
    main()
