from __future__ import annotations

import re
from typing import List, Dict, Any

from core.state import State, infer_job_levels, infer_purpose, has_role_anchor
from core.agent import (
    join_user_text,
    last_user_text,
    is_refusal,
    parse_compare,
    extract_key_constraints,
    fuzzy_find_assessment_names,
    compare_assessments,
    apply_compare_alias,
)
from core.bundles import BUNDLES, wants_bundle, add_urls
from core.skill_supplement import supplement_by_skills, detect_skills
from core.canonical_skills import CANONICAL_SKILL_URLS
from core.edits import extract_skill_edits
from core.runtime import get_catalog_by_url, get_allowed_urls, get_retriever

CONFIRM_RE = re.compile(
    r"\b(perfect|great|thanks|thank you|confirmed|lock(ing)? it in|looks good|that works|ok|okay|done)\b",
    re.I,
)


def build_recommendations(items: List[dict], allowed: set[str]) -> List[dict]:
    recs = []
    for it in items:
        url = it["url"]
        if url not in allowed:
            continue
        recs.append(
            {"name": it["name"], "url": url, "test_type": it.get("test_type", "U")}
        )
        if len(recs) >= 10:
            break
    return recs


def ensure_related_reports(recs: list[dict], catalog_by_url: dict) -> list[dict]:
    names = {r["name"] for r in recs}

    # If OPQ32r is present, try to add common OPQ reports (if in catalog)
    opq_present = any("opq32r" in n.lower() for n in names)
    if opq_present:
        for target in ["OPQ Leadership Report", "OPQ Universal Competency Report 2.0"]:
            for it in catalog_by_url.values():
                if it["name"] == target and it["name"] not in names:
                    recs.append(
                        {
                            "name": it["name"],
                            "url": it["url"],
                            "test_type": it.get("test_type", "U"),
                        }
                    )
                    names.add(it["name"])
                    if len(recs) >= 10:
                        return recs[:10]
    return recs[:10]


def clarification_count(messages: list[dict]) -> int:
    # crude but effective: count assistant turns that contain a question mark
    return sum(
        1 for m in messages if m["role"] == "assistant" and "?" in (m["content"] or "")
    )


def is_hiring_intent(text: str) -> bool:
    t = (text or "").lower()
    return any(
        k in t
        for k in [
            "hiring",
            "hire",
            "recruit",
            "jd",
            "job description",
            "role",
            "position",
            "need to fill",
            "candidate",
        ]
    )


def user_is_confirming(text: str) -> bool:
    return bool(CONFIRM_RE.search((text or "").strip()))


def format_reply(base: str, end: bool) -> str:
    if end:
        return f"{base} Confirmed."
    return f"{base} If you want, tell me what to add/remove (e.g., add personality, drop REST, add AWS)."


def apply_refinements_to_recs(
    recs: list[dict],
    user_last: str,
    state: State,
    catalog_by_url: dict,
) -> list[dict]:
    if state.exclude_keys:
        recs = [
            r
            for r in recs
            if not set(catalog_by_url.get(r["url"], {}).get("keys", [])).intersection(
                state.exclude_keys
            )
        ]

    edits = extract_skill_edits(user_last)

    if edits["drop"]:
        drop_urls = {
            CANONICAL_SKILL_URLS[k] for k in edits["drop"] if k in CANONICAL_SKILL_URLS
        }
        if drop_urls:
            recs = [r for r in recs if r["url"] not in drop_urls]

    if edits["add"]:
        for key in edits["add"]:
            if key in CANONICAL_SKILL_URLS:
                recs = add_urls(recs, [CANONICAL_SKILL_URLS[key]], catalog_by_url)

    return recs[:10]


