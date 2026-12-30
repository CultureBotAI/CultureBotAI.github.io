"""Build shared-term graph indexes (assets/fleet/edges) and subsets_summary.json.

Full-census heatmap record lists are written separately by build_cells.py.

Run from the site root: `python3 scripts/fleet/build_subsets.py`. Reads the Mech
checkouts through scripts/fleet/roots.py (set MECHS_ROOT to relocate them); writes derived data under _fleet/data and assets/fleet. See
_fleet/README.md for the whole pipeline.
"""
import os
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(REPO, "_fleet", "data")
import collections
import aggregate_only
import glob
import itertools
import json
import re
import urllib.parse

from participation import REGISTRIES
from roots import CITATION, ORDER, mech_root, record_documents, record_paths, revision, unchanged

OUT=os.path.join(REPO,"assets","fleet")
GH="https://github.com/CultureBotAI/"; SITE="https://culturebotai.github.io/"
# These are the census destinations, independent of which projects have
# browsers. For the six GitHub routes, cite the exact file that was counted
# even when a newer page is available (including AIMech and CMMMech).
SITE_BASE={
 # One committed page per record, pages/<class>/<slug>.html mirroring
 # data/natural_products/<class>/<slug>.yaml, served by the branch build (#149).
 "NaturalProductMech": SITE+"NaturalProductMech/pages/",
 "HabitatMech": SITE+"HabitatMech/pages/habitats/",
 "CommunityMech": SITE+"CommunityMech/communities/",
 "TraitMech": SITE+"TraitMech/pages/traits/",
 "CellStructureMech": SITE+"CellStructureMech/pages/structures/",
 "ProteinTraitsMech": SITE+"proteintraitsmech/browse.html#record=",
 "AntibioticMech": SITE+"AntibioticMech/pages/",
 "MediaIngredientMech": GH+"MediaIngredientMech/blob/{revision}/data/ingredients/",
 "CultureMech": GH+"CultureMech/blob/{revision}/data/merge_yaml/merged/",
 # Every taxon renders at taxon.html?id=<identifier>; the files under
 # pages/taxa/ are redirects kept for old URLs.
 "TaxonMech": SITE+"TaxonMech/pages/taxon.html?id=",
 "PathwayMech": SITE+"PathwayMech/pages/records/",
 # DUF's seed records identify Pfam families; this is the family browser,
 # while the card and audit link the exact DUF worklist snapshot.
 "DUFMech": SITE+"DUFMech/families/",
 "CMMMech": GH+"CMMMech/blob/{revision}/data/records/",
 "AIMech": GH+"AIMech/blob/{revision}/data/",
 "CofactorMech": GH+"CofactorMech/blob/{revision}/data/cofactors/",
 "AssayMech": GH+"AssayMech/blob/{revision}/data/assays/",
 "RNATraitsMech": SITE+"RNATraitsMech/records/records/",
 **{m: GH+m+"/blob/{revision}/" for m in ORDER if m in REGISTRIES},
}
BLOB_MECHS = frozenset(name for name, base in SITE_BASE.items() if base.startswith(GH))


def record_base(name, pin):
    base = SITE_BASE[name]
    if name not in BLOB_MECHS:
        return base
    if not re.fullmatch(r"[0-9a-f]{40}", pin or "") or "/blob/{revision}/" not in base:
        raise ValueError(f"{name}: a clean source pin is required for GitHub record links")
    return base.format(revision=pin)

