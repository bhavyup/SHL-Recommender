**Gaps / Risks To Consider**
- [DONE] No explicit 8-turn cap guard in code; behavior is controlled by clarification budget and tests, but there is no hard stop if a user keeps stalling: controller.py
- [DONE] Startup may trigger a model download via `TextEmbedding` if the embedding model is not cached, which can conflict with “no network at runtime” expectations in some environments: retrieval.py, Dockerfile
- [DONE] “Individual Test Solutions only” is assumed by the input catalog; there is no explicit filter in code if the raw file contains other products: catalog.py
- [DONE] Refusal coverage is heuristic; it captures common hiring-advice phrasing but could miss variants outside the current patterns: agent.py