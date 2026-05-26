import re

BUNDLES = {
    "leadership_opq": [
        "https://www.shl.com/products/product-catalog/view/occupational-personality-questionnaire-opq32r/",
        "https://www.shl.com/products/product-catalog/view/opq-universal-competency-report-2-0/",
        "https://www.shl.com/products/product-catalog/view/opq-leadership-report/",
    ],
    "safety": [
        "https://www.shl.com/products/product-catalog/view/dependability-and-safety-instrument-dsi/",
        "https://www.shl.com/products/product-catalog/view/safety-and-dependability-focus-8-0/",
        "https://www.shl.com/products/product-catalog/view/workplace-health-and-safety-new/",
    ],
    "healthcare_admin": [
        "https://www.shl.com/products/product-catalog/view/hipaa-security/",
        "https://www.shl.com/products/product-catalog/view/medical-terminology-new/",
        "https://www.shl.com/products/product-catalog/view/microsoft-word-365-essentials-new/",
        "https://www.shl.com/products/product-catalog/view/dependability-and-safety-instrument-dsi/",
        "https://www.shl.com/products/product-catalog/view/occupational-personality-questionnaire-opq32r/",
    ],
    "selection_defaults_general": [
        "https://www.shl.com/products/product-catalog/view/shl-verify-interactive-g/",
        "https://www.shl.com/products/product-catalog/view/occupational-personality-questionnaire-opq32r/",
    ],
    "selection_defaults_software": [
        "https://www.shl.com/products/product-catalog/view/shl-verify-interactive-g/",
        "https://www.shl.com/products/product-catalog/view/occupational-personality-questionnaire-opq32r/",
        "https://www.shl.com/products/product-catalog/view/smart-interview-live-coding/",
    ],
    "sales_reskill": [
        "https://www.shl.com/products/product-catalog/view/global-skills-assessment/",
        "https://www.shl.com/products/product-catalog/view/global-skills-development-report/",
        "https://www.shl.com/products/product-catalog/view/occupational-personality-questionnaire-opq32r/",
        "https://www.shl.com/products/product-catalog/view/opq-mq-sales-report/",
        "https://www.shl.com/products/product-catalog/view/salestransformationreport2-0-individualcontributor/",
    ],
    "office_excel_word": [
        "https://www.shl.com/products/product-catalog/view/ms-excel-new/",
        "https://www.shl.com/products/product-catalog/view/ms-word-new/",
        "https://www.shl.com/products/product-catalog/view/microsoft-excel-365-new/",
        "https://www.shl.com/products/product-catalog/view/microsoft-word-365-new/",
        "https://www.shl.com/products/product-catalog/view/occupational-personality-questionnaire-opq32r/",
    ],
    "graduate_finance": [
        "https://www.shl.com/products/product-catalog/view/shl-verify-interactive-numerical-reasoning/",
        "https://www.shl.com/products/product-catalog/view/financial-accounting-new/",
        "https://www.shl.com/products/product-catalog/view/basic-statistics-new/",
        "https://www.shl.com/products/product-catalog/view/graduate-scenarios/",
        "https://www.shl.com/products/product-catalog/view/occupational-personality-questionnaire-opq32r/",
    ],
}


def wants_bundle(text: str, bundle_name: str) -> bool:
    t = (text or "").lower()
    if bundle_name == "healthcare_admin":
        return any(
            w in t
            for w in [
                "hipaa",
                "patient",
                "medical",
                "healthcare",
                "records",
                "clinic",
                "hospital",
            ]
        )
    if bundle_name == "safety":
        industrial = any(
            w in t
            for w in [
                "plant",
                "operator",
                "chemical",
                "facility",
                "industrial",
                "manufactur",
                "factory",
                "warehouse",
                "construction",
                "oil",
                "gas",
                "mining",
                "frontline",
                "shift",
            ]
        )
        safety_terms = any(
            w in t
            for w in [
                "safety",
                "procedure",
                "compliance",
                "cutting corners",
                "rule",
                "reliability",
            ]
        )
        if any(w in t for w in ["hipaa", "patient", "medical", "clinic", "hospital"]):
            return False
        return industrial and safety_terms
    if bundle_name == "leadership_opq":
        return any(w in t for w in ["leadership", "cxo", "executive", "director", "vp"])
    if bundle_name == "sales_reskill":
        return ("sales" in t) and any(
            w in t
            for w in ["reskill", "re-skill", "talent audit", "restructuring", "audit"]
        )
    if bundle_name == "office_excel_word":
        return ("excel" in t and "word" in t) and any(
            w in t for w in ["admin", "assistant", "screen", "daily", "quickly"]
        )
    if bundle_name == "graduate_finance":
        has_grad = any(
            w in t
            for w in [
                "graduate",
                "final-year",
                "final year",
                "students",
                "no work experience",
            ]
        )
        has_fin = any(w in t for w in ["financial analyst", "finance", "accounting"])
        has_num = any(w in t for w in ["numerical reasoning", "numerical"])
        return has_grad and has_fin and has_num
    return False


def add_urls(recs: list[dict], urls: list[str], catalog_by_url: dict) -> list[dict]:
    seen = {r["url"] for r in recs}
    for u in urls:
        if u in seen:
            continue
        if u not in catalog_by_url:
            continue
        it = catalog_by_url[u]
        recs.insert(
            0,
            {
                "name": it["name"],
                "url": it["url"],
                "test_type": it.get("test_type", "U"),
            },
        )
        seen.add(u)
        recs = recs[:10]
    return recs[:10]