# Filled by prepare(). mech_root() touches the filesystem and exits on a
# missing checkout, so resolving these at import made the module unimportable
# and its prefix list unreadable without a scan (#97).
MECHS={}
PREF=["CHEBI","NCBITaxon","GO","ENVO","METPO","ARO","UniProt","InterPro","Pfam","PATO","UBERON","FOODON","KEGG","CAS","RHEA","PDB","BTO","GTDB","MIBiG","NPAtlas","SO","DOI"]
# Spellings of a column's registry, folded as prefix_census.norm folds them, so a
# kegg.compound: record shares KEGG terms with a KEGG: one (#84).
NORM={"mibig":"MIBiG","MIBIG":"MIBiG","GENERIC":"RHEA","POLYMER":"RHEA","npatlas":"NPAtlas","UniProtKB":"UniProt","PFAM":"Pfam","IPR":"InterPro","cas":"CAS","doi":"DOI","MeSH":"MESH","KEGG_REACTION":"KEGG","kegg.compound":"KEGG","kegg.drug":"KEGG","RCSB_PDB":"PDB","ChEBI":"CHEBI","SwissProt":"UniProt","swissprot":"UniProt","Swissprot":"UniProt","UNIPROT":"UniProt","TAXON":"NCBITaxon","PDBe":"PDB","pdbe":"PDB","interpro":"InterPro","KEGG_PATHWAY":"KEGG","kegg.module":"KEGG","kegg.glycan":"KEGG","gtdb.genome":"GTDB","pdb.ligand":"PDB","pdb-ccd":"PDB","RHEA-COMP":"RHEA","CAS-RN":"CAS","uniprot.location":"UniProt","uniprot.ptm":"UniProt","UniProtKB-KW":"UniProt","Swiss":"UniProt"}
# Some folded namespaces keep their own term key while counting toward their
# column's cells and the edge's vocabulary breakdown (#271, #279). Rhea compound
# ids share values with Rhea reaction ids (966 of 2,243 at the #120 pins), so
# RHEA-COMP:9671, a compound, must never be taken for RHEA:9671, a reaction. PDB
# ligand codes cannot collide with 4-character entry ids, but they name a
# different kind of thing, so they keep a key of their own too and an overlap
# never shows a ligand as an entry.
TERM_SPACE={"RHEA-COMP":"RHEA-COMP","GENERIC":"RHEA-COMP","POLYMER":"RHEA-COMP","pdb.ligand":"PDB-CCD","pdb-ccd":"PDB-CCD"}
# _fleet/fleet_fragment.html repeats this map as TERM_COLUMN for its term filter (#284).
COLUMN_OF={"RHEA-COMP":"RHEA","PDB-CCD":"PDB"}
def column(term): p=term.split(":")[0]; return COLUMN_OF.get(p,p)
rx=re.compile(r"\b(CHEBI|ChEBI|KEGG_REACTION|kegg\.compound|kegg\.drug|RCSB_PDB|gtdb\.genome|pdb\.ligand|pdb\-ccd|RHEA\-COMP|CAS\-RN|uniprot\.location|uniprot\.ptm|UniProtKB\-KW|Swiss|SwissProt|swissprot|Swissprot|UNIPROT|TAXON|PDBe|pdbe|interpro|KEGG_PATHWAY|kegg\.module|kegg\.glycan|NCBITaxon|SO|GO|ENVO|METPO|ARO|UniProtKB|UniProt|InterPro|IPR|Pfam|PFAM|PATO|UBERON|FOODON|KEGG|CAS|cas|RHEA|GENERIC|POLYMER|PDB|BTO|GTDB|mibig|MIBiG|MIBIG|npatlas|NPAtlas|DOI|doi):([A-Za-z0-9_.\-/()]+)")
NORM.update({"pfam":"Pfam", "Interpro":"InterPro", "pdb":"PDB", "swiss":"UniProt", "SWISS":"UniProt", "UnioProtKB":"UniProt"})
NORM.update({"PDBeChem":"PDB", "envo":"ENVO", "pato":"PATO", "foodon":"FOODON"})
TERM_SPACE["PDBeChem"] = "PDB-CCD"
rx=re.compile(rx.pattern.replace("CHEBI|", "pfam|Interpro|pdb|swiss|SWISS|UnioProtKB|PDBeChem|envo|pato|foodon|CHEBI|", 1))
STRICT=re.compile(r"^\s*(?:-\s*)?(?:id|identifier|term|term_id|ontology_id|curie|taxon_id|taxon|organism)\s*:\s*['\"]?(CHEBI|ChEBI|KEGG_REACTION|kegg\.compound|kegg\.drug|RCSB_PDB|gtdb\.genome|pdb\.ligand|pdb\-ccd|RHEA\-COMP|CAS\-RN|uniprot\.location|uniprot\.ptm|UniProtKB\-KW|Swiss|SwissProt|swissprot|Swissprot|UNIPROT|TAXON|PDBe|pdbe|interpro|KEGG_PATHWAY|kegg\.module|kegg\.glycan|NCBITaxon|SO|GO|ENVO|METPO|ARO|UniProtKB|UniProt|InterPro|IPR|Pfam|PFAM|PATO|UBERON|FOODON|KEGG|CAS|cas):([A-Za-z0-9_.\-]+)['\"]?\s*$")
strict=collections.defaultdict(collections.Counter)
LAB=re.compile(r"^\s*(?:-\s*)?(?:label|name|term_label|preferred_label|preferred_term|taxon_label|organism_label|ontology_label)\s*:\s*(.+?)\s*$")
AUTH={"MIBiG":["NaturalProductMech"],"NPAtlas":["NaturalProductMech"],"CHEBI":["MediaIngredientMech","AntibioticMech","CultureMech","CofactorMech"],"NCBITaxon":["TaxonMech","HabitatMech","CommunityMech","TraitMech"],"GO":["CellStructureMech","CommunityMech","TraitMech"],"METPO":["TraitMech","AssayMech"],"ARO":["AntibioticMech"],"ENVO":["HabitatMech","CommunityMech","MediaIngredientMech"],"UBERON":["HabitatMech","MediaIngredientMech","CultureMech"],"FOODON":["HabitatMech","MediaIngredientMech","CultureMech"],"UniProt":["CellStructureMech","TraitMech"],"InterPro":["TraitMech"],"Pfam":["DUFMech","CellStructureMech"],"KEGG":["CultureMech"],"PATO":["TraitMech"],"CAS":["MediaIngredientMech"],"DOI":[]}
# Fields whose values are prose. A note that rejects a term, a change log naming
# the grounding it replaced, a definition citing a neighbouring concept or a
# quoted source snippet mentions an identifier without the record citing it, so
# overlap terms skip these (#254). An inventory of every record at the 2026-09-28
# refresh's pins found these keys holding identifiers in running text; `prompt`
# was added after review (#327).
# `evidence` is not one: in most Mechs it is a list of structured references,
# whose own notes and snippets are skipped by name. curation_history is skipped
# whole, as the history of a record rather than what it cites. Structured
# fields, including definition_source and reference lists, are read wherever
# they sit. The heatmap cells keep counting every mention, as the census they
# explain does. `prompt` is the shared Discussion slot beside `discussed` and
# `rationale`; NaturalProductMech's prompts say which taxon it declines (#327).
PROSE=("notes","note","changes","description","definition","rationale","explanation",
       "discussed","prompt","text","reference_text","synonym_text","snippet","data_source",
       "curation_history")
