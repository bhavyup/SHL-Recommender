from __future__ import annotations

import re
from typing import Dict, Set

ADD_RE = re.compile(r"\b(add|include|also)\b", re.I)
DROP_RE = re.compile(r"\b(drop|remove|exclude|without)\b", re.I)

SKILL_ALIASES = {
    "aws": "aws",
    "docker": "docker",
    "sql": "sql",
    "rest": "rest",
    "restful": "rest",
    "spring": "spring",
    "java": "java_adv",
    "excel": "excel",
    "word": "word",
}


def extract_skill_edits(text: str) -> Dict[str, Set[str]]:
    t = (text or "").lower()
    adds: Set[str] = set()
    drops: Set[str] = set()

    tokens = set(re.findall(r"[a-z0-9]+", t))
    mentioned = {SKILL_ALIASES[x] for x in tokens if x in SKILL_ALIASES}

    if not mentioned:
        return {"add": set(), "drop": set()}

    if ADD_RE.search(t):
        adds |= mentioned
    if DROP_RE.search(t):
        drops |= mentioned

    return {"add": adds, "drop": drops}
