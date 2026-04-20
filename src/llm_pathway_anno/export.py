"""Layer 4 — Output & Integration: export to Cytoscape and ggplot2-compatible formats."""
from __future__ import annotations

import csv
import io
from typing import Optional

from .models import ClusterAnnotation, Pathway


def to_cytoscape_csv(
    annotations: list[ClusterAnnotation],
    cluster_pathways: Optional[list[list[Pathway]]] = None,
    cluster_ids: Optional[list[str]] = None,
) -> str:
    """Generate a Cytoscape node attribute table (CSV).

    Each row = one pathway node.
    Cluster-level attributes (name, theme, confidence) are repeated per member.

    Import into Cytoscape via: File → Import → Table from File → Node Table.
    Map 'shared_name' to the network node name column.

    Args:
        annotations:      List of ClusterAnnotation objects.
        cluster_pathways: Parallel list of Pathway lists for each annotation.
                          If None, key_pathways strings are used instead.
        cluster_ids:      Optional human-readable cluster IDs (e.g. ["C1", "C2"]).

    Returns:
        CSV string ready to save as .csv.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow([
        "shared_name",
        "cluster_id",
        "cluster_name",
        "biological_theme",
        "confidence",
        "confidence_score",
        "is_key_pathway",
        "description",
    ])

    for i, anno in enumerate(annotations):
        cid = cluster_ids[i] if cluster_ids else f"C{i + 1}"

        if cluster_pathways and i < len(cluster_pathways):
            key_set = set(anno.key_pathways)
            for p in cluster_pathways[i]:
                writer.writerow([
                    p.name,
                    cid,
                    anno.cluster_name,
                    anno.biological_theme,
                    anno.confidence,
                    f"{anno.confidence_score:.3f}",
                    "TRUE" if p.name in key_set else "FALSE",
                    anno.description,
                ])
        else:
            # Fall back to key_pathways only
            for pathway_name in anno.key_pathways:
                writer.writerow([
                    pathway_name,
                    cid,
                    anno.cluster_name,
                    anno.biological_theme,
                    anno.confidence,
                    f"{anno.confidence_score:.3f}",
                    "TRUE",
                    anno.description,
                ])

    return buf.getvalue()


def to_ggplot_csv(
    annotations: list[ClusterAnnotation],
    cluster_ids: Optional[list[str]] = None,
) -> str:
    """Generate a wide-format CSV compatible with R / ggplot2.

    Each row = one cluster. Designed to be read with read.csv() and used
    with ggplot2::geom_bar, ggplot2::geom_point, or similar.

    Example R usage::

        df <- read.csv("annotations.csv")
        ggplot(df, aes(x=reorder(cluster_name, confidence_score),
                       y=confidence_score, fill=biological_theme)) +
          geom_col() + coord_flip() + theme_classic()

    Returns:
        CSV string.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow([
        "cluster_id",
        "cluster_name",
        "biological_theme",
        "confidence",
        "confidence_score",
        "n_key_pathways",
        "key_pathways",
        "description",
        "reasoning",
        "verification_notes",
    ])

    for i, anno in enumerate(annotations):
        cid = cluster_ids[i] if cluster_ids else f"C{i + 1}"
        writer.writerow([
            cid,
            anno.cluster_name,
            anno.biological_theme,
            anno.confidence,
            f"{anno.confidence_score:.3f}",
            len(anno.key_pathways),
            "; ".join(anno.key_pathways),
            anno.description,
            anno.reasoning,
            anno.verification_notes,
        ])

    return buf.getvalue()


def save_cytoscape_csv(
    path: str,
    annotations: list[ClusterAnnotation],
    cluster_pathways: Optional[list[list[Pathway]]] = None,
    cluster_ids: Optional[list[str]] = None,
) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(to_cytoscape_csv(annotations, cluster_pathways, cluster_ids))


def save_ggplot_csv(
    path: str,
    annotations: list[ClusterAnnotation],
    cluster_ids: Optional[list[str]] = None,
) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(to_ggplot_csv(annotations, cluster_ids))
