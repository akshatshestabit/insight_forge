## Day 1 System Design: InsightForge

### Goals (Day 1)
- **Agent runtime**: async FastAPI `/chat` endpoint running a baseline ReAct loop with tool-use and full trace logging.
- **Multimodal ingestion**: process **1000+ documents** via distributed workers; extract and persist **text chunks**, **tables** (JSON + markdown), and **images/charts** (binary + metadata).
- **Storage**: local-first but production-shaped using **Postgres (metadata)** + **MinIO (S3-compatible object storage)**.
- **Orchestration**: queue-based distributed ingestion using **Celery + Redis**.
- **Observability**: job and run-level progress visible via API for a dashboard.

### Architecture Overview

```mermaid
flowchart LR
    client[Client] --> api[FastAPI]
    api --> chatRuntime[AgentRuntime]
    api --> ingestService[IngestService]
    ingestService --> minio[MinIO]
    ingestService --> redis[RedisBroker]
    redis --> celery[CeleryWorkers]
    celery --> parser[ParserLayer]
    parser --> artifactStore[ArtifactExtractor]
    artifactStore --> postgres[Postgres]
    artifactStore --> minio
    chatRuntime --> toolRegistry[ToolRegistry]
    chatRuntime --> traceStore[TraceStore]
    traceStore --> postgres
    chatRuntime --> retrieval[RAGLayer]
    retrieval --> postgres
```

### Key Components

#### FastAPI (API + Agent Runtime)
- **Responsibilities**
  - `/chat`: run agent loop; return answer + trace; persist trace to disk (Day 1) and later Postgres.
  - `/ingest`: accept uploaded documents; register metadata; store raw bytes to MinIO; enqueue Celery tasks.
  - `/ingest/{job_id}`: expose progress counts for dashboard polling.
- **Rationale**
  - Keeps request/response latency predictable while delegating heavy parsing to workers.
  - Allows future expansion to websockets/SSE for streaming progress and streaming chat tokens.

#### Celery + Redis (Distributed Ingestion)
- **Responsibilities**
  - One task per document run (`document_run_id`) for horizontal scaling.
  - Update run `status` + `stage` in Postgres (checkpointing).
  - Persist extracted artifacts into Postgres + MinIO.
- **Why Celery today**
  - Very fast to ship locally with Redis.
  - A good stepping stone to Kafka later (the task boundary remains the same).

#### Postgres (Metadata + Structured Artifacts)
Day 1 tables (baseline):
- `ingestion_jobs`: top-level batch job.
- `documents`: deduplicated documents by `sha256`.
- `document_runs`: per-job processing run with `status`, `stage`, `error`.
- `text_chunks`: extracted text chunks (page-aware).
- `tables`: extracted table artifacts (JSON + markdown).
- `images`: image/chart artifacts (MinIO key + metadata).

#### MinIO (Object Storage for Multimodal Artifacts)
- **Raw uploads**: `raw/{sha256}/{filename}`
- **Artifacts**: `artifacts/{document_run_id}/...`
- **Why object storage**
  - Cheap, scalable storage for large binaries (PDFs/images).
  - Decouples heavy binary blobs from relational DB.

### Ingestion Pipeline (Stages)
Each `DocumentRun` is processed in checkpointable stages:
- `queued`: run created and task enqueued
- `parsing`: download raw doc; parse layout/text/tables
- `extracting`: create structured artifacts (chunks/tables/images)
- `indexing`: placeholder hook (vector store later)
- `completed` / `failed`: terminal states with persisted `error`

### Idempotency + Failure Recovery

#### Idempotency key
- Primary dedupe is **document sha256** stored in `documents.sha256`.
- Uploading the same content into multiple jobs creates multiple `document_runs` but reuses the same `documents` row and raw object key.

#### Checkpointing
- `document_runs.status` and `document_runs.stage` are updated at each stage boundary.
- Retries can be configured so a rerun can resume from the last durable stage (Day 1 implementation sets stage boundaries and persists artifacts durably).

#### Failure handling
- Exceptions mark the run as `failed` and store a human-readable error string.
- Dashboard can surface failures via status counts.

### Multimodal Artifact Representation (Day 1)
- **Text chunks**: `text_chunks.content` with metadata (page, parser source).
- **Tables**: raw table rows in JSON (`tables.table_json`) + normalized markdown (`tables.table_markdown`).
- **Images/charts**: `images.s3_key` points to a PNG in MinIO; metadata stores page, bbox (optional), caption (optional).

Day 1 uses a simple baseline:
- PDF parsing with `pdfplumber`.
- Table extraction from `pdfplumber` where available.
- A preview image rendered via PyMuPDF as a placeholder for future bbox-aware image/chart cropping.

### Agent Runtime (Day 1)

#### Core loop
- ReAct-style loop with `max_steps` guardrail.
- Tool registry with three tools:
  - `web_search` (best-effort)
  - `calculator`
  - `file_reader` (safe path under project root)
- **Trace events captured**
  - user message, model responses, tool calls/results, final answer, errors

#### Model selection strategy
- Day 1 runs with:
  - **OpenAI** if `OPENAI_API_KEY` is set
  - otherwise a deterministic **Mock model** for local smoke checks

### API Contracts (Day 1)
- `POST /chat`
  - request: `{ session_id, message }`
  - response: `{ session_id, answer, trace: [...] }`
- `POST /ingest`
  - multipart upload: `files[]`
  - response: `{ job_id, status, runs: [{ run_id, task_id, filename }] }`
- `GET /ingest`
  - response: `{ jobs: [{ job_id, created_at, status, counts }] }`
- `GET /ingest/{job_id}`
  - response: `{ job_id, status, counts }`
- `GET /ingest/{job_id}/events`
  - server-sent events (SSE) with JSON snapshots (polling-like stream)

### Scaling Notes (1000+ docs)
Day 1 focuses on system properties that support scale even if you don’t actually run 1000 docs locally:
- **Per-document task granularity**: easy to parallelize across many worker processes/hosts.
- **Durable state**: status/stage persisted in Postgres.
- **Object storage**: avoids DB bloat and simplifies retries (raw bytes are stable).
- **Idempotency**: prevents duplicate storage for repeated uploads.

### Future Extensions (Day 2+)
- Replace the baseline parser with `Docling`/`Unstructured` behind the same parser interface.
- Add OCR fallback for scanned pages.
- Add true bbox-aware layout detection for figures/charts + caption generation with VLMs.
- Add embeddings + vector store for RAG retrieval.
- Split agent roles (planner/executor/reviewer) and/or multi-agent orchestration.