_PROSE_KEY=re.compile(r"^( *)(- +)?(?:"+"|".join(PROSE)+r"|[A-Za-z_][\w.-]*_notes?)[ \t]*:(?=[ \t]|$)(.*)$",re.M)
_BLOCK_START=("","|",">","|-",">-","|+",">+")
def is_prose(key): return key in PROSE or key.endswith(("_note","_notes"))
def prose_spans(txt):
    """Where the values of prose fields sit in the record text, as (start, end).

    A prose field's value is the rest of its key line and every following line
    indented deeper than the key, or, for a block sequence written at the key's
    own indentation, the '- ' items there. Reads YAML's layout rather than parsing
    it, and walks only the lines inside prose fields, so a million records stay a
    fast scan.
    """
    spans=[]; keep=0; n=len(txt)
    for m in _PROSE_KEY.finditer(txt):
        if m.start()<keep: continue  # a prose key nested inside a skipped block
        col=len(m.group(1))+len(m.group(2) or ""); rest=m.group(3).strip()
        empty=rest in _BLOCK_START or rest.startswith("#")
        pos=m.end()
        while pos<n:
            nxt=txt.find("\n",pos+1); nxt=n if nxt<0 else nxt
            line=txt[pos+1:nxt]; stripped=line.lstrip(" "); ind=len(line)-len(stripped)
            if stripped and not (ind>col or (empty and ind==col and stripped.startswith("- "))): break
            pos=nxt
        spans.append((m.start(3),pos)); keep=pos
    return spans
