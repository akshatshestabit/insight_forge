from __future__ import annotations

import io
import uuid

import fitz  # PyMuPDF
from sqlalchemy import select

from backend.app.core.settings import settings
from backend.app.db.models import Document, DocumentRun, ImageArtifact, RunStatus, TableArtifact, TextChunk
from ingestion.extractors.chunking import chunk_text
from ingestion.extractors.tables import table_to_markdown
from ingestion.parsers.pdfplumber_parser import parse_pdf
from ingestion.storage.db_sync import SyncSessionLocal
from ingestion.storage.s3_client import get_bytes, put_bytes
from ingestion.tasks.celery_app import celery_app


@celery_app.task(name="ingestion.ping")
def ping() -> str:
    return "pong"


@celery_app.task(name="ingestion.process_document")
def process_document(run_id: str) -> str:
    run_uuid = uuid.UUID(run_id)
    with SyncSessionLocal() as db:
        run = db.execute(select(DocumentRun).where(DocumentRun.id == run_uuid)).scalar_one()
        doc = db.execute(select(Document).where(Document.id == run.document_id)).scalar_one()

        try:
            run.status = RunStatus.parsing
            run.stage = "parsing"
            db.commit()

            raw = get_bytes(bucket=settings.s3_bucket_raw, key=doc.raw_s3_key)

            parsed = parse_pdf(raw) if (doc.content_type or "").lower().endswith("pdf") or doc.filename.lower().endswith(".pdf") else None

            run.status = RunStatus.extracting
            run.stage = "extracting"
            db.commit()

            if parsed:
                for page, text in parsed.pages_text:
                    for c in chunk_text(text):
                        db.add(TextChunk(run_id=run.id, page=page, content=c, meta={"source": "pdfplumber"}))

                for page, tables in parsed.pages_tables:
                    for t in tables:
                        md = table_to_markdown(t)
                        db.add(TableArtifact(run_id=run.id, page=page, table_json={"rows": t}, table_markdown=md))

                # store a simple page-1 preview as an image artifact (placeholder for bbox extraction)
                pdf = fitz.open(stream=io.BytesIO(raw), filetype="pdf")
                page0 = pdf.load_page(0)
                pix = page0.get_pixmap(dpi=140)
                img_bytes = pix.tobytes("png")
                s3_key = f"artifacts/{run.id}/page_1_preview.png"
                put_bytes(bucket=settings.s3_bucket_artifacts, key=s3_key, data=img_bytes, content_type="image/png")
                db.add(ImageArtifact(run_id=run.id, page=1, bbox=None, caption="Page 1 preview", s3_key=s3_key))
            else:
                # fallback: store raw bytes size as a single text chunk marker
                db.add(TextChunk(run_id=run.id, page=None, content=f"[non-pdf] bytes={len(raw)}", meta={"source": "raw"}))

            run.status = RunStatus.indexing
            run.stage = "indexing"
            db.commit()

            # Day 1 indexing hook placeholder (vector store integration later)

            run.status = RunStatus.completed
            run.stage = "completed"
            db.commit()
            return "ok"
        except Exception as e:
            run.status = RunStatus.failed
            run.stage = "failed"
            run.error = str(e)
            db.commit()
            raise

