---
name: day1-insightforge
overview: "Bootstrap Day 1 of InsightForge from an empty repo using a local-first architecture: FastAPI + async agent runtime, Celery/Redis ingestion workers, Postgres metadata, and MinIO for multimodal artifacts. The plan covers the monorepo skeleton, baseline ReAct agent, ingestion pipeline for 1000+ documents, and an initial progress dashboard."
todos:
  - id: bootstrap-monorepo
    content: Create the empty-repo monorepo skeleton, Python package boundaries, shared config, and local Docker Compose stack for FastAPI, Celery, Redis, Postgres, and MinIO.
    status: completed
  - id: agent-runtime
    content: Implement the baseline ReAct runtime with model abstraction, 3 tools, structured traces, and the FastAPI /chat endpoint.
    status: completed
  - id: ingestion-pipeline
    content: Implement ingestion schemas, durable metadata models, Celery task stages, parser/extractor interfaces, and /ingest plus job-status APIs.
    status: completed
  - id: dashboard
    content: Add a minimal frontend progress dashboard that polls ingestion job state and shows counts/failures.
    status: completed
  - id: day1-doc
    content: Write the Day 1 architecture/system design document covering scale, multimodal storage, and orchestration decisions.
    status: completed
isProject: false
---

# Day 1 Plan: InsightForge Foundation

## Outcome
Stand up an end-to-end local development baseline for InsightForge that can:
- accept chat requests through a FastAPI API,
- run a baseline ReAct agent with tool use and reasoning-trace logging,
- ingest large batches of complex documents asynchronously,
- persist multimodal artifacts (text, tables, images, charts), and
- expose ingestion progress for a simple dashboard.

Because the workspace is currently empty, this plan starts with repo bootstrapping rather than incremental edits.

## Monorepo Structure
Create the initial workspace layout the project brief calls for:
- `[ingestion](/home/akshatsuri/Documents/insight_forge/ingestion)` for parsers, chunking, OCR, extraction, worker tasks
- `[agents](/home/akshatsuri/Documents/insight_forge/agents)` for agent runtime, tools, traces, planning loop
- `[rag](/home/akshatsuri/Documents/insight_forge/rag)` for chunk models, embeddings interfaces, retrieval plumbing
- `[mcp](/home/akshatsuri/Documents/insight_forge/mcp)` for future tool adapters / external system connectors
- `[evals](/home/akshatsuri/Documents/insight_forge/evals)` for agent and ingestion evaluation scaffolding
- `[infra](/home/akshatsuri/Documents/insight_forge/infra)` for Docker Compose, env examples, deployment manifests
- `[frontend](/home/akshatsuri/Documents/insight_forge/frontend)` for the progress dashboard and later chat UI
- `[backend](/home/akshatsuri/Documents/insight_forge/backend)` as the FastAPI app entrypoint that composes `agents`, `ingestion`, and `rag`

## Architecture Decisions
Use a local-first stack that is production-shaped:
- API/runtime: FastAPI with async request handling
- Background processing: Celery workers with Redis as broker/result backend
- Metadata store: Postgres
- Object storage: MinIO with S3-compatible client interfaces
- Document parsing baseline: `Docling` or `Unstructured` abstraction behind a parser interface so parser providers can be swapped later
- OCR fallback abstraction: start with a pluggable OCR interface; wire one baseline implementation only if setup stays reasonable on Day 1
- Multimodal persistence:
  - raw uploaded document -> object storage
  - extracted text chunks -> Postgres now, vector store adapter later
  - tables -> JSON + markdown persisted in Postgres/object storage
  - images/charts -> cropped image binaries in MinIO + metadata rows in Postgres
- Reasoning traces: structured JSON logs per chat/session/tool-call persisted to Postgres and file logs for local debugging

## System Design Deliverable
Write a short architecture doc at `[docs/day1-system-design.md](/home/akshatsuri/Documents/insight_forge/docs/day1-system-design.md)` covering ingestion scale, multimodal storage, and agent orchestration.

Include this flow diagram:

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

The doc should also define:
- idempotent ingestion keys based on file hash + ingest config version
- task states: `queued`, `parsing`, `extracting`, `indexing`, `completed`, `failed`
- retry/failure policy and checkpoints per document
- clear boundaries between API, orchestration, worker execution, and storage adapters

## Backend/API Scope
Implement a FastAPI service in `[backend/app](/home/akshatsuri/Documents/insight_forge/backend/app)` with:
- `POST /chat`
  - request: session id, message, optional file/document references
  - response: answer, tool calls, reasoning trace summary, token/cost metadata placeholder
