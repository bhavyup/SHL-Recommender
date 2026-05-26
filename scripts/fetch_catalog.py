import json
import httpx
from core.paths import DATA_DIR

CATALOG_URL = (
    "https://tcp-us-prod-rnd.shl.com/voiceRater/shl-ai-hiring/shl_product_catalog.json"
)


def main():
    out = DATA_DIR
    out.mkdir(parents=True, exist_ok=True)

    r = httpx.get(CATALOG_URL, timeout=60.0)
    r.raise_for_status()

    try:
        data = r.json()
    except json.JSONDecodeError:
        # Allow control characters in the response payload.
        data = json.loads(r.text, strict=False)
    assert isinstance(data, list), "Expected a top-level JSON array"

    out_file = out / "catalog_raw.json"
    out_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Saved {len(data)} items to {out_file}")


if __name__ == "__main__":
    main()
