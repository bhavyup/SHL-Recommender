from __future__ import annotations

from fastapi import FastAPI
from app.api_schemas import ChatRequest, ChatResponse
from core.controller import handle_chat
from core.runtime import get_catalog_by_url, get_allowed_urls, get_retriever

app = FastAPI(title="SHL Conversational Recommender")

SAFE_CLARIFY_REPLY = (
    "To recommend SHL assessments from the catalog, what role is this for and which "
    "skills or traits matter most?"
)
SAFE_DATA_REPLY = (
    "Service data is not ready yet. Please try again shortly, or share the role and "
    "skills you want to assess."
)


@app.on_event("startup")
def startup_checks() -> None:
    try:
        get_catalog_by_url()
        get_allowed_urls()
        get_retriever()
    except Exception as exc:
        raise RuntimeError(
            "Missing or invalid data/index artifacts. Run catalog normalization and index build first."
        ) from exc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    try:
        out = handle_chat([m.model_dump() for m in req.messages])
    except Exception:
        return {
            "reply": SAFE_DATA_REPLY,
            "recommendations": [],
            "end_of_conversation": False,
        }

    # ensure keys always exist (hard-eval safety)
    out.setdefault("reply", "")
    out.setdefault("recommendations", [])
    out.setdefault("end_of_conversation", False)

    recs = out.get("recommendations") or []
    if not isinstance(recs, list):
        recs = []

    # Clamp to 0 or 1-10 items (never more than 10).
    if len(recs) > 10:
        recs = recs[:10]

    try:
        allowed = get_allowed_urls()
    except Exception:
        return {
            "reply": SAFE_DATA_REPLY,
            "recommendations": [],
            "end_of_conversation": False,
        }

    def is_valid_rec(r: object) -> bool:
        if not isinstance(r, dict):
            return False
        if not all(k in r for k in ("name", "url", "test_type")):
            return False
        if not isinstance(r["name"], str) or not isinstance(r["test_type"], str):
            return False
        url = str(r["url"])
        return url in allowed

    if any(not is_valid_rec(r) for r in recs):
        out["reply"] = SAFE_CLARIFY_REPLY
        out["recommendations"] = []
        out["end_of_conversation"] = False
        return out

    out["recommendations"] = recs
    if not out["recommendations"]:
        out["end_of_conversation"] = False
    return out