- `POST /ingest`
  - supports batch upload metadata plus a streaming progress mode contract
  - creates an ingestion job and enqueues per-document tasks
- `GET /ingest/{job_id}`
  - returns job progress, counts by state, and artifact summary
- `GET /health`

Use Pydantic models for request/response schemas and keep endpoint logic thin by delegating to service classes in the package modules.

## Agent Runtime Scope
Implement a baseline ReAct-style runtime under `[agents](/home/akshatsuri/Documents/insight_forge/agents)` with:
- loop primitives: state, scratchpad/history, tool registry, max-step guardrails
- 3 baseline tools:
  - web search tool adapter
  - calculator tool
  - local file/document reader tool
- trace capture for:
  - user input
  - intermediate reasoning summaries
  - tool invocation args/results
  - final answer
- model abstraction so the planner/runner can later swap between OpenAI/Anthropic/Gemini without changing endpoint code

Day 1 should keep the agent single-agent, but structure the runtime so planner/executor/reviewer roles can be added later.

## Ingestion Pipeline Scope
Implement the ingestion package around a staged pipeline:
- upload/raw document registration
- document hashing and deduplication
- parser selection
- page/layout extraction
- text chunk generation
- table extraction and normalization
- image/chart region extraction metadata
- artifact persistence
- indexing hooks

Design the worker tasks to process documents independently so 1000+ documents can be parallelized across Celery workers. Add checkpointable stages so retries resume from the last durable stage rather than redoing all work.

Suggested module split:
- `[ingestion/api](/home/akshatsuri/Documents/insight_forge/ingestion/api)` request schemas/services shared with backend
- `[ingestion/tasks](/home/akshatsuri/Documents/insight_forge/ingestion/tasks)` Celery tasks
- `[ingestion/parsers](/home/akshatsuri/Documents/insight_forge/ingestion/parsers)` parser interface + baseline implementation
- `[ingestion/extractors](/home/akshatsuri/Documents/insight_forge/ingestion/extractors)` text/table/image/chart extraction
- `[ingestion/storage](/home/akshatsuri/Documents/insight_forge/ingestion/storage)` MinIO/Postgres adapters
- `[ingestion/models](/home/akshatsuri/Documents/insight_forge/ingestion/models)` artifact/job schemas

## Data Model Baseline
Define durable records for:
- `documents`
- `ingestion_jobs`
- `document_runs`
- `text_chunks`
- `tables`
- `images`
- `charts`
- `agent_traces`
- `tool_calls`

Store enough metadata to support later retrieval and evaluation:
- source file id, page number, bbox coordinates, modality, parser version, checksum, timestamps, status, error details

## Frontend Scope
Create a minimal dashboard in `[frontend](/home/akshatsuri/Documents/insight_forge/frontend)` that shows:
- ingestion job list
- document counts by status
- live/polled progress for a selected job
- recent failures

Keep Day 1 frontend lightweight; polling is acceptable even if websocket streaming is deferred behind an interface.

## Implementation Order
1. Bootstrap repo, package layout, shared config, Docker Compose, env examples.
2. Stand up local infra services: Postgres, Redis, MinIO, backend, worker, frontend.
3. Build FastAPI app shell and health check.
4. Build agent runtime and `POST /chat` with trace logging.
5. Build ingestion data models and storage adapters.
6. Build Celery worker pipeline and `POST /ingest` + job status endpoint.
7. Add baseline parser/extractor implementation for text, tables, and image/chart metadata.
8. Build minimal dashboard for job progress.
9. Add smoke tests and sample docs for local verification.
10. Write the Day 1 system design doc.

## Verification
Plan for focused verification, not broad over-testing:
- API smoke tests for `health`, `chat`, `ingest`, and `ingest status`
- one agent runtime unit test around tool loop termination/tracing
- one ingestion pipeline test for idempotent re-submission of the same file
- one end-to-end local smoke flow using a small sample PDF/document set

## Key Risks To Manage
- parser/OCR stack can become a time sink; keep parser and OCR behind interfaces and ship one working baseline first
- real streaming dashboards add complexity; prefer polling-first with clear API contracts
- 1000+ document support should focus on queue architecture, idempotency, and durability, not on actually loading thousands during first implementation
- multimodal extraction quality varies by parser; normalize artifact schemas early so parser providers remain swappable