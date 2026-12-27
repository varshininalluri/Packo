"""Phase 5 — Stage 3A: Experimental Data Foundation ORM models.

Completely additive tables that NEVER modify existing synthetic ML artifacts,
catalog records, or recommendation history:
- `experimental_import_batches`
- `experimental_data_records`
- `data_audit_logs`
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExperimentalImportBatch(Base):
    __tablename__ = "experimental_import_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_format: Mapped[str] = mapped_column(String(16), nullable=False)  # csv | json
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_organization: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending_review", index=True)

    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_complete_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_incomplete_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    approved_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    records: Mapped[list["ExperimentalDataRecord"]] = relationship(
        "ExperimentalDataRecord", back_populates="batch", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list["DataAuditLog"]] = relationship(
        "DataAuditLog", back_populates="batch", cascade="all, delete-orphan"
    )


class ExperimentalDataRecord(Base):
    __tablename__ = "experimental_data_records"
    __table_args__ = (
        UniqueConstraint("batch_id", "row_number", name="uq_exp_record_batch_row"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("experimental_import_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    material_id: Mapped[int | None] = mapped_column(
        ForeignKey("packaging_materials.id", ondelete="SET NULL"), nullable=True, index=True
    )
    material_code: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    material_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    food_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    property_name: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)

    # Immutable original imported values retained forever for auditing
    raw_payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)

    # Normalized experimental values (stored separately from raw payload)
    normalized_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    normalized_unit: Mapped[str | None] = mapped_column(String(60), nullable=True)
    conversion_factor_applied: Mapped[float | None] = mapped_column(Float, nullable=True)

    test_standard: Mapped[str | None] = mapped_column(String(120), nullable=True)
    test_temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    test_relative_humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    thickness_um: Mapped[float | None] = mapped_column(Float, nullable=True)

    sample_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    experiment_group_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    replicate_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    measurement_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    lab_organization: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    measurement_uncertainty: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    data_origin: Mapped[str] = mapped_column(String(40), nullable=False, default="imported_experimental")
    dedupe_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_of_record_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Validation results (separate from scientific validation / ML readiness)
    validation_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="invalid", index=True
    )  # invalid | valid_incomplete | valid_for_review
    validation_errors_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    validation_warnings_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    missing_fields_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    eligibility_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Human review workflow
    review_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="pending_review", index=True
    )  # pending_review | approved | rejected
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    batch: Mapped["ExperimentalImportBatch"] = relationship("ExperimentalImportBatch", back_populates="records")


class DataAuditLog(Base):
    __tablename__ = "data_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # import_batch | experimental_record
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("experimental_import_batches.id", ondelete="CASCADE"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    before_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    batch: Mapped["ExperimentalImportBatch | None"] = relationship("ExperimentalImportBatch", back_populates="audit_logs")
