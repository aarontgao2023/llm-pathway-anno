# llm-pathway-anno

Use Claude to automatically annotate enrichment pathway clusters from scRNA-seq, bulk RNA-seq, or proteomics analyses. Give it a list of pathway names (from clusterProfiler, GSEA, etc.) and it returns a structured biological interpretation — cluster name, theme, confidence score, key pathways, and reasoning.

## Installation

```bash
pip install -e .                      # basic
pip install -e ".[retrieval]"         # + RAG knowledge enrichment (Layer 2)
pip install -e ".[dev]"               # + pytest
```

Requires Python ≥ 3.10 and an [Anthropic API key](https://console.anthropic.com/).

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

## Quick start

```python
from llm_pathway_anno import PathwayAnnotator

annotator = PathwayAnnotator()   # uses claude-opus-4-7 by default

result = annotator.annotate([
    "KEGG_T_CELL_RECEPTOR_SIGNALING_PATHWAY",
    "GO:0002250 adaptive immune response",
    "REACTOME_TCR_SIGNALING",
    "HALLMARK_INTERFERON_GAMMA_RESPONSE",
], context="CD4+ T cells from tumor microenvironment")

print(result.cluster_name)       # "T Cell Receptor Activation"
print(result.biological_theme)   # "Adaptive Immune Response"
print(result.confidence)         # "high"
print(result.confidence_score)   # 0.92
print(result.key_pathways)       # ["REACTOME_TCR_SIGNALING", ...]
print(result.description)        # detailed paragraph
print(result.reasoning)          # how the label was chosen
```

## Input formats

All three formats can be mixed freely:

```python
# 1. Plain strings
pathways = ["KEGG_T_CELL_RECEPTOR_SIGNALING_PATHWAY", "GO:0002250 adaptive immune response"]

# 2. Dicts with statistics — p-values and gene counts improve confidence scoring
pathways = [
    {"name": "KEGG_OXIDATIVE_PHOSPHORYLATION", "adjusted_p_value": 1.2e-8, "gene_count": 87},
    {"name": "REACTOME_ELECTRON_TRANSPORT_CHAIN", "adjusted_p_value": 3.4e-7, "gene_count": 65},
]

# 3. Pathway objects — full control, also accepts NES from GSEA
from llm_pathway_anno import Pathway
pathways = [
    Pathway(name="KEGG_DNA_REPAIR", p_value=2.1e-9, gene_count=55),
    Pathway(name="HALLMARK_DNA_REPAIR", p_value=3.2e-7, nes=-1.8, gene_count=43),
]
```

## Four-layer architecture

Each layer is opt-in via a flag on `annotate()`:

```
Input pathways
    │
    ▼  Layer 1 — Data Ingestion
    │  • Coerce strings / dicts / Pathway objects
    │  • filter_broad=True  →  drop root GO terms & gene-count outliers
    │
    ▼  Layer 2 — Knowledge Retrieval (RAG)
    │  • enrich_knowledge=True  →  fetch official summaries from
    │    Reactome ContentService, rest.kegg.jp, EBI QuickGO
    │  • disk-cached in ~/.cache/llm_pathway_anno/
    │
    ▼  Layer 3 — Reasoning Engine
    │  • Multi-stage prompt: candidate generation → coverage check
    │    → hallucination guard → structured output
    │  • Adaptive thinking (claude-opus-4-7)
    │  • verify=True  →  second self-reflection call adds verification_notes
    │
    ▼  Layer 4 — Output & Integration
       • ClusterAnnotation (Pydantic model)
       • to_cytoscape_csv()  →  node attribute table for Cytoscape
       • to_ggplot_csv()     →  wide-format CSV for R / ggplot2
```

### All flags at once

```python
result = annotator.annotate(
    pathways,
    context="Alzheimer's patient cortex",
    filter_broad=True,       # Layer 1
    enrich_knowledge=True,   # Layer 2  (requires pip install .[retrieval])
    verify=True,             # Layer 3b
)
```

### Batch annotation

```python
annotations = annotator.annotate_batch(
    clusters=[cluster1, cluster2, cluster3],
    contexts=["CD4+ T cells", None, "post-irradiation"],
)
```

## Parsing clusterProfiler / GSEA output

```python
from llm_pathway_anno import parse_clusterprofiler, parse_gsea

# clusterProfiler enrichGO / enrichKEGG / gseGO CSV
pathways = parse_clusterprofiler("enrichment_results.csv")

# GSEA Desktop .tsv report
pathways = parse_gsea("gsea_report_for_na_pos.tsv")

result = annotator.annotate(pathways, context="...")
```

## Export for downstream tools

```python
from llm_pathway_anno import (
    to_cytoscape_csv, save_cytoscape_csv,
    to_ggplot_csv,    save_ggplot_csv,
)

annotations = [result1, result2, result3]
cluster_ids = ["Immune", "Metabolic", "DNA-Damage"]

# Cytoscape — import via File → Import → Table from File → Node Table
# Map 'shared_name' to your network node name column
save_cytoscape_csv("cytoscape_nodes.csv", annotations, cluster_ids=cluster_ids)

# R / ggplot2
save_ggplot_csv("annotations.csv", annotations, cluster_ids=cluster_ids)
```

**R snippet:**
```r
df <- read.csv("annotations.csv")
ggplot(df, aes(x = reorder(cluster_name, confidence_score),
               y = confidence_score, fill = biological_theme)) +
  geom_col() + coord_flip() + theme_classic()
```

## Model selection

```python
annotator = PathwayAnnotator(model="claude-opus-4-7")    # default — best quality
annotator = PathwayAnnotator(model="claude-sonnet-4-6")  # faster, lower cost
annotator = PathwayAnnotator(model="claude-haiku-4-5")   # fastest, lowest cost
```

Disable adaptive thinking (not recommended for complex clusters):
```python
annotator = PathwayAnnotator(thinking=False)
```

## ClusterAnnotation fields

| Field | Type | Description |
|---|---|---|
| `cluster_name` | `str` | Concise 2–6 word label |
| `biological_theme` | `str` | Primary theme (e.g. "DNA Repair") |
| `description` | `str` | Detailed biological interpretation |
| `candidate_labels` | `list[str]` | 3–5 labels considered before final choice |
| `key_pathways` | `list[str]` | 3–5 most representative pathway names |
| `confidence` | `"low"/"medium"/"high"` | Qualitative confidence |
| `confidence_score` | `float` | 0.0–1.0 numeric score |
| `reasoning` | `str` | Explanation of label selection |
| `verification_notes` | `str` | Self-reflection output (if `verify=True`) |

## Project structure

```
src/llm_pathway_anno/
├── __init__.py       public API
├── models.py         Pathway, ClusterAnnotation (Pydantic)
├── ingestion.py      Layer 1 — parse clusterProfiler/GSEA, filter broad terms
├── retrieval.py      Layer 2 — RAG from Reactome/KEGG/GO APIs
├── prompts.py        Layer 3 — multi-stage prompt templates
├── annotator.py      Layer 3 — PathwayAnnotator orchestrator
└── export.py         Layer 4 — Cytoscape & ggplot2 CSV export

examples/
└── basic_usage.py

test_notebook.ipynb   interactive demo of all four layers
```

## Requirements

- Python ≥ 3.10
- `anthropic >= 0.92.0`
- `pydantic >= 2.0`
- `requests >= 2.28` (optional, for Layer 2 RAG)
