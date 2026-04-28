# InsightForge

Day-wise build of an agentic, multimodal RAG system.

## Day 1 (local-first)

### Services
- **FastAPI**: `http://localhost:8000`
- **Frontend dashboard**: `http://localhost:5173`
- **MinIO console**: `http://localhost:9001`

### Quickstart

1) Copy env

```bash
cp .env.example .env
```

2) Start everything

```bash
docker compose -f infra/docker-compose.yml up --build
```

3) Health check

```bash
curl -s http://localhost:8000/health | jq .
```

### Endpoints (Day 1)
- `POST /chat`
- `POST /ingest`
- `GET /ingest/{job_id}`
- `GET /health`

### Agent runtime
- `/chat` now runs a LangGraph-based ReAct agent.
- Model provider is selected via env (`MODEL_PROVIDER` with OpenAI/Gemini/mock).

