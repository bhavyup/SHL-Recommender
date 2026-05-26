import json
from core.paths import DATA_DIR
from core.retrieval import HybridRetriever


def load_catalog_by_url():
    by_url = {}
    with open(DATA_DIR / "catalog_norm.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            it = json.loads(line)
            by_url[it["url"]] = it
    return by_url


if __name__ == "__main__":
    r = HybridRetriever(load_catalog_by_url())

    for q in [
        "hiring a java developer",
        "need personality test for managers",
        "contact center chat simulation",
        "stakeholder communication assessment",
        "selenium automation testing",
    ]:
        hits = r.search(q, k=5)
        print("\nQUERY:", q)
        for h in hits:
            print("-", h["name"], "|", h["test_type"], "|", h["url"])
