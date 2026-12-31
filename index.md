---
layout: home
title: "CultureBotAI — KG-Microbe by Dr. Marcin P. Joachimiak | AI for Microbial Cultivation"
description: "CultureBotAI develops KG-Microbe, a modular microbiology knowledge graph led by Dr. Marcin P. Joachimiak (LBNL), with AI/ML for growth preference prediction and culture optimization."
---

# CultureBotAI — KG-Microbe Knowledge Graph for AI-Driven Microbial Cultivation 🦠

**CultureBotAI is a research initiative at Lawrence Berkeley National Laboratory in Berkeley, California, developing AI-driven tools and knowledge graphs for microbial cultivation and computational biology.**

Led by [Dr. Marcin P. Joachimiak](https://biosciences.lbl.gov/profiles/marcin-p-joachimiak/), CultureBotAI focuses on the [KG-Microbe knowledge graph](https://github.com/Knowledge-Graph-Hub/kg-microbe) and AI-powered solutions for microbial research, cultivation, and analysis.

## About Us

CultureBotAI is affiliated with Lawrence Berkeley National Laboratory and develops AI-powered solutions for microbial research, cultivation, and analysis. We create intelligent tools that enhance laboratory workflows, optimize culture conditions, and accelerate microbiological discoveries.

**Principal Investigator:** [Dr. Marcin P. Joachimiak](https://biosciences.lbl.gov/profiles/marcin-p-joachimiak/) ([BBOP](https://berkeleybop.github.io/people/marcin-joachimiak/))
**Laboratory:** [Environmental Genomics and Systems Biology Division](https://biosciences.lbl.gov/egsb/), Lawrence Berkeley National Laboratory
**Location:** Berkeley, California, USA

## Our Focus

Our primary research areas include:
- **Cultivation of isolated and novel organisms**
- **Culture optimization** through data-driven approaches  
- **Growth preference prediction** using machine learning and AI methods

## Key Resources

### 🧬 [KG-Microbe Knowledge Graph](https://github.com/Knowledge-Graph-Hub/kg-microbe)
The comprehensive modular knowledge graph that powers CultureBotAI, developed by Dr. Marcin P. Joachimiak. This resource integrates diverse microbial data to enable AI-driven insights.

### 📄 [KG-Microbe Publication](https://doi.org/10.1093/gigascience/giag077)
Read our peer-reviewed *GigaScience* paper by Dr. Marcin P. Joachimiak detailing the development and applications of the KG-Microbe knowledge graph.

### 🤖 [Autonomous Knowledge Factories — X-Mech Suite](/mechs/)
Browse [20 public projects](/mechs/#projects), open a [record tree](/mechs/trees/) or compare [website features](/mechs/#website-features). All 20 public CLAW members appear in the directory. Alongside the 17 census catalogues, readers can explore [open research questions](https://culturebotai.github.io/GapMech/), [process scale-up](https://culturebotai.github.io/ScaleupMech/) and [graph edge occurrences](https://culturebotai.github.io/EdgeMech/).

The [X-Mech directory](/mechs/) includes seventeen corpus projects that curate ontology-grounded records ([HabitatMech](https://culturebotai.github.io/HabitatMech/), [CommunityMech](/communitymech/), [TaxonMech](https://culturebotai.github.io/TaxonMech/), [TraitMech](https://culturebotai.github.io/TraitMech/), [PathwayMech](https://culturebotai.github.io/PathwayMech/), [CellStructureMech](https://culturebotai.github.io/CellStructureMech/), [ProteinTraitsMech](https://culturebotai.github.io/proteintraitsmech/), [RNATraitsMech](https://culturebotai.github.io/RNATraitsMech/), [DUFMech](https://culturebotai.github.io/DUFMech/), [CofactorMech](https://culturebotai.github.io/CofactorMech/), [NaturalProductMech](https://culturebotai.github.io/NaturalProductMech/), [AntibioticMech](https://culturebotai.github.io/AntibioticMech/), [CMMMech](https://culturebotai.github.io/CMMMech/), [AssayMech](https://culturebotai.github.io/AssayMech/), [MediaIngredientMech](/mediaingredientmech/), [CultureMech](/culturemech/), [AIMech](https://culturebotai.github.io/AIMech/)). The microbial projects span taxon identity, habitats, pathways, protein domains, cofactors, assays and culture media. AIMech extends the curation workflow to artificial intelligence concepts.

The December 31, 2026 (UTC) refresh includes 6,325 canonical media, 2,956 curated ingredients, 512 communities, 1,162 ecophysiological traits, 330 pathways, 1,022 cell structures, 429,421 protein traits, seven proposed RNA traits, 8,296 DUF seed families, 125 cofactor records, 3,136 natural product structures, 3,125 antimicrobial structures, 3,220 habitats, 626,048 taxon records, 713 critical-material records, 12 assay records and 1,932 AI concept records. Shared validation, review and coordination tooling comes from [culturebotai-claw](https://github.com/CultureBotAI/culturebotai-claw). See [newly admitted Mechs](/mechs/#recently-onboarded-mechs), [new records](/mechs/#recent-additions) and [edits to existing records](/mechs/#updated-records).

### 🧠 [MicroGrowAgents](/microgrowagents/)
Multi-agent AI system for microbial cultivation and growth media design across 864,363 validated species — [GitHub repository](https://github.com/CultureBotAI/MicroGrowAgents) *(private repository — public release planned)* · [bioRxiv preprint](https://doi.org/10.64898/2026.06.04.729985)

### 🧮 [KOGUT Transformer](/resources/#kogut-transformer)
Relational graph transformer for link prediction over kg-microbe, trained for growth media prediction on 1.3M nodes and 3.0M edges. Registered as [DOE CODE 175162](https://www.osti.gov/doecode/biblio/175162); no public repository yet.

### 📐 [Explainable Media Prediction](https://doi.org/10.1016/j.csbj.2025.10.014)
Human-readable rules that predict cultivation media from microbial traits — the interpretable counterpart to our neural models, published in *Computational and Structural Biotechnology Journal*. The [RuleML/GOBLIN lecture](https://youtu.be/p_WiR-5E9x0) reports accuracy comparable to state-of-the-art, illustrated by a rule of the form *if β-galactosidase activity and isolated from a marine environment, then 87% likely to grow on Marine Broth*.

### 📊 [METPO Ontology](https://github.com/berkeleybop/metpo)
The Microbial Ecophysiological Trait and Phenotype Ontology, used to standardize growth preference data and to drive text extraction in kg-microbe. Also on [BioPortal](https://bioportal.bioontology.org/ontologies/METPO).

## How Our Tools Work Together

CultureBotAI's projects form an integrated ecosystem built on the [kg-microbe knowledge graph](https://github.com/Knowledge-Graph-Hub/kg-microbe):

- **Autonomous knowledge factories** ([X-Mech suite](/mechs/)) transform unstructured cultivation data into standardized knowledge graphs
- **Data processing pipelines** prepare chemical, genomic, and literature data
- **AI agent systems** combine multiple data sources for intelligent predictions
- **Prediction models** range from interpretable rule mining to graph transformers ([KOGUT](/resources/#kogut-transformer))
- **Specialized applications** target specific research domains (PFAS biodegradation, lanthanide bioprocessing)
- **Web services** provide API access to prediction models

[Explore the complete project ecosystem →](/resources/#-project-ecosystem--workflows)

---

## Frequently Asked Questions

### What is CultureBotAI?
CultureBotAI is a research initiative at Lawrence Berkeley National Laboratory in Berkeley, California, that develops AI-driven tools and knowledge graphs for microbial cultivation and computational biology.

### Who leads CultureBotAI?
CultureBotAI is led by Dr. Marcin P. Joachimiak, a staff researcher specializing in microbiology, knowledge graph development, and computational biology at Lawrence Berkeley National Laboratory.

### What does CultureBotAI work on?
CultureBotAI focuses on three main areas: (1) cultivation of isolated and novel organisms, (2) culture optimization through data-driven approaches, and (3) growth preference prediction using machine learning and AI methods.

### Where is CultureBotAI based?
CultureBotAI is based at Lawrence Berkeley National Laboratory in Berkeley, California, within the Environmental Genomics and Systems Biology Division.

### What is KG-Microbe?
KG-Microbe is a comprehensive modular knowledge graph developed by Dr. Marcin P. Joachimiak that integrates diverse microbial data sources to enable AI-driven insights for growth prediction and culture optimization.

### How can I access KG-Microbe?
KG-Microbe is available on GitHub at https://github.com/Knowledge-Graph-Hub/kg-microbe under the BSD-3-Clause license. The publication is available in GigaScience at https://doi.org/10.1093/gigascience/giag077

---

## Quick Links

- 🔬 [Research Areas](/research) - Detailed overview of our research focus
- 🤖 [X-Mech directory](/mechs/) - Browse project sites, corpus catalogues and shared infrastructure
- 🧠 [MicroGrowAgents](/microgrowagents/) - Multi-agent AI for media design
- 📚 [Resources](/resources) - Tools, databases, and knowledge graphs
- 📄 [Publications](/publications) - Papers, preprints, and presentations
- 👥 [About](/about) - Team information and lab details
- 🔗 [GitHub Organization](https://github.com/CultureBotAI) - Browse our repositories


---

## Bibliography

1. Santangelo BE, Hegde H, Caufield JH, Reese J, Kliegr T, Hunter LE, Lozupone CA, Mungall CJ, **Joachimiak MP**. KG-Microbe — Building Modular and Scalable Knowledge Graphs for Microbiome and Microbial Sciences. *GigaScience*. 2026;giag077. [doi:10.1093/gigascience/giag077](https://doi.org/10.1093/gigascience/giag077)
2. Máša P, Kliegr T, **Joachimiak MP**. Explainable rule-based prediction of cultivation media for microbes. *Computational and Structural Biotechnology Journal*. 2025;27:5194–5206. [doi:10.1016/j.csbj.2025.10.014](https://doi.org/10.1016/j.csbj.2025.10.014) · [free full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12670597/)
3. Naseem S, Miller MA, Martinez-Gomez NC, Sun N, **Joachimiak MP**. MicroGrowAgents: An Agentic AI System for Microbial Cultivation Engineering. *bioRxiv*. 2026. [doi:10.64898/2026.06.04.729985](https://doi.org/10.64898/2026.06.04.729985)
4. **Joachimiak MP**. Knowledge Oriented Graph Unified Transformer (KOGUT) v0.1 [software]. DOE CODE; 2025. [doi:10.11578/dc.20260210.3](https://doi.org/10.11578/dc.20260210.3) · [DOE CODE 175162](https://www.osti.gov/doecode/biblio/175162)
5. **Joachimiak MP**. "RuleML/GOBLIN COST Action Lecture on Data Science: Teaching AI to Teach Humans About Microbiology" [talk]. RuleML / COST GOBLIN Action Seminar; 2026. [Recording](https://youtu.be/p_WiR-5E9x0)
{: .bibliography}

[Full publication list →](/publications/#bibliography)

---

*Cultivating the future of microbial research, one algorithm at a time.*