JSON_PROSE=set(PROSE)|{"claim","basis","reason","summary","limitations","interpretation","title"}
def _strip_json_prose(obj):
    if isinstance(obj,dict):
        return {k:"" if is_prose(k) or k in JSON_PROSE else _strip_json_prose(v) for k,v in obj.items()}
    if isinstance(obj,list): return [_strip_json_prose(x) for x in obj]
    return obj
def structured_text(txt):
    """The record text without the values of prose fields."""
    if txt.lstrip().startswith("{"):
        try: return json.dumps(_strip_json_prose(json.loads(txt)),ensure_ascii=False)
        except ValueError: pass
    out=[]; keep=0
    for a,b in prose_spans(txt): out.append(txt[keep:a]); keep=b
    out.append(txt[keep:])
    return "".join(out)
# MediaIngredientMech records a CAS Registry Number as a bare `cas_rn: 64-19-7`,
# which the identifier pattern cannot see; its only prefixed copy sits in the
# curation history. Read the structured field as CAS:<number> for overlap terms,
# so skipping prose does not drop the CAS identities it shares (#328). Cells
# still count only prefixed mentions, as the census does.
CAS_FIELD=re.compile(r"^[ \t]*(?:-[ \t]+)?cas_rn[ \t]*:[ \t]*['\"]?(\d{2,7}-\d{2}-\d)['\"]?[ \t]*$",re.M)
def mentions_and_citations(txt):
    """Every identifier the record mentions, and those it cites outside prose
    fields (#254)."""
    structured=structured_text(txt)
    return terms_in(txt), terms_in(structured)|{"CAS:"+n for n in CAS_FIELD.findall(structured)}
def terms_in(txt):
    """Identifiers in the overlap prefixes, in their term space: 'CHEBI:15377'."""
    found=set()
    for raw,i in rx.findall(txt):
        p=NORM.get(raw,raw)
        # Ignore material IDs such as UM1987-12-SO:AlH.
        if p=="SO" and not re.fullmatch(r"[0-9]{7}", i): continue
        if p in PREF: found.add(TERM_SPACE.get(raw,p)+":"+i)
    return found
STRICT_PREFIX_RX=re.compile(r"^(CHEBI|ChEBI|KEGG_REACTION|kegg\.compound|kegg\.drug|RCSB_PDB|gtdb\.genome|pdb\.ligand|pdb\-ccd|RHEA\-COMP|CAS\-RN|uniprot\.location|uniprot\.ptm|UniProtKB\-KW|Swiss|SwissProt|swissprot|Swissprot|UNIPROT|TAXON|PDBe|pdbe|interpro|KEGG_PATHWAY|kegg\.module|kegg\.glycan|NCBITaxon|SO|GO|ENVO|METPO|ARO|UniProtKB|UniProt|InterPro|IPR|Pfam|PFAM|PATO|UBERON|FOODON|KEGG|CAS|cas):([A-Za-z0-9_.\-]+)$")
JSON_ID_KEYS=("id","identifier","term","term_id","ontology_id","curie","taxon_id","taxon","organism","chemical_id")
JSON_LAB_KEYS=("label","name","term_label","term_name","preferred_label","preferred_term","taxon_label","organism_label","ontology_label")
def _json_strict_votes(obj, m=None, votes=None):
    if isinstance(obj,dict):
        lab=next((obj[k].strip() for k in JSON_LAB_KEYS if isinstance(obj.get(k),str) and obj[k].strip()),None)
        if lab and not lab.startswith("http") and "#" not in lab:
            for k in JSON_ID_KEYS:
                val=obj.get(k)
                if isinstance(val,str):
                    ms=STRICT_PREFIX_RX.match(val.strip())
                    if ms:
                        raw,i=ms.group(1),ms.group(2)
                        p=NORM.get(raw,raw)
                        t=TERM_SPACE.get(raw,p)+":"+i
                        if not aggregate_only.public_text(lab):
                            continue
                        strict[t][lab]+=1
                        if votes is not None and m in AUTH.get(p,[]):
                            votes[t][lab]+=1
        for v in obj.values(): _json_strict_votes(v, m, votes)
    elif isinstance(obj,list):
        for x in obj: _json_strict_votes(x, m, votes)
