---
title: shl-recommender
emoji: 😻
colorFrom: gray
colorTo: red
sdk: docker
app_port: 8000
pinned: false
---

# SHL Conversational Recommender

A deterministic, stateless FastAPI service that recommends SHL assessments from the official catalog. The system clarifies vague requests, supports refinement and comparison, and always returns a strict schema compliant response.

## Key features
- Stateless `/chat` API with a required response schema.
- Hybrid retrieval (BM25 + FAISS embeddings) for stable, high-recall ranking.
- Rule-based policy for clarification, refinement, comparison, and refusal.
- Allowlist enforcement so recommendations always come from the catalog.
- Deterministic behavior suitable for automated evaluation.

## Repository layout
- `app/`: FastAPI app and Pydantic schemas.
- `core/`: retrieval, policy, state, bundles, and catalog normalization.
- `data/`: raw catalog, normalized catalog, allowlist.
- `index/`: FAISS + BM25 artifacts built from the normalized catalog.
- `scripts/`: catalog fetch/sanity checks/index builds and smoke tests.
- `eval/`: behavior probes and trace replay evaluation.
- `traces_md/`: public trace prompts for replay.
- `assignment/`: assignment instructions and task notes.

## Setup
Python 3.11 is recommended.

```powershell
python -m venv .venv
& .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Data and index artifacts
The repo already includes normalized data and an index. If you need to rebuild artifacts from scratch:

```powershell
python -m scripts.sanity_check_catalog
python -m scripts.build_index
```

Optional: re-fetch the catalog (only if you need to regenerate `data/catalog_raw.json`).

```powershell
python -m scripts.fetch_catalog
```

## Run the API
```powershell
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Health check
```powershell
python -c "import httpx; print(httpx.get('http://localhost:8000/health').json())"
```

Expected response:
```json
{"status": "ok"}
```

### Chat API schema
The API is stateless. Every request includes the full history.

Request:
```json
{
	"messages": [
		{"role": "user", "content": "Hiring a Java developer"},
		{"role": "assistant", "content": "What seniority level?"},
		{"role": "user", "content": "Mid-level"}
	]
}
```

Response:
```json
{
    "reply": "Here are 5 assessments that fit a mid-level Java developer.",
    "recommendations": [
        {"name": "Java 8 (New)", "url": "https://www.shl.com/...", "test_type": "K"}
    ],
    "end_of_conversation": false
}
```

Notes:
- `recommendations` is always a list (never null).
- It is empty while clarifying or refusing.
- It contains 1-10 items when committing to a shortlist.

## Evaluation and tests
Start the API in one terminal, then run the checks below in another.

Catalog and index sanity:
```powershell
python -m scripts.sanity_check_catalog
```

Basic API smoke tests:
```powershell
python -m scripts.smoke_test_api
```

Behavior probes (refusal, clarify, compare, refinement, HIPAA context):
```powershell
python -m eval.behavior_probes
```

Replay public traces (Recall@10):
```powershell
python -m eval.replay_traces
```

Optional retrieval diagnostics:
```powershell
python -m scripts.test_retrieval
```

## Docker
```powershell
docker build -t shl-recommender .
docker run --rm -p 8000:8000 shl-recommender
```

## Submission checklist
- `/health` returns `{"status":"ok"}` with HTTP 200.
- `/chat` always returns `reply`, `recommendations`, `end_of_conversation`.
- `recommendations` is never null and contains only allowlisted URLs.
- End-of-conversation is false when recommendations are empty.

## Notes on determinism and safety
Recommendations are derived only from the catalog allowlist. The system clamps any shortlist to 10 items and validates the shape of each recommendation before responding.

---
title: shl-recommender
sdk: docker
app_port: 8000
---

>>>>>>> 2f158aa (Initial commit for HF Spaces)
