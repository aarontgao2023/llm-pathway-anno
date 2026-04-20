"""Layer 1 — Data Ingestion: parse clusterProfiler/GSEA outputs and filter broad terms."""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Optional

from .models import Pathway

# Known root/extremely broad GO terms to exclude
_BROAD_GO_IDS = {
    "GO:0008150",  # biological_process
    "GO:0003674",  # molecular_function
    "GO:0005575",  # cellular_component
    "GO:0009987",  # cellular process
    "GO:0008152",  # metabolic process
    "GO:0065007",  # biological regulation
    "GO:0071840",  # cellular component organization or biogenesis
}

_BROAD_GO_NAMES = {
    "biological process", "molecular function", "cellular component",
    "biological_process", "molecular_function", "cellular_component",
    "cellular process", "metabolic process", "biological regulation",
}


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def parse_clusterprofiler(filepath: str | Path) -> list[Pathway]:
    """Parse a clusterProfiler enrichResult CSV/TSV export.

    Expected columns (subset): ID, Description, GeneRatio, BgRatio,
    pvalue, p.adjust, qvalue, geneID, Count
    """
    filepath = Path(filepath)
    delimiter = "\t" if filepath.suffix in (".tsv", ".txt") else ","

    pathways: list[Pathway] = []
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        for row in reader:
            pathway_id = row.get("ID", "").strip()
            name = row.get("Description", "").strip() or pathway_id
            if not name:
                continue

            gene_ratio = row.get("GeneRatio", "").strip()
            gene_count: Optional[int] = None
            # Prefer explicit Count column; fall back to numerator of GeneRatio
            if row.get("Count"):
                gene_count = _int_or_none(row["Count"])
            elif "/" in gene_ratio:
                gene_count = _int_or_none(gene_ratio.split("/")[0])

            pathways.append(Pathway(
                name=name,
                p_value=_float_or_none(row.get("pvalue")),
                adjusted_p_value=_float_or_none(row.get("p.adjust") or row.get("qvalue")),
                gene_count=gene_count,
                gene_ratio=gene_ratio or None,
                source=_detect_source(pathway_id or name),
            ))
    return pathways


def parse_gsea(filepath: str | Path) -> list[Pathway]:
    """Parse a GSEA Desktop TSV report (gsea_report_for_*.tsv).

    Expected columns: NAME, SIZE, ES, NES, NOM p-val, FDR q-val, FWER p-val
    """
    filepath = Path(filepath)
    pathways: list[Pathway] = []
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            name = row.get("NAME", "").strip()
            if not name or name.upper() == "NAME":
                continue
            pathways.append(Pathway(
                name=name,
                enrichment_score=_float_or_none(row.get("ES")),
                nes=_float_or_none(row.get("NES")),
                p_value=_float_or_none(row.get("NOM p-val")),
                adjusted_p_value=_float_or_none(row.get("FDR q-val")),
                gene_count=_int_or_none(row.get("SIZE")),
                source=_detect_source(name),
            ))
    return pathways


# ---------------------------------------------------------------------------
# Filtering
# ---------------------------------------------------------------------------

def filter_broad_terms(
    pathways: list[Pathway],
    min_gene_count: int = 5,
    max_gene_count: int = 500,
) -> list[Pathway]:
    """Remove overly broad/uninformative terms.

    Filters:
    - Known root GO IDs / names
    - Terms with too few genes (noise) or too many genes (non-specific)
    """
    result = []
    for p in pathways:
        name_lower = p.name.lower().strip()

        if name_lower in _BROAD_GO_NAMES:
            continue

        # Strip GO ID prefix to check name alone
        go_match = re.match(r"(GO:\d+)\s*(.*)", p.name, re.IGNORECASE)
        if go_match:
            go_id = go_match.group(1).upper()
            go_name = go_match.group(2).lower().strip()
            if go_id in _BROAD_GO_IDS or go_name in _BROAD_GO_NAMES:
                continue

        if p.gene_count is not None:
            if p.gene_count < min_gene_count or p.gene_count > max_gene_count:
                continue

        result.append(p)
    return result


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _float_or_none(val: Optional[str]) -> Optional[float]:
    if not val or val.strip() in ("", "---", "N/A", "NA"):
        return None
    try:
        return float(val)
    except ValueError:
        return None


def _int_or_none(val: Optional[str]) -> Optional[int]:
    if not val or val.strip() == "":
        return None
    try:
        return int(float(val))
    except ValueError:
        return None


def _detect_source(name: str) -> Optional[str]:
    u = name.upper()
    if re.match(r"GO:\d+", u):
        return "GO"
    if u.startswith("KEGG_") or re.match(r"(HSA|MMU|RNO)\d+", u):
        return "KEGG"
    if u.startswith("REACTOME_") or re.match(r"R-[A-Z]{3}-\d+", u):
        return "Reactome"
    if u.startswith("HALLMARK_"):
        return "MSigDB_Hallmark"
    if u.startswith("WP") and re.match(r"WP\d+", u):
        return "WikiPathways"
    return None
