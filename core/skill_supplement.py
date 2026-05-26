from __future__ import annotations

import re
from typing import List, Set


def detect_skills(text: str) -> Set[str]:
    t = (text or "").lower()
    found = set()
    if "aws" in t:
        found.add("aws")
    if "docker" in t:
        found.add("docker")
    if re.search(r"\bsql\b", t):
        found.add("sql")
    if "spring" in t:
        found.add("spring")
    if "rest api" in t or "restful" in t or re.search(r"\brest\b", t):
        found.add("rest")
    if "java" in t:
        found.add("java_adv")
    return found


def supplement_by_skills(
    user_text: str,
    retriever,
    existing: List[dict],
    max_add: int = 6,
) -> List[dict]:
    skills = detect_skills(user_text)
    if not skills:
        return existing

    seen_urls = {it["url"] for it in existing}
    added = 0
    out = list(existing)

    for key in skills:
        query = "java" if key == "java_adv" else key
        hits = retriever.search(
            query=query,
            k=3,
            filter_keys=["Knowledge & Skills"],
        )
        for h in hits:
            if h["url"] in seen_urls:
                continue
            out.append(h)
            seen_urls.add(h["url"])
            added += 1
            break
        if added >= max_add:
            break

    return out
