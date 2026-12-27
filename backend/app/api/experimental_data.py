"""Admin-only API routes for Phase 5 — Stage 3A: Experimental Data Foundation."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models.user import User
from app.schemas.experimental import (
    RecordApproveRequest,
    RecordCorrectionRequest,
    RecordRejectRequest,
)
from app.services.experimental_data_service import (
    MAX_IMPORT_FILE_BYTES,
    approve_record,
    correct_record,
    get_batch_detail,
    get_import_schema,
    get_record_detail,
    import_experimental_file,
    list_audit_logs,
    list_batches,
    reject_record,
)
from app.services.experimental_quality_service import (
    get_all_eligibility,
    get_groups_summary,
    get_property_eligibility,
    get_quality_summary,
    get_record_quality_detail,
    list_record_quality,
)
from app.services.grouped_split_service import preview_property_grouped_split
from app.ml.experimental_trainer import (
    get_training_readiness,
    get_training_run_detail,
    list_training_runs,
    train_experimental_property_model,
)

router = APIRouter(prefix="/api/admin/experimental-data", tags=["Experimental Data (Admin)"])


@router.get("/schema")
def read_import_schema(_: User = Depends(require_admin)):
    """Return the documented CSV/JSON import schema, units, standards, and limits."""
    return get_import_schema()


@router.post("/import", status_code=status.HTTP_201_CREATED)
async def upload_experimental_batch(
    file: UploadFile = File(...),
    source_organization: str | None = Form(default=None),
    source_reference: str | None = Form(default=None),
    notes: str | None = Form(default=None),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Upload and validate a CSV or JSON experimental measurement file.

    File content (not filename extension) is validated strictly. Invalid rows are
    retained with row-level error messages and never silently dropped.
    """
    # Read up to limit + 1 byte to avoid loading huge payloads into memory
    raw_bytes = await file.read(MAX_IMPORT_FILE_BYTES + 1)
    if len(raw_bytes) > MAX_IMPORT_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {MAX_IMPORT_FILE_BYTES // (1024 * 1024)} MB.",
        )
    return import_experimental_file(
        db,
        raw_bytes=raw_bytes,
        filename=file.filename or "upload",
        actor_user_id=admin_user.id,
        source_organization=source_organization,
        source_reference=source_reference,
        notes=notes,
    )


@router.get("/batches")
def get_import_batches(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return list_batches(db)


@router.get("/batches/{batch_id}")
def get_import_batch(
    batch_id: int,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return get_batch_detail(db, batch_id)


@router.get("/records/{record_id}")
def get_experimental_record(
    record_id: int,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return get_record_detail(db, record_id)


@router.post("/records/{record_id}/approve")
def approve_experimental_record(
    record_id: int,
    payload: RecordApproveRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return approve_record(
        db,
        record_id=record_id,
        actor_user_id=admin_user.id,
        reason=payload.reason,
    )


@router.post("/records/{record_id}/reject")
def reject_experimental_record(
    record_id: int,
    payload: RecordRejectRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return reject_record(
        db,
        record_id=record_id,
        actor_user_id=admin_user.id,
        reason=payload.reason,
    )


@router.put("/records/{record_id}/correct")
def correct_experimental_record(
    record_id: int,
    payload: RecordCorrectionRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return correct_record(
        db,
        record_id=record_id,
        actor_user_id=admin_user.id,
        reason=payload.reason,
        updates=payload.updates,
    )


@router.get("/audit-logs")
def get_experimental_audit_logs(
    limit: int = 100,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return list_audit_logs(db, limit=limit)


# ---------------------------------------------------------------------------
# Phase 5 — Stage 3B: Data Quality, Grouping & Training Eligibility Endpoints
# ---------------------------------------------------------------------------


@router.get("/quality/summary")
def read_quality_summary(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Return 5-stage funnel, distributions, duplicate stats, and eligibility overview."""
    return get_quality_summary(db)


@router.get("/quality/records")
def read_quality_records(
    property_name: str | None = Query(default=None),
    material_code: str | None = Query(default=None),
    batch_id: int | None = Query(default=None),
    review_status: str | None = Query(default=None),
    eligibility_status: str | None = Query(default=None),
    validation_status: str | None = Query(default=None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return list_record_quality(
        db,
        property_name=property_name,
        material_code=material_code,
        batch_id=batch_id,
        review_status=review_status,
        eligibility_status=eligibility_status,
        validation_status=validation_status,
    )


@router.get("/quality/records/{record_id}")
def read_quality_record_detail(
    record_id: int,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return get_record_quality_detail(db, record_id)


@router.get("/quality/eligibility")
def read_all_property_eligibility(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return get_all_eligibility(db)


@router.get("/quality/eligibility/{property_name}")
def read_single_property_eligibility(
    property_name: str,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return get_property_eligibility(db, property_name)


@router.get("/quality/groups")
def read_experimental_groups(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return get_groups_summary(db)


@router.get("/quality/split-preview/{property_name}")
def read_grouped_split_preview(
    property_name: str,
    test_fraction: float = Query(default=0.2, ge=0.05, le=0.5),
    seed: int = Query(default=42),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Preview a leakage-safe grouped train/test split without training any model."""
    return preview_property_grouped_split(db, property_name, test_fraction=test_fraction, seed=seed)


# ---------------------------------------------------------------------------
# Phase 5 — Stage 3C: Isolated Experimental Training & Evaluation Endpoints
# (NEVER activates, replaces, or integrates into live recommendation scoring)
# ---------------------------------------------------------------------------


@router.get("/training/readiness")
def read_training_readiness(
    test_fraction: float = Query(default=0.2, ge=0.05, le=0.5),
    seed: int = Query(default=42),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return get_training_readiness(db, test_fraction=test_fraction, seed=seed)


@router.post("/training/run/{property_name}", status_code=status.HTTP_201_CREATED)
def run_isolated_experimental_training(
    property_name: str,
    test_fraction: float = Query(default=0.2, ge=0.05, le=0.5),
    seed: int = Query(default=42),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Train & evaluate an isolated regression artifact (is_active=False)."""
    return train_experimental_property_model(
        db,
        property_name,
        actor_user_id=admin_user.id,
        test_fraction=test_fraction,
        seed=seed,
    )


@router.get("/training/runs")
def read_training_runs(_: User = Depends(require_admin)):
    return list_training_runs()


@router.get("/training/runs/{run_id}")
def read_training_run(
    run_id: str,
    _: User = Depends(require_admin),
):
    return get_training_run_detail(run_id)
