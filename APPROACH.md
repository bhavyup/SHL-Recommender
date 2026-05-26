# SHL Conversational Recommender - Approach Memo

## 1) Problem and constraints
This system must return SHL catalog recommendations via a stateless `/chat` API. It must follow a strict response schema, avoid network or LLM calls at runtime, respect an 8-turn cap, and complete within 30 seconds. All recommendations must come from the provided SHL catalog and remain on the allowlist.
The API is stateless: each request carries the full conversation history and the service stores no per-conversation state. Responses always follow the required schema (`reply`, `recommendations`, `end_of_conversation`), with `recommendations=[]` during clarification/refusal and `1-10` items when committing to a shortlist.

## 2) Data
Input data is the provided JSON catalog. A normalization step validates schema, standardizes URLs, derives a compact `test_type`, and generates retrieval-friendly `doc_text`. An allowlist file is produced from normalized URLs and is enforced at runtime.

## 3) Retrieval
I use a hybrid retriever: BM25 lexical search plus dense embeddings (bge-small via fastembed) indexed in FAISS. Scores are min-max normalized per source and combined with a fixed weighted sum for stable ranking. Filters for key categories and job levels are applied post-retrieval. The hybrid approach raises recall for short queries while keeping deterministic ordering.
To avoid over-filtering, items with missing or empty `job_levels` are not excluded when job-level filters are applied.

## 4) Agent policy
The policy is rule-based and fully deterministic.
- Refuse only explicit prompt injection or legal/compliance advice requests; HIPAA context alone is not a refusal.
- Compare detection uses regex plus fuzzy name matching with aliases; the compare reply is grounded strictly in catalog fields (name, keys, duration, description, job levels, etc.).
- Clarification budget is capped at 2 questions to avoid stalling.
- Bundle-first shortcuts provide high-precision batteries for domains like healthcare admin, safety, graduate finance, sales reskill, and Excel/Word-heavy admin work.
- Refinement supports add/drop skills and category exclusions, applied to bundle or retrieval outputs.

## 5) Evaluation
Two harnesses are used:
- Replay of 10 public traces, reporting Mean Recall@10.
- Behavior probes to verify refusal logic, clarification flow, compare grounding, and HIPAA context handling.

| Metric | Before | After |
| --- | --- | --- |
| Mean Recall@10 (public traces) | 0.62 (retrieval-only baseline) | 0.909 (hybrid + bundles + policy) |
| Behavior probes | mixed | pass (incl. HIPAA context) |

## 6) Tradeoffs and fixes
- Overly broad refusal rules (HIPAA/compliance keywords) caused false refusals. Fixed by requiring explicit legal-advice patterns.
- Too much clarification reduced shortlist delivery. Fixed with a 2-question budget and bundle-first shortcuts.
- Pure retrieval missed expected batteries. Fixed with deterministic bundles and selection defaults.

## 7) Determinism and safety
Ordering is deterministic (BM25 + FAISS with fixed weighting; `add_urls()` inserts at front). Responses are fail-safe: recommendations are clamped to 10 and validated against the allowlist, with a safe clarification fallback if invalid data ever appears.
