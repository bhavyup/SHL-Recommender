import json
from core.catalog import normalize_catalog, allowed_urls
from core.paths import DATA_DIR


def main():
    raw = json.loads((DATA_DIR / "catalog_raw.json").read_text(encoding="utf-8"))
    assessments, by_url = normalize_catalog(raw)
    excluded = len(raw) - len(assessments)

    # Basic quality checks
    assert len(assessments) > 0
    assert all(a.name and str(a.url) and a.entity_id for a in assessments)

    # Write normalized JSONL
    out_lines = [a.model_dump_json() for a in assessments]
    (DATA_DIR / "catalog_norm.jsonl").write_text("\n".join(out_lines), encoding="utf-8")

    # Write allowlist
    urls = sorted(list(allowed_urls(assessments)))
    (DATA_DIR / "allowed_urls.txt").write_text("\n".join(urls), encoding="utf-8")

    print(f"Normalized assessments: {len(assessments)}")
    print(f"Excluded non-individual items: {excluded}")
    print(f"Allowed URLs: {len(urls)}")
    # Spot-check test type distribution
    dist = {}
    for a in assessments:
        dist[a.test_type] = dist.get(a.test_type, 0) + 1
    print("test_type distribution:", dict(sorted(dist.items())))


if __name__ == "__main__":
    main()
