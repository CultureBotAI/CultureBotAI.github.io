"""Website evidence for public projects beyond the dated corpus census."""
import json
from pathlib import Path
from urllib.parse import urlsplit

from roots import validate_public_sources

AUDITS = Path(__file__).resolve().parents[2] / "_fleet/data/project_sites.json"
# Only these reviewed public sites may bypass the CLAW source guard, and
# only in website checks. Never pass this list to a scientific data reader.
OUTSIDE_CLAW = frozenset({"GapMech", "ScaleupMech"})
NEW_CATALOGUES = frozenset({"RNATraitsMech"})
INFRASTRUCTURE = frozenset({"EdgeMech"})


def reviewed_site(name, entry):
    """Require the exact repository and Pages root before issuing a request."""
    if name not in OUTSIDE_CLAW | NEW_CATALOGUES | INFRASTRUCTURE:
        return False
    repo = f"CultureBotAI/{name}"
    if (entry.get("repository") != f"https://github.com/{repo}" or
            entry.get("site") != f"https://culturebotai.github.io/{name}/"):
        raise ValueError(f"{name}: withheld Mech or mismatched project repository and Pages root")
    if name not in OUTSIDE_CLAW:
        validate_public_sources([{"name": name, "repository": repo}])
    return True


def project_sites():
    rows = json.loads(AUDITS.read_text())
    if set(rows) != OUTSIDE_CLAW | NEW_CATALOGUES | INFRASTRUCTURE:
        raise ValueError("Website audits must cover the reviewed projects exactly")
    for name, entry in rows.items():
        reviewed_site(name, entry)
        if not entry.get("checked_on") or not entry.get("scope"):
            raise ValueError(f"{name}: missing site audit date or scope")
        for verdict in entry["features"].values():
            url = verdict.get("url", "")
            path = urlsplit(url).path
            if (not url.startswith(entry["site"]) or "%" in path or "\\" in path
                    or any(segment in {".", ".."} for segment in path.split("/"))):
                raise ValueError(f"{name}: evidence must link to the reviewed project website")
    return rows
