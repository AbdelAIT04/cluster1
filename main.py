import logging
import re
from contextlib import asynccontextmanager
from datetime import datetime
from io import BytesIO
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlmodel import select, func

from .database import init_db, async_session_maker
from .models import MigrationJob, JobStatus, ActivityRecord
from .schemas import JobCreate, JobRead, ActivityTypeInfo, ActivityRecordPage, ActivityRecordRead
from .field_mappings import FIELD_MAPPINGS, SUPPORTED_ACTIVITY_TYPES
from .migration_engine import (
    start_job,
    request_pause,
    is_job_running,
    resume_incomplete_jobs_on_startup,
)
from .ws_manager import manager as ws_manager

logging.basicConfig(level=logging.INFO)


def _normalize_date_from(value: str) -> str:
    value = value.strip()
    # If the filter is date-only (YYYY-MM-DD), include the full day start.
    if len(value) == 10 and value[4] == "-" and value[7] == "-":
        return f"{value} 00:00:00"
    return value


def _normalize_date_to(value: str) -> str:
    value = value.strip()
    # If the filter is date-only (YYYY-MM-DD), include the full day end.
    if len(value) == 10 and value[4] == "-" and value[7] == "-":
        return f"{value} 23:59:59.999999"
    return value


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await resume_incomplete_jobs_on_startup()
    yield


