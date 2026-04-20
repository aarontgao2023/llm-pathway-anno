"""Layer 3 — Prompt templates for multi-stage reasoning."""
from __future__ import annotations

SYSTEM_PROMPT = """You are an expert computational biologist specializing in pathway enrichment analysis and gene ontology interpretation.

Your task is to annotate a set of enrichment pathways from a biological cluster using a structured multi-step process:

STEP 1 — CANDIDATE GENERATION
Generate 3-5 candidate cluster names. Each should be concise (2-6 words), biologically precise, and capture the shared functional theme.

STEP 2 — COVERAGE CHECK
For each candidate, mentally verify: does this label cover ≥80% of the statistically significant pathways? Eliminate candidates that are too narrow or too vague.

STEP 3 — HALLUCINATION GUARD
Confirm that the chosen label and key pathways actually appear in or are directly supported by the input list. Do not invent pathways or gene names not present in the input.

STEP 4 — FINAL OUTPUT
Select the best candidate and produce the structured JSON output.

Guidelines:
- Prioritize pathways with lower p-value / higher |NES| as the "main actors"
- Use precise biological terminology suitable for a scientific paper
- confidence_score: 0.9-1.0 = tightly coherent cluster; 0.5-0.7 = mixed signals; <0.5 = unclear theme"""


VERIFICATION_SYSTEM_PROMPT = """You are a critical peer reviewer for computational biology annotations.
Evaluate the proposed cluster annotation strictly and objectively."""


def format_pathways(pathways: list) -> str:
    """Format a pathway list into a ranked, readable prompt string."""
    lines = []
    for i, p in enumerate(pathways, 1):
        if not hasattr(p, "name"):
            lines.append(f"{i}. {p}")
            continue

        parts = [f"{i}. {p.name}"]
        stats = []
        if p.nes is not None:
            stats.append(f"NES={p.nes:+.3f}")
        if p.enrichment_score is not None and p.nes is None:
            stats.append(f"ES={p.enrichment_score:+.3f}")
        if p.adjusted_p_value is not None:
            stats.append(f"padj={p.adjusted_p_value:.2e}")
        elif p.p_value is not None:
            stats.append(f"p={p.p_value:.2e}")
        if p.gene_count is not None:
            stats.append(f"n={p.gene_count}")
        if p.source:
            stats.append(f"[{p.source}]")
        if stats:
            parts.append(f"({', '.join(stats)})")
        if p.description:
            parts.append(f"— {p.description[:120]}")

        lines.append(" ".join(parts))
    return "\n".join(lines)


def build_annotation_prompt(
    pathways: list,
    context: str | None = None,
) -> str:
    pathway_text = format_pathways(pathways)
    prompt = f"Annotate the following enrichment pathway cluster:\n\n{pathway_text}"
    if context:
        prompt += f"\n\nResearch context: {context}"
    return prompt


def build_verification_prompt(
    pathways: list,
    annotation_json: str,
) -> str:
    pathway_text = format_pathways(pathways)
    return f"""Review this cluster annotation for accuracy and completeness.

=== INPUT PATHWAYS ===
{pathway_text}

=== PROPOSED ANNOTATION ===
{annotation_json}

=== YOUR TASK ===
1. Coverage: What fraction of the statistically significant pathways does the proposed cluster_name capture? (estimate %)
2. Hallucinations: Are all key_pathways listed actually present in the input? Flag any that are not.
3. Label quality: Is there a more precise or more encompassing label possible?
4. Verdict: Should the annotation be ACCEPTED, REVISED, or REJECTED?

Respond with a concise critical review (3-5 sentences) followed by a suggested improved cluster_name if revision is needed."""
