// X-Mech website refresh, 2026-12-20. Public UI selectors used by
// web_audit_20261220.cjs, including search samples from November's checks.
// Inputs are repository-hosted catalogue URLs. Outputs are browser action plans.
module.exports={

 CofactorMech:['#query','CofactorMech:biotin','biotin','', 'button[type=reset]','#category',[], 'records/5-10-methylenetetrahydrofolate/index.html'],
 AIMech:['#searchInput','AIMech:KernelPCA','Adam','#sortSelect','#resetFilters','#originSelect',['pages/map.html','pages/graph.html']],
 AntibioticMech:['#q','CHEBI:2637','rifampicin','#facet-sort','#browse-reset','#facet-class',['pages/chemical-map.html','pages/map.html','pages/sequence-map.html'],'pages/antibacterial/amikacin.html'],
 CellStructureMech:['#record-query','GO:0097589','MitoStore','#record-sort','button[type=reset]','#record-category',['pages/embedding-map.html','pages/sequence-map.html'],'pages/structures/appendage/archaeal_type_flagellum.html'],
 CMMMech:['#record-query','CHEBI:27638','Cobalt','#record-sort','button[type=reset]','#record-kind',['pages/map.html','pages/graph.html'],'pages/materials/cobalt.html'],
 CommunityMech:['#search','CommunityMech:000134','ANME-SRB Marine Methane Seep Consortium','#sort-by','#reset-all','',['text_map.html','sequence_map.html','community_umap.html'],'communities/Yogurt_TwoSpecies_Starter_Culture.html'],
 CultureMech:['#searchInput','CultureMech:000252','Halophilic medium','','.clear-filters','',['app/text_map.html','app/ingredient_umap.html','app/umap.html']],
 DUFMech:['#family-query','PF04149','Domain of unknown function (DUF397)','#family-sort','#reset-families','#seed-filter',['map.html','sequence-map.html'],'families/PF01207.html'],
 HabitatMech:['#browse-q','ENVO:03000033','marine sediment','#browse-sort','#browse-reset','#browse-grounding',['pages/text-map/'],'pages/habitats/agricultural-soil-envo-00002259.html'],
 MediaIngredientMech:['#search','UNMAPPED_0196','table salt','#sort-by','#reset-filters','#filter-status',['text_map.html','ingredient_umap.html']],
 NaturalProductMech:['#browse-query','CHEBI:338412','marneral','#facet-sort','button[type=reset]','#facet-pathway',['pages/chemical-map.html','pages/map.html','pages/sequence-map.html'],'pages/terpenoids/carotene.html'],
 PathwayMech:['#pathway-query','MetaCyc:PWY-6543','trehalose','#pathway-sort','button[type=reset]','#pathway-type',['pages/map.html','pages/sequence-map.html','pages/sequence-map.html?mode=proteins'],'pages/records/MetaCyc_PWY-6543.html'],
 ProteinTraitsMech:['#q','cd05137','homogentisate 1,2-dioxygenase','#sort','','',['map.html','map.html#proteins','map.html#sequences'],'browse.html#record=MCSA%3A1'],
 TaxonMech:['#taxon-query','NCBITaxon:2173','Methanobrevibacter smithii','#taxon-sort','#taxon-reset','#taxon-domain-filter',['pages/map.html']],
 TraitMech:['#record-query','METPO:1004002','aerobic respiration','#record-sort','#facet-clear-btn','#record-category',['pages/map.html','pages/umap.html','pages/sequence-map.html'],'pages/traits/metabolism/aerobic_respiration.html']
};
