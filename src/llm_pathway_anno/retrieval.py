"""Layer 2 — Knowledge Retrieval: fetch official pathway summaries from public APIs."""
from __future__ import annotations

import json
import hashlib
import re
import time
from pathlib import Path
from typing import Optional

from .models import Pathway

_CACHE_DIR = Path.home() / ".cache" / "llm_pathway_anno"
_DELAY = 0.4  # seconds between external requests


class PathwayKnowledgeBase:
    """Enrich Pathway objects with official definitions from Reactome, KEGG, and QuickGO.

    Responses are cached on disk so repeated runs don't re-hit the APIs.

    Usage::

        kb = PathwayKnowledgeBase()
        enriched_pathways = kb.enrich(pathways)
    """

    def __init__(
        self,
        cache_dir: str | Path | None = None,
        use_cache: bool = True,
    ) -> None:
        try:
            import requests as _r
            self._requests = _r
        except ImportError:
            raise ImportError(
                "Install 'requests' to use knowledge retrieval:\n  pip install requests"
            )
        self.cache_dir = Path(cache_dir) if cache_dir else _CACHE_DIR
        self.use_cache = use_cache
        if use_cache:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def enrich(self, pathways: list[Pathway]) -> list[Pathway]:
        """Return a new list where each Pathway has its description filled if possible."""
        enriched = []
        for p in pathways:
            if p.description:
                enriched.append(p)
                continue
            summary = self._fetch_summary(p)
            enriched.append(p.model_copy(update={"description": summary}) if summary else p)
        return enriched

    # ------------------------------------------------------------------
    # Internal dispatch
    # ------------------------------------------------------------------

    def _fetch_summary(self, p: Pathway) -> Optional[str]:
        src = (p.source or "").upper()
        name = p.name

        if src == "REACTOME" or re.search(r"R-[A-Z]{3}-\d+", name):
            return self._reactome(name)
        if src == "KEGG" or re.match(r"(HSA|MMU|RNO)\d+", name.upper()):
            return self._kegg(name)
        if src == "GO" or re.match(r"GO:\d+", name, re.IGNORECASE):
            go_id = re.match(r"(GO:\d+)", name, re.IGNORECASE)
            if go_id:
                return self._quickgo(go_id.group(1))
        return None

    # ------------------------------------------------------------------
    # Per-database fetchers
    # ------------------------------------------------------------------

    def _reactome(self, name: str) -> Optional[str]:
        m = re.search(r"R-[A-Z]{3}-\d+", name)
        if not m:
            return None
        pid = m.group(0)
        url = f"https://reactome.org/ContentService/data/query/{pid}/summation"

        def _parse(r):
            data = r.json()
            return data[0].get("text", "").strip() if data else None

        return self._get(url, _parse)

    def _kegg(self, name: str) -> Optional[str]:
        m = re.search(r"(hsa|mmu|rno)\d+", name, re.IGNORECASE)
        if not m:
            return None
        pid = m.group(0).lower()
        url = f"https://rest.kegg.jp/get/{pid}"

        def _parse(r):
            for line in r.text.splitlines():
                if line.startswith("DESCRIPTION"):
                    parts = line.split(None, 1)
                    return parts[1].strip() if len(parts) > 1 else None
            return None

        return self._get(url, _parse)

    def _quickgo(self, go_id: str) -> Optional[str]:
        url = f"https://www.ebi.ac.uk/QuickGO/services/ontology/go/terms/{go_id}"

        def _parse(r):
            results = r.json().get("results", [])
            return results[0].get("definition", {}).get("text") if results else None

        return self._get(url, _parse, headers={"Accept": "application/json"})

    # ------------------------------------------------------------------
    # Cache-aware GET
    # ------------------------------------------------------------------

    def _get(self, url: str, parser, headers: dict | None = None) -> Optional[str]:
        key = hashlib.md5(url.encode()).hexdigest()
        cache_file = self.cache_dir / f"{key}.json"

        if self.use_cache and cache_file.exists():
            return json.loads(cache_file.read_text()).get("summary")

        try:
            time.sleep(_DELAY)
            resp = self._requests.get(url, headers=headers or {}, timeout=10)
            resp.raise_for_status()
            summary = parser(resp)
            if self.use_cache:
                cache_file.write_text(json.dumps({"url": url, "summary": summary}))
            return summary
        except Exception:
            return None
