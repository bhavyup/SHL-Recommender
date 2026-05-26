from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict

from core.retrieval import HybridRetriever
from core.paths import DATA_DIR


def load_catalog_by_url() -> Dict[str, dict]:
    by_url: Dict[str, dict] = {}
    with open(DATA_DIR / "catalog_norm.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            it = json.loads(line)
            by_url[it["url"]] = it
    return by_url


def load_allowed_urls() -> set[str]:
    return set((DATA_DIR / "allowed_urls.txt").read_text(encoding="utf-8").splitlines())


@lru_cache(maxsize=1)
def get_catalog_by_url() -> Dict[str, dict]:
    return load_catalog_by_url()


@lru_cache(maxsize=1)
def get_allowed_urls() -> set[str]:
    return load_allowed_urls()


@lru_cache(maxsize=1)
def get_retriever() -> HybridRetriever:
    return HybridRetriever(get_catalog_by_url())
