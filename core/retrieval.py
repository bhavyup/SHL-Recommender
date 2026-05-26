from __future__ import annotations

import json
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import faiss
import numpy as np
from fastembed import TextEmbedding
from core.paths import INDEX_DIR


@dataclass
class RetrievalResult:
    url: str
    score: float
    source: str  # "bm25" | "emb" | "hybrid"


class HybridRetriever:
    def __init__(
        self,
        catalog_by_url: Dict[str, dict],
        bm25_path: str | Path = INDEX_DIR / "bm25.pkl",
        faiss_path: str | Path = INDEX_DIR / "faiss.index",
        id_map_path: str | Path = INDEX_DIR / "id_map.json",
        meta_path: str | Path = INDEX_DIR / "meta.json",
    ):
        self.catalog_by_url = catalog_by_url

        bm25_path = Path(bm25_path)
        faiss_path = Path(faiss_path)
        id_map_path = Path(id_map_path)
        meta_path = Path(meta_path)

        # BM25
        payload = pickle.loads(bm25_path.read_bytes())
        self.bm25 = payload["bm25"]

        # FAISS
        self.faiss_index = faiss.read_index(str(faiss_path))
        self.id_map = json.loads(id_map_path.read_text(encoding="utf-8"))
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        self.embedder = TextEmbedding(model_name=meta["embedding_model"])

    def _embed_query(self, q: str) -> np.ndarray:
        v = next(self.embedder.embed([q]))
        x = np.array(v, dtype="float32")[None, :]
        faiss.normalize_L2(x)
        return x

    def search(
        self,
        query: str,
        k: int = 10,
        n_bm25: int = 50,
        n_emb: int = 50,
        w_bm25: float = 0.55,
        w_emb: float = 0.45,
        filter_keys: Optional[List[str]] = None,  # e.g. ["Personality & Behavior"]
        filter_job_levels: Optional[List[str]] = None,
        filter_remote: Optional[str] = None,  # "yes"/"no"
        filter_adaptive: Optional[str] = None,  # "yes"/"no"
    ) -> List[dict]:
        query = (query or "").strip()
        if not query:
            return []

        # ---- BM25 candidates ----
        # rank_bm25 expects tokenized query; use same tokenizer as index build (simple split OK)
        q_tokens = [
            t
            for t in "".join([c.lower() if c.isalnum() else " " for c in query]).split()
            if t
        ]
        bm25_scores = self.bm25.get_scores(q_tokens)
        bm25_top_idx = np.argsort(bm25_scores)[::-1][:n_bm25]
        bm25_candidates = {
            self.id_map[i]: float(bm25_scores[i])
            for i in bm25_top_idx
            if bm25_scores[i] > 0
        }

        # ---- Embedding candidates ----
        xq = self._embed_query(query)
        sim, idx = self.faiss_index.search(xq, n_emb)
        emb_candidates = {
            self.id_map[int(i)]: float(s)
            for i, s in zip(idx[0], sim[0])
            if int(i) != -1
        }

        # ---- Normalize + merge (hybrid) ----
        # min-max normalize per-source to reduce scale mismatch
        def minmax(d: Dict[str, float]) -> Dict[str, float]:
            if not d:
                return {}
            vals = np.array(list(d.values()), dtype="float32")
            lo, hi = float(vals.min()), float(vals.max())
            if hi - lo < 1e-6:
                return {u: 1.0 for u in d}
            return {u: (v - lo) / (hi - lo) for u, v in d.items()}

        bm25_n = minmax(bm25_candidates)
        emb_n = minmax(emb_candidates)

        all_urls = set(bm25_n) | set(emb_n)
        scored: List[Tuple[str, float]] = []
        for url in all_urls:
            s = w_bm25 * bm25_n.get(url, 0.0) + w_emb * emb_n.get(url, 0.0)
            scored.append((url, s))

        scored.sort(key=lambda x: x[1], reverse=True)

        # ---- Apply filters (only if provided) ----
        def passes_filters(item: dict) -> bool:
            if filter_keys:
                if not set(filter_keys).intersection(set(item.get("keys", []))):
                    return False
            if filter_job_levels:
                item_levels = item.get("job_levels", []) or []
                # If the item doesn't declare job levels, don't exclude it.
                if item_levels and not set(filter_job_levels).intersection(
                    set(item_levels)
                ):
                    return False
            if filter_remote is not None:
                if (item.get("remote") or "").lower() != filter_remote.lower():
                    return False
            if filter_adaptive is not None:
                if (item.get("adaptive") or "").lower() != filter_adaptive.lower():
                    return False
            return True

        out: List[dict] = []
        for url, _ in scored:
            item = self.catalog_by_url.get(url)
            if not item:
                continue
            if not passes_filters(item):
                continue
            out.append(item)
            if len(out) >= k:
                break

        return out
