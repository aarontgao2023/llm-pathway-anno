"""Example: annotate pathway clusters from a scRNA-seq analysis."""
from llm_pathway_anno import PathwayAnnotator

annotator = PathwayAnnotator()

# --- Simple string input ---
immune_pathways = [
    "KEGG_T_CELL_RECEPTOR_SIGNALING_PATHWAY",
    "GO:0002250 adaptive immune response",
    "REACTOME_TCR_SIGNALING",
    "GO:0045087 innate immune response",
    "HALLMARK_INTERFERON_GAMMA_RESPONSE",
    "GO:0006955 immune response",
]

result = annotator.annotate(immune_pathways, context="CD4+ T cells from tumor")
print(f"Cluster name  : {result.cluster_name}")
print(f"Theme         : {result.biological_theme}")
print(f"Confidence    : {result.confidence}")
print(f"Key pathways  : {result.key_pathways}")
print(f"Description   :\n{result.description}")

# --- Structured input with statistics ---
metabolic_pathways = [
    {"name": "KEGG_OXIDATIVE_PHOSPHORYLATION", "adjusted_p_value": 1.2e-8, "gene_count": 87},
    {"name": "REACTOME_ELECTRON_TRANSPORT_CHAIN", "adjusted_p_value": 3.4e-7, "gene_count": 65},
    {"name": "GO:0006119 oxidative phosphorylation", "adjusted_p_value": 8.1e-7, "gene_count": 54},
    {"name": "HALLMARK_OXIDATIVE_PHOSPHORYLATION", "adjusted_p_value": 2.3e-6, "gene_count": 72},
    {"name": "GO:0022900 electron transport chain", "adjusted_p_value": 5.6e-6, "gene_count": 48},
]

result2 = annotator.annotate(metabolic_pathways)
print(f"\nCluster name  : {result2.cluster_name}")
print(f"Theme         : {result2.biological_theme}")
print(f"Confidence    : {result2.confidence}")

# --- Batch annotation ---
clusters = [immune_pathways, [p["name"] for p in metabolic_pathways]]
annotations = annotator.annotate_batch(clusters)
for i, anno in enumerate(annotations):
    print(f"\nCluster {i+1}: {anno.cluster_name} ({anno.confidence})")
