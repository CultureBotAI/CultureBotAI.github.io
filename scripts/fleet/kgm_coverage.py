"""X-Mech KGM map, 2027-01-02. Join explicit native fields against the verified node vocabulary."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote

from kgm_reference import verified_keys, SOURCE
from kgm_inputs import digest, verify_input
from map_inputs import CENSUS, PINS

# An exact own ID wins over an explicit mapping. Otherwise use substantive
# linked nodes. Never scan arbitrary labels, predicates, lineage or evidence.
FIELDS = {
    "AssayMech": "ontology_groundings.term_id",
    "HabitatMech": "xrefs source_attestations.source_id parent_habitats characteristic_taxa.taxon_id causal_graphs.nodes.grounding",
    "TraitMech": "xrefs parent_traits range_ canonical_examples.taxon_id causal_graphs.nodes.grounding",
    "CellStructureMech": "xrefs parent_structures part_of canonical_examples.taxon_id taxonomic_distribution.taxon_id causal_graphs.nodes.grounding",
    "CommunityMech": "taxonomy.taxon_term.term.id",
    "CultureMech": "ingredients.term.id ingredients.mediaingredientmech_chebi_term.id solutions.term.id solutions.composition.term.id solutions.composition.mediaingredientmech_chebi_term.id target_organisms.term.id",
    "MediaIngredientMech": "ontology_mapping.ontology_id",
    "NaturalProductMech": "xrefs producer_organisms.taxon_id biosynthetic_gene_clusters.organism_taxon_id occurrences.taxon_id biosynthetic_pathway.product biosynthetic_pathway.reaction_id biosynthetic_pathway.substrates biosynthetic_pathway.products causal_graphs.nodes.identifier",
    "AntibioticMech": "xrefs parent_compounds activity_roles producer_organisms.taxon_id molecular_targets.taxon_id resistance_mechanisms.taxon_id activity_spectrum.taxon_id causal_graphs.nodes.grounding",
    "PathwayMech": "participants.id taxa.id reactions.id mechanistic_edges.subject mechanistic_edges.object",
    "CMMMech": "identifiers.id mechanisms.organisms.id mechanisms.protein_examples.target_organism.id mechanisms.protein_examples.go_terms.id mechanisms.protein_examples.ec_numbers",
    "TaxonMech": "",
    "ProteinTraitsMech": "xrefs parent_traits trait_relations.object canonical_examples.taxon_id causal_graphs.nodes.grounding chemical_participants.chebi mapped_xrefs.object",
    "AIMech": "aio_mappings.target parents relationships.target",
    "DUFMech": "interpro_id",
    "CofactorMech": "causal_graphs.nodes.chemical_id related_records.identifier related_records.target_chemical_id",
    "RNATraitsMech": "molecular_functions.term.id sequence_features.term.id",
    "EdgeMech": "subject object",
}
MAPPINGS = {
    "CofactorMech": "chemical_id",
    "MediaIngredientMech": "kg_microbe_node_id",
    "CultureMech": "kg_microbe_match media_term.term.id",
}
EDGE_PIN = "c8cbe3d89d553fea683873edac1eecb61e1f4794"
EDGE_FILE = "artifacts/edge-sample-review-20261112/manifest.jsonl"
EDGE_SHA = "1457df4e1528d7749f39bc47b6a00d06571ea215e39934216f4bc75a2dc6c4f4"
EDGE = "EdgeMech"


def sample(checkout):
    raw = (checkout / EDGE_FILE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != EDGE_SHA:
        raise ValueError("Unexpected public occurrence sample")
    for line in raw.splitlines():
        item = json.loads(line)
        key = item["occurrence_id"]
        label = " → ".join(item[name + "_label"] or item[name] for name in ("subject", "object"))
        url = "https://culturebotai.github.io/EdgeMech/?id=" + quote(key, safe="") + "#detail"
        yield key, [(field, item[field]) for field in ("subject", "object")], [key, label, url]


def classify(name, pairs, nodes):
    own = {v for k, v in pairs if k in ("identifier", "id")}
    mapped = {v for k, v in pairs if k in MAPPINGS.get(name, "").split()}
    linked = {v for k, v in pairs if k in FIELDS[name].split()}
    for kind, candidates in (("self", own), ("mapping", mapped), ("linked", linked)):
        hits = candidates & nodes
        if hits:
            return kind, sorted(hits)
    return "missing", []


def qualifies(count, total):
    return total > 0 and 5 * count >= total


def binding(directory, name):
    target = directory / "matched" / (name + ".jsonl")
    if name == EDGE:
        source = digest(directory / "sites-src" / EDGE / EDGE_FILE)
        if source != EDGE_SHA:
            raise ValueError("Unexpected EdgeMech input")
    else:
        path = directory / "inputs" / (name + ".jsonl")
        verify_input(name, path)
        source = digest(path)
    return dict(
        source=source,
        weights=SOURCE,
        policy=digest(Path(__file__)),
        decisions=digest(target.with_suffix(".json")),
        matches=digest(target),
    )


def verified_report(directory, name):
    target = directory / "matched" / (name + ".json")
    if json.loads(target.with_suffix(".receipt").read_text()) != binding(directory, name):
        raise ValueError(f"{name}: stale KG matches, recompute coverage")
    return json.loads(target.read_text())


def report(directory, name, nodes):
    counts = Counter()
    edge = name == EDGE
    total = 10000 if edge else CENSUS[name]["files"]
    hidden = (
        0
        if edge
        else json.loads(
            (Path(__file__).resolve().parents[2] / "assets/mech-map/index.json").read_text()
        )["sources"][name]["excluded"]
    )
    if edge:
        rows = sample(directory / "sites-src" / EDGE)
    else:
        verify_input(name, directory / "inputs" / (name + ".jsonl"))

        def records():
            with (directory / "inputs" / (name + ".jsonl")).open() as stream:
                for line in stream:
                    key, terms = json.loads(line)
                    yield key, terms, None

        rows = records()
    output = directory / "matched"
    output.mkdir(exist_ok=True)
    stream = NamedTemporaryFile("w", dir=output, prefix=name, delete=False)
    staged = Path(stream.name)
    try:
        with stream:
            for i, (key, pairs, detail) in enumerate(rows):
                kind, hits = classify(name, pairs, nodes)
                counts[kind] += 1
                if hits:
                    print(json.dumps([i, key, kind, hits, detail], separators=(",", ":")), file=stream)
        if counts.total() + hidden != total:
            raise ValueError(f"Bad input count for {name}")
        staged.replace(output / (name + ".jsonl"))
    finally:
        staged.unlink(missing_ok=True)
    matched = counts.total() - counts["missing"]
    data = dict(
        source=EDGE_PIN if edge else PINS[name],
        total=total,
        hidden=hidden,
        own=counts["self"],
        mapped=counts["mapping"],
        linked=counts["linked"],
        matched=matched,
        included=qualifies(matched, total),
    )
    (output / (name + ".json")).write_text(json.dumps(data))
    (output / (name + ".receipt")).write_text(json.dumps(binding(directory, name)))
    print(name, total, matched, round(matched / total * 100, 2), data["included"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("names", nargs="+", choices=sorted(FIELDS))
    args = parser.parse_args()
    nodes = {key for key, *_ in verified_keys(args.directory / "kg")}
    if len(nodes) != 2433979:
        raise ValueError("Nonunique node vocabulary")
    for mech in args.names:
        report(args.directory, mech, nodes)