app = FastAPI(title="Eloqua Bulk Migration Tool", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _to_job_read(job: MigrationJob) -> JobRead:
    pct = 0.0
    if job.total_records:
        pct = min(100.0, round(job.records_downloaded / job.total_records * 100, 2))
    data = job.model_dump()
    data["progress_pct"] = pct
    return JobRead(**data)


@app.get("/api/activity-types", response_model=list[ActivityTypeInfo])
async def list_activity_types():
    return [
        ActivityTypeInfo(name=name, fields=sorted(FIELD_MAPPINGS[name].keys()))
        for name in SUPPORTED_ACTIVITY_TYPES
    ]


@app.post("/api/jobs", response_model=JobRead)
async def create_job(payload: JobCreate):
    async with async_session_maker() as session:
        job = MigrationJob(
            activity_type=payload.activity_type,
            date_from=payload.date_from,
            date_to=payload.date_to,
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
        return _to_job_read(job)


@app.get("/api/jobs", response_model=list[JobRead])
async def list_jobs():
    async with async_session_maker() as session:
        result = await session.exec(select(MigrationJob).order_by(MigrationJob.created_at.desc()))
        jobs = result.all()
        return [_to_job_read(j) for j in jobs]


@app.get("/api/jobs/{job_id}", response_model=JobRead)
async def get_job(job_id: int):
    async with async_session_maker() as session:
        job = await session.get(MigrationJob, job_id)
        if not job:
            raise HTTPException(404, "Job introuvable")
        return _to_job_read(job)


@app.post("/api/jobs/{job_id}/start", response_model=JobRead)
async def start_job_endpoint(job_id: int):
    async with async_session_maker() as session:
        job = await session.get(MigrationJob, job_id)
        if not job:
            raise HTTPException(404, "Job introuvable")
        if job.status == JobStatus.COMPLETED:
            raise HTTPException(400, "Ce job est déjà terminé")
        if is_job_running(job_id):
            raise HTTPException(400, "Ce job tourne déjà")
        job.should_pause = False
        session.add(job)
        await session.commit()
        await session.refresh(job)

    start_job(job_id)
    return _to_job_read(job)


@app.post("/api/jobs/{job_id}/pause", response_model=JobRead)
async def pause_job_endpoint(job_id: int):
    async with async_session_maker() as session:
        job = await session.get(MigrationJob, job_id)
        if not job:
            raise HTTPException(404, "Job introuvable")
        job.should_pause = True
        session.add(job)
        await session.commit()
        await session.refresh(job)
    request_pause(job_id)
    return _to_job_read(job)


@app.delete("/api/jobs/{job_id}")
async def delete_job(job_id: int):
    async with async_session_maker() as session:
        job = await session.get(MigrationJob, job_id)
        if not job:
            raise HTTPException(404, "Job introuvable")
        if is_job_running(job_id):
            raise HTTPException(400, "Mets le job en pause avant de le supprimer")
        await session.delete(job)
        await session.commit()
    return {"ok": True}


def _build_record_conditions(
    activity_type: Optional[str],
    job_id: Optional[int],
    contact_id: Optional[str],
    search: Optional[str],
    date_from: Optional[str],
    date_to: Optional[str],
) -> list:
    """Construit la liste de conditions SQLModel à partir des filtres reçus.
    Partagée entre /api/records (pagination) et /api/records/export (Excel)
    pour garantir que l'export exporte exactement ce que l'écran affiche."""
    conditions = []
    if activity_type:
        conditions.append(ActivityRecord.activity_type == activity_type)
    if job_id:
        conditions.append(ActivityRecord.job_id == job_id)
    if contact_id:
        conditions.append(ActivityRecord.contact_id == contact_id)
    if date_from:
        conditions.append(ActivityRecord.activity_date >= _normalize_date_from(date_from))
    if date_to:
        conditions.append(ActivityRecord.activity_date <= _normalize_date_to(date_to))
    if search:
        like = f"%{search}%"
        conditions.append(
            (ActivityRecord.eloqua_id.like(like))
            | (ActivityRecord.contact_id.like(like))
            | (ActivityRecord.campaign_name.like(like))
        )
    return conditions


@app.get("/api/records", response_model=ActivityRecordPage)
async def list_records(
    activity_type: Optional[str] = None,
    job_id: Optional[int] = None,
    contact_id: Optional[str] = None,
    search: Optional[str] = Query(
        None, description="Recherche libre sur Id Eloqua, ContactId, CampaignName"
    ),
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
):
    async with async_session_maker() as session:
        conditions = _build_record_conditions(
            activity_type, job_id, contact_id, search, date_from, date_to
        )

        count_stmt = select(func.count()).select_from(ActivityRecord)
        for c in conditions:
            count_stmt = count_stmt.where(c)
        total = (await session.exec(count_stmt)).one()

        stmt = select(ActivityRecord)
        for c in conditions:
            stmt = stmt.where(c)
        stmt = (
            stmt.order_by(ActivityRecord.activity_date.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = (await session.exec(stmt)).all()

        return ActivityRecordPage(items=items, total=total, page=page, page_size=page_size)


@app.get("/api/records/counts")
async def records_counts():
    """Nombre de lignes migrées par ActivityType, pour peupler le filtre."""
    async with async_session_maker() as session:
        stmt = select(ActivityRecord.activity_type, func.count()).group_by(
            ActivityRecord.activity_type
        )
        rows = (await session.exec(stmt)).all()
        return [{"activity_type": t, "count": c} for t, c in rows]


_EXPORT_BASE_HEADERS = [
    ("id", "Id (interne)"),
    ("eloqua_id", "Eloqua Id"),
    ("activity_type", "Activity Type"),
    ("activity_date", "Activity Date"),
    ("contact_id", "Contact Id"),
    ("external_id", "External Id"),
    ("campaign_id", "Campaign Id"),
    ("crm_campaign_id", "CRM Campaign Id"),
    ("campaign_name", "Campaign Name"),
]
# Champs déjà représentés par une colonne dédiée ci-dessus : on les exclut
# des colonnes "spécifiques" pour éviter les doublons de colonnes dans le fichier.
_EXPORT_SPECIFIC_EXCLUDE = {
    "ActivityType",
    "Id",
    "ActivityDate",
    "ContactId",
    "ExternalId",
    "CampaignId",
    "ExternalCampaignId",
    "CampaignName",
}


def _humanize_field(key: str) -> str:
    return re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", key)


@app.get("/api/records/export")
async def export_records(
    activity_type: Optional[str] = None,
    job_id: Optional[int] = None,
    contact_id: Optional[str] = None,
    search: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    dedupe: bool = Query(
        False,
        description="Si vrai, ne garde qu'une occurrence par (eloqua_id, activity_type)",
    ),
):
    """Exporte en .xlsx les enregistrements correspondant aux filtres fournis
    (mêmes paramètres que /api/records, sans pagination)."""
    async with async_session_maker() as session:
        conditions = _build_record_conditions(
            activity_type, job_id, contact_id, search, date_from, date_to
        )
        stmt = select(ActivityRecord)
        for c in conditions:
            stmt = stmt.where(c)
        stmt = stmt.order_by(ActivityRecord.activity_date.desc())
        records = (await session.exec(stmt)).all()

    if dedupe:
        seen = set()
        deduped = []
        for r in records:
            key = (r.eloqua_id, r.activity_type)
            if key in seen:
                continue
            seen.add(key)
            deduped.append(r)
        records = deduped

    if not records:
        raise HTTPException(400, "Aucune ligne à exporter pour ces filtres")

    # Union ordonnée des clés "spécifiques" (propres à chaque ActivityType).
    specific_keys: list[str] = []
    seen_keys = set()
    for r in records:
        for k in (r.raw_data_specific or {}).keys():
            if k in _EXPORT_SPECIFIC_EXCLUDE or k in seen_keys:
                continue
            seen_keys.add(k)
            specific_keys.append(k)

    headers = [label for _, label in _EXPORT_BASE_HEADERS] + [
        _humanize_field(k) for k in specific_keys
    ]

    wb = Workbook(write_only=True)
    ws = wb.create_sheet("Activités Eloqua")
    ws.append(headers)

    for r in records:
        row = [getattr(r, attr) for attr, _ in _EXPORT_BASE_HEADERS]
        specific = r.raw_data_specific or {}
        for k in specific_keys:
            v = specific.get(k)
            if isinstance(v, (dict, list)):
                v = str(v)
            row.append(v)
        ws.append(row)

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    suffix = "sans_doublons" if dedupe else "tout"
    filename = f"eloqua_export_{suffix}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/records/{record_id}", response_model=ActivityRecordRead)
async def get_record(record_id: int):
    async with async_session_maker() as session:
        record = await session.get(ActivityRecord, record_id)
        if not record:
            raise HTTPException(404, "Enregistrement introuvable")
        return record


@app.delete("/api/records/{record_id}")
async def delete_record(record_id: int):
    async with async_session_maker() as session:
        record = await session.get(ActivityRecord, record_id)
        if not record:
            raise HTTPException(404, "Enregistrement introuvable")
        await session.delete(record)
        await session.commit()
    return {"ok": True}


@app.delete("/api/records")
async def delete_all_records():
    async with async_session_maker() as session:
        result = await session.exec(select(ActivityRecord))
        records = result.all()
        for record in records:
            await session.delete(record)
        await session.commit()
    return {"ok": True}


@app.websocket("/ws/jobs")
async def jobs_websocket(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            # On ne traite pas les messages entrants ; le socket sert uniquement
            # à pousser les mises à jour de progression vers le frontend.
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