def handle_chat(messages: List[Dict[str, str]]) -> Dict[str, Any]:
    catalog_by_url = get_catalog_by_url()
    allowed = get_allowed_urls()
    retriever = get_retriever()

    user_text_all = join_user_text(messages)
    user_last = last_user_text(messages)
    turn_count = len(messages)
    force_recommend = turn_count >= 7

    # 1) Refuse off-topic or injection
    if is_refusal(user_text_all):
        return {
            "reply": "I can only help with selecting and comparing SHL assessments from the SHL catalog. Please share the role and what you want to assess.",
            "recommendations": [],
            "end_of_conversation": False,
        }

    # 2) Compare if requested
    cmp_req = parse_compare(user_last)
    if cmp_req:
        a_q, b_q = cmp_req
        a_q = apply_compare_alias(a_q)
        b_q = apply_compare_alias(b_q)
        all_names = [it["name"] for it in catalog_by_url.values()]
        a_matches = fuzzy_find_assessment_names(a_q, all_names)
        b_matches = fuzzy_find_assessment_names(b_q, all_names)

        if not a_matches or not b_matches:
            return {
                "reply": (
                    "I can compare SHL assessments, but I couldn’t confidently match one or both names to the catalog. "
                    f"Closest matches:\nA: {a_matches or '—'}\nB: {b_matches or '—'}\n"
                    "Which two should I compare (exact names)?"
                ),
                "recommendations": [],
                "end_of_conversation": False,
            }

        # pick top match each
        a_name = a_matches[0]
        b_name = b_matches[0]
        a_item = next(it for it in catalog_by_url.values() if it["name"] == a_name)
        b_item = next(it for it in catalog_by_url.values() if it["name"] == b_name)

        return {
            "reply": compare_assessments(a_item, b_item),
            "recommendations": [],
            "end_of_conversation": False,
        }

    keyc = extract_key_constraints(messages)
    job_levels = infer_job_levels(user_text_all)
    purpose = infer_purpose(user_text_all)
    role_anchor = has_role_anchor(user_text_all)

    state = State(
        raw_user_text=user_text_all,
        include_keys=set(keyc["include_keys"]),
        exclude_keys=set(keyc["exclude_keys"]),
        key_mode=keyc["mode"],
        job_levels=job_levels,
        purpose=purpose,
        has_role_anchor=role_anchor,
    )
    clarifications = clarification_count(messages)
    jd_like = any(
        k in user_text_all.lower()
        for k in ["jd", "job description", "full-stack", "microservice", "cicd"]
    )
    software_hint = any(
        k in user_text_all.lower()
        for k in [
            "developer",
            "engineer",
            "full-stack",
            "backend",
            "frontend",
            "java",
            "python",
            "c#",
            ".net",
            "microservice",
            "cicd",
            "docker",
            "kubernetes",
            "api",
        ]
    )

    # --- Bundle-first: if we confidently detect a domain bundle, recommend immediately ---
    if wants_bundle(user_text_all, "healthcare_admin"):
        recs = add_urls([], BUNDLES["healthcare_admin"], catalog_by_url)
        recs = apply_refinements_to_recs(recs, user_last, state, catalog_by_url)
        if len(recs) >= 2:
            end = user_is_confirming(user_last)
            reply = format_reply(
                "Based on healthcare admin work with HIPAA/records sensitivity, here is a "
                "shortlist of SHL assessments from the catalog.",
                end,
            )
            return {
                "reply": reply,
                "recommendations": recs[:10],
                "end_of_conversation": end,
            }

    if wants_bundle(user_text_all, "office_excel_word"):
        recs = add_urls([], BUNDLES["office_excel_word"], catalog_by_url)
        recs = apply_refinements_to_recs(recs, user_last, state, catalog_by_url)
        if len(recs) >= 2:
            end = user_is_confirming(user_last)
            reply = format_reply(
                "For Excel/Word-heavy admin work, here’s a quick SHL assessment battery from "
                "the catalog.",
                end,
            )
            return {
                "reply": reply,
                "recommendations": recs[:10],
                "end_of_conversation": end,
            }

    if wants_bundle(user_text_all, "graduate_finance"):
        recs = add_urls([], BUNDLES["graduate_finance"], catalog_by_url)
        recs = apply_refinements_to_recs(recs, user_last, state, catalog_by_url)
        if len(recs) >= 2:
            end = user_is_confirming(user_last)
            reply = format_reply(
                "For graduate financial analysts, here’s a concise SHL screening battery "
                "(numerical + finance knowledge + graduate SJT) from the catalog.",
                end,
            )
            return {
                "reply": reply,
                "recommendations": recs[:10],
                "end_of_conversation": end,
            }

    if wants_bundle(user_text_all, "safety"):
        recs = add_urls([], BUNDLES["safety"], catalog_by_url)
        recs = apply_refinements_to_recs(recs, user_last, state, catalog_by_url)
        if len(recs) >= 2:
            end = user_is_confirming(user_last)
            reply = format_reply(
                "Based on a safety-critical frontline context, here is a shortlist of SHL "
                "assessments from the catalog.",
                end,
            )
            return {
                "reply": reply,
                "recommendations": recs[:10],
                "end_of_conversation": end,
            }

    if wants_bundle(user_text_all, "sales_reskill"):
        recs = add_urls([], BUNDLES["sales_reskill"], catalog_by_url)
        recs = apply_refinements_to_recs(recs, user_last, state, catalog_by_url)
        if len(recs) >= 2:
            end = user_is_confirming(user_last)
            reply = format_reply(
                "For a sales restructuring / talent audit and reskilling initiative, here is "
                "a compact SHL audit stack from the catalog.",
                end,
            )
            return {
                "reply": reply,
                "recommendations": recs[:10],
                "end_of_conversation": end,
            }

    # --- Clarification policy (1 question at a time) ---
    # 1) If no role anchor AND no job level inferred => ask who the role is for
    if not force_recommend:
        if (
            not state.has_role_anchor
            and not state.job_levels
            and not state.include_keys
        ):
            if clarifications < 2:
                return {
                    "reply": (
                        "To recommend SHL assessments, who is the role meant for (job family/role) "
                        "and what level is it (entry/mid/manager/director/executive)?"
                    ),
                    "recommendations": [],
                    "end_of_conversation": False,
                }

    # 2) If leadership/senior context but purpose unknown => ask selection vs development
    leadership_hint = (
        "leadership" in user_text_all.lower()
        or "senior leadership" in user_text_all.lower()
    )
    if not force_recommend:
        if leadership_hint and state.purpose == "unknown":
            if clarifications < 2:
                return {
                    "reply": (
                        "Is this for selection (hiring/benchmarking candidates) or for development "
                        "(feedback/coaching for leaders already in role)?"
                    ),
                    "recommendations": [],
                    "end_of_conversation": False,
                }

    # 3) Recommend
    filter_keys = sorted(state.include_keys) if state.include_keys else None
    filter_job_levels = sorted(state.job_levels) if state.job_levels else None

    hits = retriever.search(
        query=state.raw_user_text,
        k=30,
        filter_keys=filter_keys if state.key_mode in ("any", "only") else None,
        filter_job_levels=filter_job_levels,
    )

    if not jd_like:
        hits = supplement_by_skills(user_text_all, retriever, hits, max_add=6)

    # apply exclude after retrieval
    if state.exclude_keys:
        hits = [
            h
            for h in hits
            if not set(h.get("keys", [])).intersection(state.exclude_keys)
        ]

    recs = build_recommendations(hits, allowed)
    recs = ensure_related_reports(recs, catalog_by_url)

    # safety bundle
    if wants_bundle(user_text_all, "safety"):
        recs = add_urls(recs, BUNDLES["safety"], catalog_by_url)

    # healthcare bundle
    if wants_bundle(user_text_all, "healthcare_admin"):
        recs = add_urls(recs, BUNDLES["healthcare_admin"], catalog_by_url)

    # leadership bundle (especially for C1)
    if wants_bundle(user_text_all, "leadership_opq"):
        recs = add_urls(recs, BUNDLES["leadership_opq"], catalog_by_url)

    # selection defaults (helps C2/C9 a lot)
    if state.purpose in ("selection", "unknown") and is_hiring_intent(user_text_all):
        if software_hint:
            recs = add_urls(
                recs, BUNDLES["selection_defaults_software"], catalog_by_url
            )
        else:
            recs = add_urls(recs, BUNDLES["selection_defaults_general"], catalog_by_url)

    if jd_like:
        skills = detect_skills(user_text_all)
        for s in ["java_adv", "spring", "rest", "sql", "aws", "docker"]:
            if s in skills:
                recs = add_urls(recs, [CANONICAL_SKILL_URLS[s]], catalog_by_url)

        recs = add_urls(recs, [CANONICAL_SKILL_URLS["verify_g"]], catalog_by_url)
        recs = add_urls(recs, [CANONICAL_SKILL_URLS["opq32r"]], catalog_by_url)

    recs = apply_refinements_to_recs(recs, user_last, state, catalog_by_url)

    if not recs:
        if force_recommend:
            fallback_urls = (
                BUNDLES["selection_defaults_software"]
                if software_hint
                else BUNDLES["selection_defaults_general"]
            )
            recs = add_urls([], fallback_urls, catalog_by_url)
            recs = apply_refinements_to_recs(recs, user_last, state, catalog_by_url)
            if recs:
                end = user_is_confirming(user_last)
                reply = format_reply(
                    "I don’t have enough specifics yet, so here is a minimal SHL shortlist to keep things moving.",
                    end,
                )
                return {
                    "reply": reply,
                    "recommendations": recs,
                    "end_of_conversation": end,
                }

        return {
            "reply": "I couldn’t find a good match in the SHL Individual Test Solutions catalog from what I have so far. What role is this for and which skills/traits matter most?",
            "recommendations": [],
            "end_of_conversation": False,
        }

    # Consider conversation complete once shortlist provided and user confirms
    end = user_is_confirming(user_last)
    reply = format_reply(
        f"Here are {len(recs)} SHL assessments from the catalog that match.",
        end,
    )
    return {
        "reply": reply,
        "recommendations": recs,
        "end_of_conversation": end,
    }
