"""The one parser for the Mech cards in _fleet/mechs_template.md.

assemble_page.py, check_cards.py and the tests used to read the card markup with
three separate regexes, and check_cards.py paired each Mech with the *next*
figure in the file, so a card missing its figure silently took its neighbour's
(#114). Everything now reads the cards here, one <article> at a time.
"""
from __future__ import annotations

import collections
from html import unescape
import re

from participation import MEMBERS, REGISTRIES, registry_state

REGISTRY_CARDS = "<!--FLEET_REGISTRY_CARDS-->"
REGISTRY_INFO = {
    "GapMech": ("Open questions", "knowledge gaps", "KnowledgeGap"),
    "ScaleupMech": ("Process scale-up", "scale transfers", "ScaleTransferRecord"),
}


def registry_cards(template, state=None):
    """Materialize a numbered card only once the native registry has records."""
    if REGISTRY_CARDS not in template:
        return template
    state = registry_state() if state is None else state
    cards = []
    for name in sorted(REGISTRIES):
        count = state[name]["records"]
        if not count:
            continue
        revision = state[name]["source_revision"]
        topic, unit, _ = REGISTRY_INFO[name]
        directory = MEMBERS[name].paths[0].split("/*")[0]
        repo = "https://github.com/CultureBotAI/" + name
        slug = name.lower()
        cards.append(f'''  <article class="mech-card" data-mech="{name}" style="--c: var(--mech-{slug}); --ci: var(--mech-{slug}-ink)">
    <header><h3>{name}</h3><span class="scale">{topic}</span></header>
    <p class="tag">The native registry of {unit}.</p>
    <div class="num"><b>{count:,}</b><span>curated records</span></div>
    <p class="prov"><!--FLEET_STATS:{name}--></p>
    <div class="row"><a class="primary" href="https://culturebotai.github.io/{name}/">Browse</a><a href="{repo}/tree/{revision}/{directory}">Records at pin</a><a href="{repo}">GitHub</a><a href="#fleet-graph" data-show>Show in graph</a><!--FLEET_BADGE:{name}--></div>
  </article>''')
    return template.replace(REGISTRY_CARDS, "\n".join(cards))

ARTICLE = re.compile(r'<article\b[^>]*\bdata-mech="([^"]+)"[^>]*>(.*?)</article>', re.S)
# A card's headline tile, counted whatever it holds, so a malformed second tile
# cannot slip past the one-per-card rule (#261).
TILE = re.compile(r'<div class="num">')
# The figure in a tile: plain digits, or digits grouped in threes by commas, so
# "<b>,</b>" is unreadable rather than int("") (#261) and "32,06" is unreadable
# rather than 3206 (#264).
FIGURE = re.compile(r'<div class="num"><b>(\d{1,3}(?:,\d{3})+|\d+)</b>')


def card_names(template: str) -> list[str]:
    """Every card's Mech, in page order, duplicates kept."""
    return [mech for mech, _ in ARTICLE.findall(registry_cards(template))]


def card_scales(template: str) -> dict[str, str]:
    """Read the topic shown beside each card's project name for the directory."""
    scales = {}
    for mech, body in ARTICLE.findall(registry_cards(template)):
        labels = re.findall(r'<span class="scale">([^<]*)</span>', body)
        if len(labels) != 1 or not labels[0].strip():
            raise ValueError(f"{mech} needs one topic label for the project directory")
        scales[mech] = unescape(labels[0].strip())
    return scales


def markup_problems(template: str, uncounted=()) -> list[tuple[str, str]]:
    """Require one figure per counted card, or one explicit uncounted status.

    A card with two figures used to be read as its first, and a figure outside
    every card was ignored, so a second stat tile changed the fleet total without
    failing anything (#218). "-" stands for a figure that belongs to no card.
    """
    problems = []
    for mech, body in ARTICLE.findall(registry_cards(template)):
        tiles = len(TILE.findall(body))
        if mech in uncounted:
            if tiles or len(re.findall(r'<div class="status"><b>[^<]+</b>', body)) != 1:
                problems.append((mech, "uncounted card must state one status and no record count"))
            continue
        if tiles == 0:
            problems.append((mech, "card has no headline figure"))
        elif tiles > 1:
            problems.append((mech, f"card has {tiles} headline figures; it must have exactly one"))
        elif not FIGURE.search(body):
            problems.append((mech, "card's headline figure is unreadable"))
    for mech, count in collections.Counter(card_names(template)).items():
        if count > 1:
            # The nightly would check only one of them (#262).
            problems.append((mech, f"{count} cards for one Mech"))
    outside = len(TILE.findall(ARTICLE.sub("", template)))
    if outside:
        problems.append(("-", f"{outside} headline figure(s) outside any card"))
    return problems


def card_figures(template: str) -> dict[str, int]:
    """Each card's headline figure, keyed by Mech.

    Read inside the card's own <article>, so a card without a figure is absent
    rather than borrowing the next card's. A card with more than one headline
    tile, an unreadable one, or a second card for the same Mech is absent too;
    markup_problems() says which cards those are.
    """
    names = collections.Counter(card_names(template))
    figures: dict[str, int] = {}
    for mech, body in ARTICLE.findall(registry_cards(template)):
        hits = FIGURE.findall(body)
        if names[mech] == 1 and len(TILE.findall(body)) == 1 and len(hits) == 1:
            figures[mech] = int(hits[0].replace(",", ""))
    return figures
