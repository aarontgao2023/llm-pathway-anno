"""Layer 3 — Reasoning Engine: multi-stage LLM annotation."""
from __future__ import annotations

import json
import re
from anthropic import Anthropic

from .models import ClusterAnnotation, Pathway
from .prompts import (
    SYSTEM_PROMPT,
    VERIFICATION_SYSTEM_PROMPT,
    build_annotation_prompt,
    build_verification_prompt,
)

PathwayInput = str | dict | Pathway


def _add_no_additional_properties(schema: dict) -> dict:
    """Recursively set additionalProperties: false on all object nodes (API requirement)."""
    if schema.get("type") == "object":
        schema["additionalProperties"] = False
        for prop in schema.get("properties", {}).values():
            _add_no_additional_properties(prop)
    for sub in schema.get("$defs", {}).values():
        _add_no_additional_properties(sub)
    if "items" in schema:
        _add_no_additional_properties(schema["items"])
    return schema


def _coerce_pathway(p: PathwayInput) -> Pathway:
    if isinstance(p, str):
        return Pathway(name=p)
    if isinstance(p, dict):
        return Pathway(**p)
    return p


_ANNOTATION_SCHEMA = _add_no_additional_properties(ClusterAnnotation.model_json_schema())


class PathwayAnnotator:
    """Four-layer pathway cluster annotator.

    Layers:
      1. Ingestion  — coerce inputs, optionally filter broad terms
      2. Retrieval  — optionally enrich pathways with API knowledge (RAG)
      3. Reasoning  — multi-stage LLM prompt with optional self-verification
      4. Output     — structured ClusterAnnotation (use export.py for downstream formats)

    Args:
        api_key:  Anthropic API key (defaults to ANTHROPIC_API_KEY env var).
        model:    Claude model ID.
        thinking: Enable adaptive thinking (recommended for complex clusters).
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "claude-opus-4-7",
        thinking: bool = True,
    ) -> None:
        self.client = Anthropic(api_key=api_key) if api_key else Anthropic()
        self.model = model
        self.thinking = thinking

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def annotate(
        self,
        pathways: list[PathwayInput],
        context: str | None = None,
        *,
        filter_broad: bool = False,
        enrich_knowledge: bool = False,
        verify: bool = False,
    ) -> ClusterAnnotation:
        """Annotate a single cluster of enrichment pathways.

        Args:
            pathways:         List of pathway names, dicts, or Pathway objects.
            context:          Research context (e.g. "Alzheimer's patient metabolic profiling").
            filter_broad:     Layer 1 — remove overly broad GO terms before annotation.
            enrich_knowledge: Layer 2 — fetch official descriptions from Reactome/KEGG/GO APIs.
            verify:           Layer 3 — run a second self-reflection call to check coverage
                              and hallucinations; adds notes to verification_notes.

        Returns:
            ClusterAnnotation with structured biological interpretation.
        """
        if not pathways:
            raise ValueError("pathways must be non-empty")

        # Layer 1: coerce + optional broad-term filter
        coerced: list[Pathway] = [_coerce_pathway(p) for p in pathways]
        if filter_broad:
            from .ingestion import filter_broad_terms
            coerced = filter_broad_terms(coerced)
            if not coerced:
                raise ValueError("All pathways were filtered out. Lower filter thresholds.")

        # Layer 2: optional RAG enrichment
        if enrich_knowledge:
            from .retrieval import PathwayKnowledgeBase
            coerced = PathwayKnowledgeBase().enrich(coerced)

        # Layer 3: primary annotation call
        annotation = self._call_annotation(coerced, context)

        # Layer 3b: optional self-verification call
        if verify:
            notes = self._call_verification(coerced, annotation)
            annotation = annotation.model_copy(update={"verification_notes": notes})

        return annotation

    def annotate_batch(
        self,
        clusters: list[list[PathwayInput]],
        contexts: list[str | None] | None = None,
        **kwargs,
    ) -> list[ClusterAnnotation]:
        """Annotate multiple clusters. Extra kwargs forwarded to annotate()."""
        if contexts is None:
            contexts = [None] * len(clusters)
        return [self.annotate(c, ctx, **kwargs) for c, ctx in zip(clusters, contexts)]

    # ------------------------------------------------------------------
    # Internal: primary annotation (Stage 1-4 in one call)
    # ------------------------------------------------------------------

    def _call_annotation(
        self,
        pathways: list[Pathway],
        context: str | None,
    ) -> ClusterAnnotation:
        kwargs: dict = {
            "model": self.model,
            "max_tokens": 4096,
            "system": [
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            "messages": [
                {"role": "user", "content": build_annotation_prompt(pathways, context)}
            ],
            "output_config": {
                "format": {"type": "json_schema", "schema": _ANNOTATION_SCHEMA}
            },
        }
        if self.thinking:
            kwargs["thinking"] = {"type": "adaptive"}

        response = self.client.messages.create(**kwargs)
        text_block = next(b for b in response.content if b.type == "text")
        return ClusterAnnotation.model_validate(json.loads(text_block.text))

    # ------------------------------------------------------------------
    # Internal: self-verification (optional second call)
    # ------------------------------------------------------------------

    def _call_verification(
        self,
        pathways: list[Pathway],
        annotation: ClusterAnnotation,
    ) -> str:
        annotation_json = annotation.model_dump_json(indent=2)
        kwargs: dict = {
            "model": self.model,
            "max_tokens": 1024,
            "system": VERIFICATION_SYSTEM_PROMPT,
            "messages": [
                {
                    "role": "user",
                    "content": build_verification_prompt(pathways, annotation_json),
                }
            ],
        }
        if self.thinking:
            kwargs["thinking"] = {"type": "adaptive"}

        response = self.client.messages.create(**kwargs)
        text_block = next(b for b in response.content if b.type == "text")
        return text_block.text.strip()
