from __future__ import annotations

import hashlib
import uuid

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.settings import settings
from backend.app.db.models import Document, DocumentRun, IngestionJob, RunStatus
from ingestion.storage.s3_client import put_bytes
from ingestion.tasks.tasks import process_document


async def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class IngestService:
    async def create_job(self, db: AsyncSession) -> IngestionJob:
        job = IngestionJob(status="queued")
        db.add(job)
        await db.commit()
        await db.refresh(job)
        return job

    async def register_document(
        self, db: AsyncSession, *, filename: str, content_type: str, content: bytes, job_id: uuid.UUID
    ) -> DocumentRun:
        sha = await _sha256_bytes(content)
        existing = (await db.execute(select(Document).where(Document.sha256 == sha))).scalar_one_or_none()

        if existing is None:
            raw_key = f"raw/{sha}/{filename}"
            put_bytes(bucket=settings.s3_bucket_raw, key=raw_key, data=content, content_type=content_type)
            doc = Document(sha256=sha, filename=filename, content_type=content_type, raw_s3_key=raw_key)
            db.add(doc)
            await db.flush()
        else:
            doc = existing

        run = DocumentRun(job_id=job_id, document_id=doc.id, status=RunStatus.queued, stage="queued")
        db.add(run)
        await db.commit()
        await db.refresh(run)
        return run

    async def enqueue_run(self, *, run_id: uuid.UUID) -> str:
        async_result = process_document.delay(str(run_id))
        return async_result.id

    async def ingest(self, db: AsyncSession, files: list[UploadFile]) -> dict:
        job = await self.create_job(db)

        runs: list[dict] = []
        for f in files:
            content = await f.read()
            run = await self.register_document(
                db,
                filename=f.filename or "upload.bin",
                content_type=f.content_type or "application/octet-stream",
                content=content,
                job_id=job.id,
            )
            task_id = await self.enqueue_run(run_id=run.id)
            runs.append({"run_id": str(run.id), "task_id": task_id, "filename": f.filename})

        return {"job_id": str(job.id), "status": job.status, "runs": runs}

