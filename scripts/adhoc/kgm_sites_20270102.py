"""2027-01-02 KGM map. Resolve public site heads and active map work on GitHub, emit a local review snapshot."""

import json
import subprocess
from pathlib import Path

names = json.loads((Path(__file__).resolve().parents[2] / "_fleet/data/manifest.json").read_text())[
    "mechs"
]
query = (
    "query {"
    + " ".join(
        f'{name}:repository(owner:"CultureBotAI",name:"{name}")'
        + "{name defaultBranchRef{name target{oid}} pullRequests(states:OPEN,first:50,orderBy:{field:UPDATED_AT,direction:DESC}){nodes{number title}} issues(states:OPEN,first:50,orderBy:{field:UPDATED_AT,direction:DESC}){nodes{number title}}}"
        for name in names
    )
    + "}"
)
data = json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", "query=" + query]))["data"]
for name, row in data.items():
    if row["name"].lower() != name.lower() or row["defaultBranchRef"]["name"] != "main":
        raise ValueError(name)
    print(name, row["defaultBranchRef"]["target"]["oid"])
    for group in ("pullRequests", "issues"):
        for item in row[group]["nodes"]:
            if any(
                k in item["title"].lower()
                for k in ("map ", "embedding", "kg-microbe", "kgm ", "pacmap")
            ):
                print("  ", group, item["number"], item["title"])
