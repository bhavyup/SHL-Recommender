from __future__ import annotations

from typing import Dict, List, Tuple
from core.schemas import RawCatalogItem, Assessment

# Map SHL "keys" (categories) to a compact test_type string.
# The assignment example uses single-letter codes; we'll follow that.
KEY_TO_TEST_TYPE = {
    "Knowledge & Skills": "K",
    "Personality & Behavior": "P",
    "Ability & Aptitude": "A",
    "Simulations": "S",
    "Biodata & Situational Judgment": "B",
    "Assessment Exercises": "E",
    "Competencies": "C",
    "Development & 360": "D",
}

# When multiple keys exist, pick the highest-priority type deterministically.
TEST_TYPE_PRIORITY = ["S", "K", "A", "P", "B", "E", "C", "D"]

NON_TEST_KEYS = {
    "Development & 360",
    "Assessment Exercises",
}

NON_TEST_NAME_TOKENS_UNTIMED = (
    "guide",
    "cards",
    "profiler",
    "feedback",
    "profile",
    "report",
    "framework",
    "360",
)

INVALID_DURATION_VALUES = {
    "",
    "variable",
    "n/a",
    "na",
    "tbd",
    "unknown",
}


def derive_test_type(keys: List[str]) -> str:
    mapped = [KEY_TO_TEST_TYPE.get(k) for k in keys if KEY_TO_TEST_TYPE.get(k)]
    if not mapped:
        return "U"  # Unknown (still allowed as a string, but we'll try to avoid it)
    for t in TEST_TYPE_PRIORITY:
        if t in mapped:
            return t
    return mapped[0]


def build_doc_text(
    name: str,
    description: str,
    keys: List[str],
    job_levels: List[str],
    languages: List[str],
    duration: str,
    remote: str | None,
    adaptive: str | None,
) -> str:
    parts = [
        f"Name: {name}",
        f"Description: {description or ''}".strip(),
        f"Categories: {', '.join(keys) if keys else ''}".strip(),
        f"Job levels: {', '.join(job_levels) if job_levels else ''}".strip(),
        f"Languages: {', '.join(languages) if languages else ''}".strip(),
        f"Duration: {duration or ''}".strip(),
        f"Remote: {remote or ''}".strip(),
        f"Adaptive: {adaptive or ''}".strip(),
    ]
    # Keep it compact but retrieval-friendly
    return "\n".join([p for p in parts if p and not p.endswith(":")])


def is_individual_test(item: RawCatalogItem) -> bool:
    duration = (item.duration or "").strip()
    duration_l = duration.lower()
    if duration_l in INVALID_DURATION_VALUES:
        return False
    if set(item.keys or []).intersection(NON_TEST_KEYS):
        return False

    if duration_l in {"untimed", "-"}:
        name_l = item.name.lower()
        if any(tok in name_l for tok in NON_TEST_NAME_TOKENS_UNTIMED):
            return False

    return True


def normalize_catalog(
    raw_items: List[dict],
) -> Tuple[List[Assessment], Dict[str, Assessment]]:
    parsed = [RawCatalogItem.model_validate(x) for x in raw_items]
    parsed = [item for item in parsed if is_individual_test(item)]

    norm: List[Assessment] = []
    by_url: Dict[str, Assessment] = {}

    for item in parsed:
        url = str(item.link).strip()
        test_type = derive_test_type(item.keys)

        a = Assessment(
            entity_id=item.entity_id,
            name=item.name.strip(),
            url=item.link,
            description=(item.description or "").strip(),
            keys=item.keys or [],
            job_levels=item.job_levels or [],
            languages=item.languages or [],
            duration=(item.duration or "").strip(),
            remote=item.remote,
            adaptive=item.adaptive,
            test_type=test_type,
            doc_text=build_doc_text(
                item.name,
                item.description,
                item.keys,
                item.job_levels,
                item.languages,
                item.duration,
                item.remote,
                item.adaptive,
            ),
        )

        # Deduplicate by canonical URL (last write wins, but should be identical)
        by_url[url] = a

    norm = list(by_url.values())
    return norm, by_url


def allowed_urls(assessments: List[Assessment]) -> set[str]:
    return set(str(a.url) for a in assessments)
