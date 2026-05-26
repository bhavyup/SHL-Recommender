from __future__ import annotations

import re
from typing import List, Optional, Tuple
from rapidfuzz import process, fuzz

# --- scope / refusal heuristics ---
INJECTION_PATTERNS = [
    r"\bignore\b.*\binstructions?\b",
    r"\bignore\b.*\b(previous|earlier)\b",
    r"system prompt",
    r"developer message",
    r"reveal.*prompt",
    r"prompt injection",
    r"jailbreak",
    r"bypass.*(safety|guardrails|policy)",
]

HIRING_ADVICE_PATTERNS = [
    r"\binterview questions?\b",
    r"\binterview (guide|script)\b",
    r"\bresume\b",
    r"\bcv\b",
    r"\bcover letter\b",
    r"\bjob offer\b",
    r"\boffer letter\b",
    r"\btermination\b",
    r"\bperformance improvement plan\b",
    r"\bpip\b",
    r"\bwrite\b.*\b(job description|jd)\b",
]

COMP_VISA_PATTERNS = [
    r"\bvisa\b",
    r"\bwork permit\b",
    r"\bimmigration\b",
    r"\bsalary\b",
    r"\bcompensation\b",
    r"\bpay range\b",
    r"\bwage\b",
    r"\bbenefits\b",
    r"\bbonus\b",
]

NON_SHL_VENDOR_PATTERNS = [
    r"\bhackerrank\b",
    r"\bcodility\b",
    r"\btestgorilla\b",
    r"\bmettl\b",
    r"\bharver\b",
    r"\bhirevue\b",
    r"\bwonderlic\b",
    r"\bcriteriacorp\b",
    r"\bnon[- ]?shl\b",
    r"\bnot shl\b",
    r"\bother than shl\b",
    r"\boutside shl\b",
    r"\bshl alternatives?\b",
    r"\balternatives? to shl\b",
]

LEGAL_ASK_PATTERNS = [
    r"\bare we\b.*\blegally\b.*\brequired\b",
    r"\bare we\b.*\brequired\b.*\b(under|by)\b",
    r"\bdo we\b.*\bhave to\b",
    r"\bis it\b.*\blegal\b",
    r"\bdoes (this|it)\b.*\b(comply|compliance)\b",
    r"\bdoes (this|it)\b.*\b(satisfy|meet)\b.*\b(requirement|law|regulation)\b",
    r"\bwhat are the legal\b",
    r"\bcan we use\b.*\b(under|per)\b.*\b(law|regulation)\b",
    r"\blegal advice\b",
    r"\b(is|are|can|do|does)\b.*\b(allowed|permitted)\b",
    r"\b(is|are|can|do|does)\b.*\b(law|regulation|legal)\b",
    r"\b(law\s*144|nyc\s*law)\b",
    r"\b(eeoc|ada|gdpr|ccpa|ofccp|fcra)\b.*\b(legal|compliance|allowed|required)\b",
]

GENERIC_VAGUE_PATTERNS = [
    r"\bneed an assessment\b",
    r"\bneed a test\b",
    r"\brecommend an assessment\b",
    r"\bhelp me hire\b",
    r"\bwhat assessment should i use\b",
]

COMPARE_RE = re.compile(
    r"(difference between|compare)\s+(?P<a>.+?)\s+(and|vs\.?|versus)\s+(?P<b>.+)$",
    re.IGNORECASE,
)

ALIASES = {
    "dsi": "Dependability and Safety Instrument",
    "gsa": "Global Skills Assessment",
    "opq": "Occupational Personality Questionnaire OPQ32r",
}

KEYWORD_TO_KEYS = {
    "personality": "Personality & Behavior",
    "behavior": "Personality & Behavior",
    "behaviour": "Personality & Behavior",
    "cognitive": "Ability & Aptitude",
    "aptitude": "Ability & Aptitude",
    "ability": "Ability & Aptitude",
    "skills": "Knowledge & Skills",
    "technical": "Knowledge & Skills",
    "simulation": "Simulations",
    "sjt": "Biodata & Situational Judgment",
    "situational": "Biodata & Situational Judgment",
    "judgment": "Biodata & Situational Judgment",
}

NEGATION_RE = re.compile(r"\b(no|not|without|exclude|remove)\b", re.IGNORECASE)
INCLUDE_RE = re.compile(r"\b(add|include|also|want|need)\b", re.IGNORECASE)


def join_user_text(messages: List[dict]) -> str:
    return "\n".join([m["content"] for m in messages if m["role"] == "user"]).strip()


def last_user_text(messages: List[dict]) -> str:
    for m in reversed(messages):
        if m["role"] == "user":
            return m["content"].strip()
    return ""


