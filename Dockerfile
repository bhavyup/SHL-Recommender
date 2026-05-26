FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN python -m scripts.build_index
RUN python -c "import json; from fastembed import TextEmbedding; meta=json.load(open('index/meta.json')); embedder=TextEmbedding(model_name=meta['embedding_model']); list(embedder.embed(['warmup']))"
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
