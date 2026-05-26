from __future__ import annotations

import json
import pickle
import re
from pathlib import Path
from typing import List

import faiss
import numpy as np
from fastembed import TextEmbedding
from core.paths import DATA_DIR, INDEX_DIR


def load_norm_catalog(path: str | Path = DATA_DIR / "catalog_norm.jsonl") -> List[dict]:
    items = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            items.append(json.loads(line))
    return items


TOKEN_RE = re.compile(r"[a-z0-9]+")  # simple, fast


def tokenize(text: str) -> List[str]:
    return TOKEN_RE.findall((text or "").lower())


def main():
    out_dir = INDEX_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    items = load_norm_catalog()
    print("Loaded items:", len(items))

    # ---- BM25 ----
    from rank_bm25 import BM25Okapi

    corpus_tokens = [tokenize(it.get("doc_text", "")) for it in items]
    bm25 = BM25Okapi(corpus_tokens)

    with open(out_dir / "bm25.pkl", "wb") as f:
        pickle.dump(
            {"bm25": bm25, "corpus_tokens": corpus_tokens},
            f,
            protocol=pickle.HIGHEST_PROTOCOL,
        )

    # ---- Embeddings + FAISS ----
    # Good general English embedding model; small + strong for semantic retrieval
    model_name = "BAAI/bge-small-en-v1.5"
    embedder = TextEmbedding(model_name=model_name)

    texts = [it.get("doc_text", "") for it in items]
    vecs = list(embedder.embed(texts))
    X = np.array(vecs, dtype="float32")

    # Normalize for cosine similarity (FAISS inner-product)
    faiss.normalize_L2(X)
    dim = X.shape[1]

    index = faiss.IndexFlatIP(dim)
    index.add(X)

    faiss.write_index(index, str(out_dir / "faiss.index"))
    (out_dir / "meta.json").write_text(
        json.dumps(
            {
                "embedding_model": model_name,
                "dim": dim,
                "count": len(items),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # We need stable mapping from FAISS row -> catalog item
    (out_dir / "id_map.json").write_text(
        json.dumps([it["url"] for it in items], indent=2),
        encoding="utf-8",
    )

    print(f"Wrote index artifacts to {out_dir}")


if __name__ == "__main__":
    main()
