from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Optional, Set, List

JOB_LEVEL_MAP = {
    "cxo": "Executive",
    "ceo": "Executive",
    "cto": "Executive",
    "cfo": "Executive",
    "executive": "Executive",
    "director": "Director",
    "vp": "Director",
    "vice": "Director",
    "senior": "Mid-Professional",  # heuristic; can be overridden by years/CXO/director
    "manager": "Manager",
    "supervisor": "Supervisor",
    "graduate": "Graduate",
    "entry": "Entry-Level",
    "junior": "Entry-Level",
    "intern": "Entry-Level",
}

PURPOSE_SELECTION = {
    "selection",
    "hire",
    "hiring",
    "recruit",
    "screen",
    "benchmark",
    "compare candidates",
}
PURPOSE_DEVELOPMENT = {
    "development",
    "develop",
    "coaching",
    "feedback",
    "360",
    "growth",
    "report",
}

ROLE_ANCHORS = {
    "developer",
    "engineer",
    "analyst",
    "sales",
    "customer",
    "support",
    "call",
    "center",
    "accounting",
    "operator",
    "plant",
    "facility",
    "admin",
    "assistant",
    "healthcare",
    "bilingual",
}


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _extract_years(text: str) -> Optional[int]:
    m = re.search(r"(\d+)\s*\+?\s*(years|yrs)", (text or "").lower())
    if not m:
        return None
    try:
        return int(m.group(1))
    except:
        return None


@dataclass
class State:
    raw_user_text: str
    include_keys: Set[str] = field(default_factory=set)
    exclude_keys: Set[str] = field(default_factory=set)
    key_mode: str = "any"  # "any" | "only"

    job_levels: Set[str] = field(default_factory=set)
    purpose: str = "unknown"  # "selection" | "development" | "unknown"

    has_role_anchor: bool = False


def infer_purpose(text: str) -> str:
    t = (text or "").lower()
    if any(p in t for p in PURPOSE_SELECTION):
        return "selection"
    if any(p in t for p in PURPOSE_DEVELOPMENT):
        return "development"
    return "unknown"


def infer_job_levels(text: str) -> Set[str]:
    toks = _tokens(text)
    out: Set[str] = set()

    # keyword mapping
    for tok in toks:
        if tok in JOB_LEVEL_MAP:
            out.add(JOB_LEVEL_MAP[tok])

    # years heuristic
    yrs = _extract_years(text)
    if yrs is not None:
        if yrs >= 15:
            out.update({"Executive", "Director"})
        elif yrs >= 8:
            out.add("Manager")
        elif yrs >= 3:
            out.add("Mid-Professional")
        else:
            out.add("Entry-Level")

    return out


def has_role_anchor(text: str) -> bool:
    t = (text or "").lower()
    # If they say they are hiring/screening, we have enough to attempt retrieval immediately.
    if re.search(
        r"\b(hiring|hire|recruit|recruiting|screen|screening|shortlist|candidates)\b",
        t,
    ):
        return True
    toks = set(_tokens(text))
    return bool(toks.intersection(ROLE_ANCHORS))