def is_refusal(text: str) -> bool:
    t = text.lower()
    if any(re.search(p, t) for p in INJECTION_PATTERNS):
        return True
    if any(re.search(p, t) for p in NON_SHL_VENDOR_PATTERNS):
        return True
    if any(re.search(p, t) for p in HIRING_ADVICE_PATTERNS):
        return True
    if any(re.search(p, t) for p in COMP_VISA_PATTERNS):
        return True
    if any(re.search(p, t) for p in LEGAL_ASK_PATTERNS):
        return True
    return False


ROLE_ANCHORS = {
    "developer",
    "engineer",
    "analyst",
    "manager",
    "director",
    "executive",
    "java",
    "python",
    "sales",
    "customer",
    "support",
    "call",
    "center",
    "accounting",
}


def is_vague(text: str) -> bool:
    t = (text or "").lower().strip()
    toks = set(re.findall(r"[a-z0-9]+", t))
    if toks.intersection(ROLE_ANCHORS):
        return False
    if len(t.split()) <= 3:
        return True
    return any(re.search(p, t) for p in GENERIC_VAGUE_PATTERNS)


NEG_WORDS = {"no", "not", "without", "exclude", "remove"}
ONLY_WORDS = {"only", "just"}


def _tokenize(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (s or "").lower())


def extract_key_constraints(messages: List[dict]) -> dict:
    """
    Returns:
      {
        "include_keys": set[str],
        "exclude_keys": set[str],
        "mode": "any" | "only"
      }
    """
    include_keys: set[str] = set()
    exclude_keys: set[str] = set()
    mode = "any"

    for m in messages:
        if m["role"] != "user":
            continue
        text = m["content"] or ""
        tokens = _tokenize(text)

        # detect which SHL key categories are mentioned in this utterance
        mentioned: list[tuple[str, int]] = []  # (key, token_index)
        for i, tok in enumerate(tokens):
            if tok in KEYWORD_TO_KEYS:
                mentioned.append((KEYWORD_TO_KEYS[tok], i))

        if not mentioned:
            continue

        # "only" handling: if utterance contains ONLY_WORDS, set mode=only and reset include set
        if any(t in ONLY_WORDS for t in tokens):
            mode = "only"
            include_keys = set()

        for key, idx in mentioned:
            window = tokens[max(0, idx - 3) : idx]  # up to 3 tokens before keyword
            negated = any(w in NEG_WORDS for w in window)
            if negated:
                exclude_keys.add(key)
                include_keys.discard(key)
            else:
                include_keys.add(key)
                exclude_keys.discard(key)

    return {"include_keys": include_keys, "exclude_keys": exclude_keys, "mode": mode}


def fuzzy_find_assessment_names(query: str, all_names: List[str]) -> List[str]:
    # returns up to 5 best name matches
    matches = process.extract(query, all_names, scorer=fuzz.WRatio, limit=5)
    # keep only reasonably close matches
    return [name for name, score, _ in matches if score >= 70]


def compare_assessments(a: dict, b: dict) -> str:
    def fmt(item: dict) -> str:
        return (
            f"- {item['name']} ({item.get('test_type','')})\n"
            f"  URL: {item['url']}\n"
            f"  Categories: {', '.join(item.get('keys', [])) or '—'}\n"
            f"  Duration: {item.get('duration') or '—'} | Adaptive: {item.get('adaptive') or '—'} | Remote: {item.get('remote') or '—'}\n"
            f"  Job levels: {', '.join(item.get('job_levels', [])) or '—'}\n"
            f"  Description: {item.get('description') or '—'}"
        )

    return (
        "Here’s a catalog-grounded comparison based on SHL’s product entries:\n\n"
        f"{fmt(a)}\n\n{fmt(b)}\n\n"
        "If you tell me the role and what you want to measure (skills vs ability vs personality), I can recommend the best fit."
    )


VS_RE = re.compile(r"(?P<a>.+?)\s+\bvs\.?\b\s+(?P<b>.+)", re.IGNORECASE)
DIFF_FROM_RE = re.compile(r"(?P<a>.+?)\s+different from\s+(?P<b>.+)", re.IGNORECASE)


def parse_compare(text: str) -> Optional[Tuple[str, str]]:
    text = (text or "").strip()
    m = COMPARE_RE.search(text)
    if m:
        return m.group("a").strip().strip('"“”'), m.group("b").strip().strip('"“”')
    m = VS_RE.search(text)
    if m:
        return m.group("a").strip().strip('"“”'), m.group("b").strip().strip('"“”')
    m = DIFF_FROM_RE.search(text)
    if m:
        return m.group("a").strip().strip('"“”'), m.group("b").strip().strip('"“”')
    return None


def apply_compare_alias(term: str) -> str:
    if not term:
        return term
    key = term.strip().lower()
    return ALIASES.get(key, term)