def unq(v):
    v=v.strip()
    while len(v)>=2 and v[0]==v[-1] and v[0] in "'\"": v=v[1:-1].strip()
    return v.replace("''","'")
# HabitatMech publishes one page per record; the slug is matched against these.
# Also filled by prepare(), for the same reason as MECHS.
hab_pages=set()
hab_by_suffix=collections.defaultdict(list)
hab_collisions=[]


def prepare(revisions=None):
    """Resolve the checkouts and index HabitatMech's pages.

    Everything here reads the filesystem, which is why it is not at import.
    """
    if revisions is None:
        revisions = {name: revision(name) for name in ORDER if name in BLOB_MECHS}
    MECHS.update({name: dict(root=mech_root(name), base=record_base(name, revisions.get(name)))
                  for name in ORDER})
    if "TraitMech" in ORDER:
        aggregate_only.prepare(MECHS["TraitMech"]["root"], record_documents("TraitMech"), record_identity)
    hab_pages.update(os.path.basename(f)[:-5]
                     for f in glob.glob(os.path.join(mech_root("HabitatMech"),"pages","habitats","*.html")))
    if not hab_pages:
        raise SystemExit("HabitatMech: no pages under pages/habitats; record links would silently be dropped")
    for n in hab_pages:
        parts=n.split("-")
        for k in range(1,len(parts)): hab_by_suffix["-".join(parts[k:])].append(n)
def simple_slug(text):
    return re.sub(r"-+","-",re.sub(r"[^a-z0-9]+","-",text.lower())).strip("-")
def slug_for(m, f, doc_id, doc_label=""):
    root=MECHS[m]["root"]; rel=os.path.relpath(f, root)
    if m=="HabitatMech":
        if not doc_id: return None
        flat=simple_slug(doc_id)
        cands=[n for n in hab_by_suffix.get(flat,[]) if n.endswith("-"+flat) or n==flat]
        if len(cands)==1: return urllib.parse.quote(cands[0]+".html")
        exact=simple_slug(doc_label)+"-"+flat
        if exact in hab_pages: return urllib.parse.quote(exact+".html")
        pref=[n for n in cands if n.startswith(simple_slug(doc_label)[:24])]
        if len(pref)==1: return urllib.parse.quote(pref[0]+".html")
        hab_collisions.append((doc_id,doc_label,cands)); return None
    if m=="CommunityMech":
        # The census also counts four data/isolates records, but the site
        # publishes pages only for kb/communities, so an isolate gets no link
        # rather than one that returns 404 (#139).
        if not rel.startswith("kb/communities/"): return None
        return urllib.parse.quote(os.path.basename(rel)[:-5]+".html")
    if m=="RNATraitsMech": return urllib.parse.quote(os.path.basename(rel)[:-5]+".html")
    if m in REGISTRIES: return urllib.parse.quote(rel)
    if m=="TraitMech": return urllib.parse.quote(rel[len("data/traits/"):-5]+".html")
    if m=="CellStructureMech": return urllib.parse.quote(rel[len("data/structures/"):-5]+".html")
    if m=="AntibioticMech": return urllib.parse.quote(rel[len("data/antibiotics/"):-5]+".html")
    if m=="ProteinTraitsMech": return urllib.parse.quote(doc_id or "", safe="")
    if m=="MediaIngredientMech": return urllib.parse.quote(rel[len("data/ingredients/"):])
    if m=="NaturalProductMech": return urllib.parse.quote(rel[len("data/natural_products/"):-5]+".html")
    if m=="CultureMech": return urllib.parse.quote(rel[len("data/merge_yaml/merged/"):])
    if m=="CMMMech": return urllib.parse.quote(rel[len("data/records/"):])
    if m=="AIMech": return urllib.parse.quote(rel[len("data/"):])
    if m=="CofactorMech": return urllib.parse.quote(rel[len("data/cofactors/"):])
    if m=="AssayMech": return urllib.parse.quote(rel[len("data/assays/"):])
    if m=="TaxonMech": return urllib.parse.quote(doc_id, safe="") if doc_id else None
    if m=="PathwayMech": return urllib.parse.quote(doc_id.replace(":", "_").replace("/", "_")+".html") if doc_id else None
    if m=="DUFMech": return doc_id.removeprefix("Pfam:")+".html" if re.fullmatch(r"Pfam:PF\d{5}",doc_id) else None
    return None
