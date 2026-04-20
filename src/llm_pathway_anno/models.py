from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class Pathway(BaseModel):
    """A single enrichment pathway with optional statistics."""

    name: str
    p_value: Optional[float] = None
    adjusted_p_value: Optional[float] = None
    enrichment_score: Optional[float] = None  # raw ES from GSEA
    nes: Optional[float] = None               # normalized enrichment score
    gene_count: Optional[int] = None
    gene_ratio: Optional[str] = None          # e.g. "12/200"
    description: Optional[str] = None         # API-fetched official definition
    source: Optional[str] = None              # "KEGG", "GO", "Reactome", ...

    @classmethod
    def from_name(cls, name: str) -> "Pathway":
        return cls(name=name)


class ClusterAnnotation(BaseModel):
    """LLM-generated annotation for a set of enrichment pathways."""

    cluster_name: str = Field(
        description="Concise descriptive name for the cluster (2-6 words)"
    )
    biological_theme: str = Field(
        description="Primary biological theme (e.g. 'Immune Response', 'DNA Repair', 'Metabolism')"
    )
    description: str = Field(
        description="Detailed paragraph describing the biological processes and their significance"
    )
    candidate_labels: list[str] = Field(
        description="3-5 candidate cluster names considered before selecting the final one"
    )
    key_pathways: list[str] = Field(
        description="The 3-5 most representative pathway names from the input"
    )
    confidence: Literal["low", "medium", "high"] = Field(
        description="Qualitative confidence based on pathway coherence and statistical support"
    )
    confidence_score: float = Field(
        description="Numeric confidence from 0.0 (uncertain) to 1.0 (highly confident)"
    )
    reasoning: str = Field(
        description="Why these pathways form a coherent cluster and how the final label was chosen"
    )
    verification_notes: str = Field(
        default="",
        description="Self-reflection notes on coverage and hallucination check (empty if not run)"
    )
