"""One explicit participation decision for each public CLAW member.

The manifest authorizes publication. These decisions describe the unit of
analysis. A record reader must never infer eligibility from a repository name.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import re

DATA = Path(__file__).resolve().parents[2] / "_fleet/data"
STATE = DATA / "registry_state.json"
PUBLIC = frozenset({"directory", "cards", "capabilities", "website", "trees", "activity", "admissions",
                    "map_profiles"})
RECORDS = frozenset({"census", "heatmap", "overlaps", "recent", "updates", "review_counts", "relationships",
                     "map_records"})


@dataclass(frozen=True, init=False)
class Member:
    role: str
    paths: tuple[str, ...]

    def __init__(self, role, *paths):
        if role not in {"catalogue", "registry", "infrastructure"}:
            raise ValueError(f"Unknown role {role}")
        if bool(paths) != (role != "infrastructure"):
            raise ValueError(f"Invalid inventory for {role}")
        object.__setattr__(self, "role", role)
        object.__setattr__(self, "paths", paths)


# Order determines the stable order in the heatmap and overlap file names.
MEMBERS = {
    "HabitatMech": Member("catalogue", "data/habitats/**/*.yaml"),
    "CommunityMech": Member("catalogue", "kb/communities/*.yaml", "data/isolates/*.yaml"),
    "TraitMech": Member("catalogue", "data/traits/**/*.yaml"),
    "PathwayMech": Member("catalogue", "data/pathways/**/*.yaml"),
    "CellStructureMech": Member("catalogue", "data/structures/**/*.yaml"),
    "ProteinTraitsMech": Member("catalogue", "data/traits/**/*.yaml"),
    # Keep all physical snapshots in revision checks; the logical-record
    # adapter selects only the newest manifest and its verified JSON payload.
    "DUFMech": Member("catalogue", "data/worklists/interpro-pfam-duf-*.json"),
    "NaturalProductMech": Member("catalogue", "data/natural_products/**/*.yaml"),
    "AntibioticMech": Member("catalogue", "data/antibiotics/**/*.yaml"),
    "CMMMech": Member("catalogue", "data/records/**/*.yaml", "data/records/**/*.yml"),
    "MediaIngredientMech": Member("catalogue", "data/ingredients/**/*.yaml"),
    "CultureMech": Member("catalogue", "data/merge_yaml/merged/*.yaml"),
    # Species-level and infraspecific taxon records, keyed by NCBI Taxonomy id;
    # each carries its lineage, so higher taxa are counted once per record under
    # them. Measured since #87; before that only mech_stats.py read it.
    "TaxonMech": Member("catalogue", "data/taxa/**/*.yaml"),
    # Imported AIO classes and separately maintained AIMech-native concepts.
    # Source ontology exports, review/history sidecars and reference downloads
    # are not additional concept records.
    "AIMech": Member("catalogue", "data/aio/*.yaml", "data/curated/*.yaml"),
    "CofactorMech": Member("catalogue", "data/cofactors/*.yaml"),
    "AssayMech": Member("catalogue", "data/assays/*.yaml"),
    "RNATraitsMech": Member("catalogue", "data/traits/**/*.yaml"),
    "GapMech": Member("registry", "data/knowledge_gaps/**/*.yaml"),
    "ScaleupMech": Member("registry", "data/scale_transfers/*.yaml"),
    "EdgeMech": Member("infrastructure"),
}
REGISTRIES = frozenset(name for name, m in MEMBERS.items() if m.role == "registry")
INFRASTRUCTURE = frozenset(name for name, m in MEMBERS.items() if m.role == "infrastructure")


# The retained discussion harvest has its own source licences, revisions
# and exporter contract. A new census must not enlarge it retroactively.
HARVEST = frozenset({
    "HabitatMech", "CommunityMech", "TraitMech", "PathwayMech", "CellStructureMech",
    "ProteinTraitsMech", "DUFMech", "NaturalProductMech", "AntibioticMech", "CMMMech",
    "MediaIngredientMech", "CultureMech", "TaxonMech", "AIMech", "CofactorMech", "AssayMech",
})


def eligibility(members, state):
    """Validate both directions before deriving any feature roster."""
    if set(members) != set(MEMBERS):
        raise ValueError("Public membership needs an explicit participation decision for every Mech")
    if set(state) != REGISTRIES:
        raise ValueError("Missing or unexpected registry inventory")
    result = {}
    for name, member in MEMBERS.items():
        if members[name]["github"].lower() != f"culturebotai/{name.lower()}":
            raise ValueError(f"{name}: membership repository mismatch")
        if member.role == "registry":
            row = state[name]
            if (not re.fullmatch("[0-9a-f]{40}", row["source_revision"])
                    or type(row["records"]) is not int or row["records"] < 0):
                raise ValueError(f"Invalid inventory for {name}")
            result[name] = PUBLIC | {"registry"} | (RECORDS if row["records"] else set())
        elif member.role == "infrastructure":
            result[name] = PUBLIC | {"infrastructure", "relationships"}
        else:
            result[name] = PUBLIC | RECORDS
        if name == "DUFMech":
            # Dated worklists establish first family appearance, not individual edits.
            result[name] -= {"updates"}
        if name in HARVEST:
            result[name] |= {"gap_harvest"}
    return result


def registry_state():
    return json.loads(STATE.read_text())


def eligible(feature):
    if feature not in PUBLIC | RECORDS | {"registry", "infrastructure", "gap_harvest"}:
        raise ValueError(f"Unknown website feature {feature}")
    decisions = eligibility(json.loads((DATA / "manifest.json").read_text())["mechs"], registry_state())
    return [name for name, features in decisions.items() if feature in features]