def record_identity(path, text, mech=None):
    """Read the stable record id and full folded display label used by links."""
    if text.lstrip().startswith("{"):
        try:
            doc=json.loads(text)
            if isinstance(doc,dict):
                doc_id=str(doc.get("identifier") or doc.get("id") or "").strip()
                raw_label=next((doc[k] for k in ("label","preferred_term","display_name","title","name") if isinstance(doc.get(k),str) and doc.get(k).strip()),None)
                label=" ".join(raw_label.split()) if raw_label else os.path.basename(path)[:-5]
                return doc_id, label, bool(raw_label)
        except ValueError:
            pass
    head=text if mech=="AIMech" else text[:4000]
    mid=re.search(r"^(?:identifier|id)\s*:\s*(\S+)",head,flags=re.M)
    doc_id=mid.group(1).strip("'\"") if mid else ""
    ml=re.search(r"^(?:label|preferred_term|display_name|title|name)\s*:\s*(.+(?:\n[ \t]+(?![\w-]+\s*:)(?!-\s)\S.*)*)$",head,flags=re.M)
    label=unq(" ".join(part.strip() for part in ml.group(1).split("\n"))) if ml else os.path.basename(path)[:-5]
    if mech=="AIMech":
        # Imported and maintained concepts can share a name and filename.
        # Retain the namespace in their display labels as well as their links.
        if not re.fullmatch(r"(?:AIO|AIMech):[A-Za-z0-9]+",doc_id) or not ml:
            raise ValueError(f"AIMech: missing native concept identity in {path}")
        label += " · " + doc_id
    return doc_id, label, bool(ml)


