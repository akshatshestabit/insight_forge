import uuid

import asyncio
import json

from fastapi import APIRouter, Depends, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import DocumentRun, IngestionJob, RunStatus
from backend.app.db.session import get_db
from backend.app.services.ingest_service import IngestService


router = APIRouter()


class IngestResponse(BaseModel):
    job_id: str
    status: str
    runs: list[dict]


@router.get("")
async def ingest_jobs(db: AsyncSession = Depends(get_db)):
    jobs = (
        await db.execute(select(IngestionJob).order_by(IngestionJob.created_at.desc()).limit(20))
    ).scalars().all()

    out: list[dict] = []
    for j in jobs:
        rows = (
            await db.execute(
                select(DocumentRun.status, func.count(DocumentRun.id))
                .where(DocumentRun.job_id == j.id)
                .group_by(DocumentRun.status)
            )
        ).all()
        counts = {str(status.value if isinstance(status, RunStatus) else status): int(n) for status, n in rows}
        out.append({"job_id": str(j.id), "created_at": j.created_at.isoformat(), "status": j.status, "counts": counts})
    return {"jobs": out}


@router.post("", response_model=IngestResponse)
async def ingest(files: list[UploadFile], db: AsyncSession = Depends(get_db)):
    payload = await IngestService().ingest(db, files)
    return IngestResponse(**payload)


@router.get("/{job_id}")
async def ingest_status(job_id: str, db: AsyncSession = Depends(get_db)):
    job_uuid = uuid.UUID(job_id)
    job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_uuid))).scalar_one_or_none()
    if job is None:
        return {"job_id": job_id, "status": "not_found", "counts": {}}

    rows = (
        await db.execute(
            select(DocumentRun.status, func.count(DocumentRun.id))
            .where(DocumentRun.job_id == job_uuid)
            .group_by(DocumentRun.status)
        )
    ).all()
    counts = {str(status.value if isinstance(status, RunStatus) else status): int(n) for status, n in rows}

    total = sum(counts.values())
    done = counts.get("completed", 0) + counts.get("failed", 0)
    status = "completed" if (total > 0 and done == total) else "running"

    return {"job_id": job_id, "status": status, "counts": counts}


@router.get("/{job_id}/events")
async def ingest_events(job_id: str, db: AsyncSession = Depends(get_db)):
    async def gen():
        while True:
            snapshot = await ingest_status(job_id, db)
            yield "data: " + json.dumps(snapshot) + "\n\n"
            if snapshot.get("status") in {"completed", "not_found"}:
                break
            await asyncio.sleep(1.0)

    return StreamingResponse(gen(), media_type="text/event-stream")

