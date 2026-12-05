---
layout: default
title: "CultureMech"
description: "Autonomous knowledge factory for microbial culture media: 15,915 curated recipes from major international repositories, deduplicated into 6,325 canonical media, with LinkML schema, ontology grounding, and browser-based exploration"
permalink: /culturemech/
---

# CultureMech: Autonomous Knowledge Factory for Culture Media

## Overview

**CultureMech** is an autonomous knowledge factory for microbial culture media, combining ontology grounding, validation, provenance, and recipe deduplication with human oversight. Its current repository holds **15,915 normalized records** and **6,325 merged canonical media**. Normalized records preserve each source's formulation; merged records provide the deduplicated view. [Repository snapshot](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/README.md#corpus-snapshot).

## Explore the Published Site

- **[Recipe browser](https://culturebotai.github.io/CultureMech/app/browser.html)** — search source-specific recipes and filter by category, medium type, physical state, target organism, and ingredients. Its generated browser data is published by the repository's GitHub Actions workflow.
- **[Ingredient-derived media map](https://culturebotai.github.io/CultureMech/app/umap.html#umap-derived)** — explore media using aggregated ingredient embeddings.
- **[Direct media map](https://culturebotai.github.io/CultureMech/app/umap.html#umap-direct)** — explore the medium nodes' own KG-Microbe embeddings.
- **[Graph layout](https://culturebotai.github.io/CultureMech/app/umap_graph.html)** — another view of media similarity.

Counts were checked on December 5, 2026 (UTC) against the repository's generated corpus inventory. The landing page now distinguishes 15,915 normalized records from 6,325 merged records.

## Recent Additions

Five most recently added merged canonical media in the pinned repository snapshot ([`13c710d`](https://github.com/CultureBotAI/CultureMech/tree/13c710defa9eddf17dab531f40b915e449f68663)):

1. **[AMMONIA OXIDIZING BACTERIA MEDIUM](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/data/merge_yaml/merged/ammonia_oxidizing_bacteria_medium.yaml)** (`CultureMech:015918`, added 2026-10-22)
2. **[AUTOTROPHIC NITROBACTER MEDIUM](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/data/merge_yaml/merged/autotrophic_nitrobacter_medium_jcm_1503.yaml)** (`CultureMech:015920`, added 2026-10-22)
3. **[BAP+ MEDIUM FOR FRANKIA](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/data/merge_yaml/merged/bap_medium_for_frankia_jcm_1492.yaml)** (`CultureMech:015919`, added 2026-10-22)
4. **[METHANOCORPUSCULUM AGGREGANS MEDIUM](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/data/merge_yaml/merged/methanocorpusculum_aggregans_medium_jcm_1422.yaml)** (`CultureMech:015916`, added 2026-10-22)
5. **[MODIFIED UREAPLASMA MEDIUM](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/data/merge_yaml/merged/modified_ureaplasma_medium.yaml)** (`CultureMech:015917`, added 2026-10-22)

See recent additions across all 16 Mechs on the [X-Mech Suite overview](/mechs/#recent-additions).

## Data Architecture

| Layer | Location | Purpose |
|---|---|---|
| Raw sources | `data/raw/` | Original source payloads |
| Raw YAML | `data/raw_yaml/` | Source-shaped conversions |
| Normalized records | `data/normalized_yaml/` | Authoritative source-specific curation and browser input |
| Merged records | `data/merge_yaml/merged/` | Reproducible deduplicated media |

Source imports include MediaDive/DSMZ, TogoMedium, KOMODO, and collection-specific recipes. The normalized inventory contains 14,333 bacterial, 747 archaeal, 254 algal, 126 fungal, and 455 specialized records. These categories sum to the normalized total, not the canonical total. [Data layers](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/docs/DATA_LAYERS.md).

## Curation and Validation

Records carry ingredient amounts, ontology identifiers and labels, source references, and curation history. The LinkML schema separates composition type, nutritional class, and functional role while retaining the compatibility `medium_type` field. Validation checks schema shape, stricter record invariants, and recipe identifiers.

[MediaIngredientMech](/mediaingredientmech/) supplies ingredient identity and mapping artifacts. CultureMech retains recipe-specific composition and provenance. These structured outputs support downstream knowledge-graph integration, comparative media analysis, and cultivation research. [Schema](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/src/culturemech/schema/culturemech.yaml) · [Curation guide](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/docs/CONTRIBUTING.md).

## Example: A Tracked Recipe

The repository's [LB medium record](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/data/normalized_yaml/bacterial/lb_medium.yaml) has the stable identifier `CultureMech:008037` and preserves its TogoMedium/NBRC source. Its sodium-chloride ingredient illustrates the actual nested record format:

```yaml
preferred_term: NaCl
concentration:
  value: '5'
  unit: G_PER_L
source: NBRC Medium 275
term:
  id: CHEBI:26710
  label: sodium chloride
```

This is an ingredient excerpt; the complete recipe also contains other ingredients, medium classification, source details, and history.

## Getting Started

Development and CI use **Python 3.13**, `uv`, and `just`. The current checkout workflow is:

```bash
git clone https://github.com/CultureBotAI/CultureMech.git
cd CultureMech
uv sync --frozen --extra dev
just validate-schema data/normalized_yaml/bacterial/lb_medium.yaml
just test-fast
```

To generate local outputs:

```bash
just build-browser
just gen-pages
just gen-media-pages
just serve-browser
```

For one recipe, use `just gen-page data/normalized_yaml/bacterial/lb_medium.yaml`; the result is written under `pages/single/`. See the [current quick start](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/docs/QUICK_START.md) for the full workflow.

## Repository & Documentation

- **[Repository](https://github.com/CultureBotAI/CultureMech)** and **[published site](https://culturebotai.github.io/CultureMech/)**
- **[Recipe identifier lifecycle](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/docs/RECIPE_ID_LIFECYCLE.md)**
- **[Citation metadata](https://github.com/CultureBotAI/CultureMech/blob/13c710defa9eddf17dab531f40b915e449f68663/CITATION.cff)**
- **Licensing policy:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for data; [BSD-3-Clause](https://opensource.org/license/bsd-3-clause) for code. Redistributed source material retains its applicable terms.

---

## Related Tools

- **[X-Mech Suite overview](/mechs/)** - All sixteen Mechs, their shared vocabulary and cross-references, and the culturebotai-claw orchestrator
- **[HabitatMech](https://culturebotai.github.io/HabitatMech/)** - Habitats harmonized from GOLD, BacDive, PREGO and Madin et al. into ontology-grounded records
- **[CommunityMech](/communitymech/)** - Microbial community interaction modeling
- **[TaxonMech](https://culturebotai.github.io/TaxonMech/)** - Microbial taxa and strains grounded in NCBI Taxonomy, harmonized with GTDB, LPSN and BacDive
- **[TraitMech](https://culturebotai.github.io/TraitMech/)** - Autonomous knowledge factory for microbial ecophysiological traits
- **[PathwayMech](https://culturebotai.github.io/PathwayMech/)** - Microbial pathway mechanisms with participants, reactions, causal edges, and reference-backed evidence
- **[CellStructureMech](https://culturebotai.github.io/CellStructureMech/)** - Microbial cell structures, between the trait and protein layers
- **[ProteinTraitsMech](https://culturebotai.github.io/proteintraitsmech/)** - Protein sequence, structure, and function traits
- **[DUFMech](https://culturebotai.github.io/DUFMech/)** - Domains and protein families of unknown function, with evidence gathering and triage worklists
- **[CofactorMech](https://culturebotai.github.io/CofactorMech/)** - Microbial enzyme cofactors, coenzymes, prosthetic groups and catalytic metal ions grounded in ChEBI
- **[NaturalProductMech](https://culturebotai.github.io/NaturalProductMech/)** - Natural product structures with their producer organisms and gene clusters
- **[AntibioticMech](https://culturebotai.github.io/AntibioticMech/)** - Antimicrobial structures harmonizing ChEBI and CARD/ARO
- **[CMMMech](https://culturebotai.github.io/CMMMech/)** - Evidence-backed microbial extraction, transformation and recovery of critical materials
- **[AssayMech](https://culturebotai.github.io/AssayMech/)** - Microbiological diagnostic and operational analytical assays grounded in METPO
- **[AIMech](https://culturebotai.github.io/AIMech/)** - AIO-grounded AI concepts with maintained evidence and explicit ontology mappings
- **[MediaIngredientMech](/mediaingredientmech/)** - LLM-assisted ingredient ontology mapping
- **[MicroMediaParam](/resources/#micromediaparam)** - Chemical compound standardization and ChEBI mapping
- **[kg-microbe](/kg-microbe/)** - Central knowledge graph for microbial cultivation

---

## Research Impact

CultureMech is part of the [KG-Microbe knowledge graph](/kg-microbe/) ecosystem developed at Lawrence Berkeley National Laboratory. It supports:

- Data-driven cultivation optimization
- AI-powered growth prediction
- Systematic analysis of microbial growth requirements
- Evidence-based media design for novel organisms

**Citation**: See the [KG-Microbe publication](https://doi.org/10.1093/gigascience/giag077) in *GigaScience* for details on the broader knowledge graph ecosystem.

---

## Contact & Collaboration

For questions about CultureMech or collaboration opportunities:

- **Principal Investigator**: [Dr. Marcin P. Joachimiak](/marcin-joachimiak/)
- **Email**: [mjoachimiak@lbl.gov](mailto:mjoachimiak@lbl.gov)
- **Organization**: [CultureBotAI](https://github.com/CultureBotAI)
- **Laboratory**: Environmental Genomics and Systems Biology Division, Lawrence Berkeley National Laboratory

---

## Bibliography

1. Santangelo BE, Hegde H, Caufield JH, Reese J, Kliegr T, Hunter LE, Lozupone CA, Mungall CJ, **Joachimiak MP**. KG-Microbe — Building Modular and Scalable Knowledge Graphs for Microbiome and Microbial Sciences. *GigaScience*. 2026;giag077. [doi:10.1093/gigascience/giag077](https://doi.org/10.1093/gigascience/giag077)
2. Máša P, Kliegr T, **Joachimiak MP**. Explainable rule-based prediction of cultivation media for microbes. *Computational and Structural Biotechnology Journal*. 2025;27:5194–5206. [doi:10.1016/j.csbj.2025.10.014](https://doi.org/10.1016/j.csbj.2025.10.014) · [free full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12670597/)
3. METPO: Microbial Ecophysiological Trait and Phenotype Ontology. [BioPortal](https://bioportal.bioontology.org/ontologies/METPO) · [GitHub](https://github.com/berkeleybop/metpo)
{: .bibliography}

[Full publication list →](/publications/#bibliography)