def scan(m, keep=None, cap_cell=300, keep_prefixes=()):
    """Return per-mech index: term -> [(slug,label)], prefix -> (count, first refs), term labels votes."""
    cfg=MECHS[m]; root=cfg["root"]; terms=collections.defaultdict(list); cells=collections.defaultdict(lambda:[0,[]]); votes=collections.defaultdict(collections.Counter); own={}; nfiles=0; nolink=0
    for f,txt in record_documents(m):
        nfiles+=1
        if aggregate_only.counts_only(m, txt):
            continue
        doc_id,doc_label,has_label=record_identity(f,txt,m)
        aggregate_only.check_public_text(doc_label)
        # A TaxonMech record's own label names the taxon it is keyed by (#163).
        if m=="TaxonMech" and doc_id and has_label: own[doc_id]=doc_label
        slug=slug_for(m,f,doc_id,doc_label)
        if slug is None: nolink+=1; continue
        aggregate_only.check_public_text(cfg["base"] + slug)
        assert re.fullmatch(r"[A-Za-z0-9_.~%\-/]+",slug), (m,slug)
        # Cells count every mention, like the census; overlap terms only what the
        # record cites outside prose fields (#254).
        found,cited=mentions_and_citations(txt)
        if keep is not None: found_terms={t for t in cited if t in keep or column(t) in keep_prefixes}
        else: found_terms=cited
        for t in found_terms: terms[t].append((slug,doc_label))
        for p in {column(t) for t in found}:
            c=cells[p]; c[0]+=1
            if len(c[1])<cap_cell: c[1].append((slug,doc_label))
        # label votes: strict structural form from every Mech, relaxed form from authoritative Mechs
        parsed_json=False
        if txt.lstrip().startswith("{"):
            try:
                _json_strict_votes(json.loads(txt), m, votes)
                parsed_json=True
            except ValueError: pass
        if not parsed_json:
            lines=txt.split("\n")
            for j,l in enumerate(lines):
                ms=STRICT.match(l)
                if ms:
                    raw,i=ms.group(1),ms.group(2); t=TERM_SPACE.get(raw,NORM.get(raw,raw))+":"+i
                    for k in (j+1,j+2):
                        if k<len(lines):
                            ml2=LAB.match(lines[k])
                            if ml2:
                                v=unq(ml2.group(1))
                                if v and not v.startswith("http") and "#" not in v:
                                    if aggregate_only.public_text(v):
                                        strict[t][v]+=1
                                break
            if any(m in AUTH.get(p,[]) for p in PREF):
                for j,l in enumerate(lines):
                    for raw,i in rx.findall(l):
                        p=NORM.get(raw,raw)
                        if m not in AUTH.get(p,[]): continue
                        t=TERM_SPACE.get(raw,p)+":"+i
                        mm=re.search(re.escape(t)+r"\s*\((.+?)\)",l)
                        if mm:
                            label = mm.group(1).strip()
                            if aggregate_only.public_text(label):
                                votes[t][label]+=1
                            continue
                        for k in (j,j+1):
                            if k<len(lines):
                                ml2=LAB.match(lines[k])
                                if ml2:
                                    v=unq(ml2.group(1))
                                    if v and not v.startswith("http") and "#" not in v:
                                        if aggregate_only.public_text(v):
                                            votes[t][v]+=1
                                    break
    print(m,"files",nfiles,"unlinked",nolink,"terms",len(terms),flush=True)
    return dict(terms=terms,cells=cells,votes=votes,own=own)
