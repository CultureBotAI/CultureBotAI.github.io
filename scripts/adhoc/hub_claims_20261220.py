"""Synchronize the Dec 20, 2026 hub refresh. Takes the frozen revisions.json
and the December 11 baseline pages. Prints a plan or applies the reviewed copy
to the listed pages. Use before translating pinned source links.
"""
import argparse
from difflib import unified_diff
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES = ["index.md", "communitymech.md", "mediaingredientmech.md", "culturemech.md",
         "resources.md", "_fleet/fleet_fragment.html", "_fleet/mechs_template.md",
         "_fleet/README.md", "_fleet/audit_notes.json", "_fleet/AGENT_NOTES.md", "CLAUDE.md"]


def update(path, text, pins):
    old_claw = "952f1c614e083a4ba7fbec8d47fe3fa22399b53c"
    claw = pins["claw"]
    ptm = pins["mechs"]["ProteinTraitsMech"]["sha"]
    licence = f"https://github.com/CultureBotAI/proteintraitsmech/blob/{ptm}/LICENSE#L26-L30"
    text = text.replace(old_claw, claw).replace("at 952f1c6 declares", "at " + claw[:7] + " declares")
    text = text.replace("December 11, 2026", "December 20, 2026")
    text = text.replace("2026-12-11 06:03 UTC", "2026-12-20 08:35 UTC")
    text = text.replace("December 11 UTC snapshot", "December 20 UTC snapshot")
    text = text.replace("December 11 pins", "December 20 pins")
    text = text.replace("December 11 snapshot", "December 20 snapshot")
    text = text.replace("bound was 06:03 UTC", "bound was 08:35 UTC")
    text = text.replace("3,209", "3,220").replace("10 assay records", "12 assay records")
    text = text.replace("10 AssayMech records", "12 AssayMech records")
    text = text.replace("four operational assays", "six operational assays")
    if path == "_fleet/fleet_fragment.html":
        text = text.replace("Five records belong to two categories. Their 245 cross-corpus links",
                            "Five records belong to two categories. The catalogue includes 117 causal graphs across 116 records. The 245 cross-corpus links")
        text = text.replace("records: 3209,", "records: 3220,")
        text = text.replace("records: 10, unit: \"assay records\"", "records: 12, unit: \"assay records\"")
        text = text.replace("Nine records have METPO groundings.", "Eleven records have METPO groundings.")
        text = text.replace("1,301 records with REVIEWED status; 2,143 ontology-grounded; 175 corroborated by two or more sources.",
                            "The workflow marks 1,418 records REVIEWED. Of all habitats, 2,067 have ontology groundings and 166 have two or more sources.")
        if "CC0 1.0 Pfam data via PGAP" not in text:
            text = text.replace("CC BY-SA 4.0 TIGRFAMs material", "CC BY-SA 4.0 TIGRFAMs material · CC0 1.0 Pfam data via PGAP")
    if path == "resources.md":
        text = text.replace("116 describe 117 causal mechanisms", "116 contain a total of 117 causal graphs")
        text = text.replace("**122 cofactor records**. Five records",
                            "**122 cofactor records**. Of these, 116 contain a total of 117 causal graphs. "
                            "See the [biotin diagram and supporting evidence](https://culturebotai.github.io/CofactorMech/records/biotin/index.html#causal-graphs). Five records")
        if "CC0 1.0 for Pfam family data" not in text:
            text = text.replace("/LICENSE#L21)", f"/LICENSE#L21) · [CC0 1.0 for Pfam family data distributed through NCBI PGAP]({licence})")
    if path == "_fleet/mechs_template.md":
        text = text.replace("under CC BY-SA 4.0. CofactorMech",
                            f'under CC BY-SA 4.0 and <a href="{licence}">Pfam family data distributed through NCBI PGAP</a> under CC0 1.0. CofactorMech')
    if path == "_fleet/audit_notes.json":
        text = text.replace("The records carry 245 cross-corpus links.",
                            "The corpus contains 117 causal graphs across 116 records and 245 cross-corpus links.")
    if path == "_fleet/README.md":
        text = text.replace("records in two categories). AssayMech contributes",
                            "records in two categories). The cofactor records include 117 causal graphs across 116 entries. AssayMech contributes")
        text = text.replace("Since December 5, the cards gained 108 cofactors, 45 pathways, 32 traits and one assay.",
                            "Since December 11, the cards gained eleven habitats and two assays.")
        text = text.replace("The stat strip lists one orchestrator and one project website\nalongside the sixteen knowledge factories.",
                            "The directory lists 19 public projects, including the 17 public CLAW members.")
        text = text.replace("TIGRFAMs material in NCBI PGAP-derived records under CC BY-SA 4.0.",
                            "TIGRFAMs material in NCBI PGAP-derived records under CC BY-SA 4.0 and Pfam family data distributed through PGAP under CC0 1.0.")
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--only", choices=PAGES)
    args = parser.parse_args()
    pins = json.loads((Path(os.environ["SNAP"]) / "revisions.json").read_text())
    if not pins["pinned_at_utc"].startswith("2026-12-20T08:35"):
        raise ValueError("Expected the December 20 08:35 UTC acquisition")
    for path in [args.only] if args.only else PAGES:
        target = ROOT / path
        before = target.read_text()
        after = update(path, before, pins)
        if before != after:
            print(path, sum(line.startswith("+") and not line.startswith("+++")
                            for line in unified_diff(before.splitlines(), after.splitlines())))
            if args.apply:
                target.write_text(after)


if __name__ == "__main__":
    main()