def main():
    strict.clear()
    # Recorded like the census's, so a test can check both passes read the same
    # commits (#126); taken before the scans and checked after (#122).
    revisions={m: revision(m) for m in ORDER}
    prepare(revisions)
    idx={}
    # ProteinTraitsMech and TaxonMech are the two largest corpora, so each keeps
    # only terms another Mech also cites; overlaps need nothing else. The
    # proteins also keep every taxon they cite, so their overlap with TaxonMech
    # is exact rather than limited to taxa a third Mech happens to share (#87).
    LATE=("ProteinTraitsMech","TaxonMech")
    for m in ORDER:
        if m in LATE: continue
        idx[m]=scan(m)
    union=set().union(*[set(idx[m]["terms"]) for m in idx])
    idx["ProteinTraitsMech"]=scan("ProteinTraitsMech",keep=union,keep_prefixes=("NCBITaxon","GTDB"))
    union|=set(idx["ProteinTraitsMech"]["terms"])
    idx["TaxonMech"]=scan("TaxonMech",keep=union)
    for m in ORDER: unchanged(m, revisions[m])
    # labels
    labels={}
    allterms=set().union(*[set(idx[m]["terms"]) for m in ORDER])
    taxon_own=idx["TaxonMech"]["own"]
    for t in allterms:
        p=t.split(":")[0]
        # A taxon TaxonMech keys a record by takes that record's label: other Mechs
        # spell taxa variously, and a split vote otherwise left the term unnamed (#163).
        if t in taxon_own: labels[t]=taxon_own[t]; continue
        c=strict.get(t)
        if c:
            l,n=c.most_common(1)[0]
            if n/sum(c.values())>=0.6 and l.count("'")%2==0: labels[t]=l; continue
        for a in AUTH.get(p,[]):
            c=idx[a]["votes"].get(t)
            if c:
                l,n=c.most_common(1)[0]
                if n/sum(c.values())>=0.6 and l.count("'")%2==0: labels[t]=l; break
    for label in labels.values():
        aggregate_only.check_public_text(label)
    os.makedirs(f"{OUT}/edges",exist_ok=True)
    summary={"_revisions":revisions,"edges":{},"cells":{}}
    for a,b in itertools.combinations(ORDER,2):
        shared=set(idx[a]["terms"])&set(idx[b]["terms"])
        # An edge counts shared *concepts*, not shared bibliography. roots.CITATION
        # says why: every Mech cites papers, so counting those "would say only
        # that". The overlap summaries below skip them; the edge weight was the one
        # place that still counted them, because this line read
        # `!="DOI" or True` and the `or True` made it a no-op (#62).
        shared={t for t in shared if t.split(":")[0] not in CITATION}
        if not shared: continue
        rows=[]
        for t in shared:
            ra=idx[a]["terms"][t]; rb=idx[b]["terms"][t]
            rows.append({"id":t,"l":labels.get(t,""),"na":len(ra),"nb":len(rb),"a":ra[:6],"b":rb[:6]})
        rows.sort(key=lambda r:(-(min(r["na"],r["nb"])),-(r["na"]+r["nb"]),r["id"]))
        byp=collections.Counter(column(t) for t in shared)
        # Counter.most_common() breaks ties by insertion order, which here is
        # the iteration order of a set of strings and so changes with every
        # process's hash seed. Ties go by name instead, so two runs over the
        # same checkouts write the same bytes (#107).
        by=dict(sorted(byp.items(), key=lambda kv:(-kv[1], kv[0])))
        doc={"a":a,"b":b,"base":{a:MECHS[a]["base"],b:MECHS[b]["base"]},"n":len(shared),"by":by,"terms":rows}
        fn=f"{a}--{b}.json"
        with open(f"{OUT}/edges/{fn}", "w") as handle:
            json.dump(doc,handle,separators=(",",":"),ensure_ascii=False)
        ex=[r for r in rows if r["l"] and r["id"].split(":")[0] not in CITATION]
        # A TaxonMech overlap also holds higher taxa that appear only in lineages, and
        # they sort first by record count. Show taxa TaxonMech has records for (#164).
        if "TaxonMech" in (a,b): ex.sort(key=lambda r: r["id"] not in taxon_own)
        summary["edges"][f"{a}|{b}"]={"n":len(shared),"by":by,"ex":[{"id":r["id"],"label":r["l"]} for r in ex][:3]}
        print("edge",a,b,len(shared),os.path.getsize(f"{OUT}/edges/{fn}")//1024,"KB")
    for m in ORDER:
        # Sorted for the same reason: cells are keyed in the order a set of
        # prefixes happened to iterate, and that order reaches
        # subsets_summary.json and the page's embedded data (#107).
        for p,(n,refs) in sorted(idx[m]["cells"].items()):
            if p in CITATION: continue
            # Retain the overlap-index coverage metadata, but never overwrite
            # the broader heatmap assets owned by build_cells.py.
            summary["cells"][f"{m}|{p}"]=n
    with open(DATA+"/subsets_summary.json", "w") as handle:
        json.dump(summary,handle,indent=1)
    print("labels resolved",len(labels),"of",len(allterms)); print("habitat pages unresolved (no link emitted):",len(hab_collisions), hab_collisions[:3]); print("done; total size KB:", sum(os.path.getsize(f) for f in glob.glob(f"{OUT}/**/*.json",recursive=True))//1024)


if __name__ == "__main__":
    main()
