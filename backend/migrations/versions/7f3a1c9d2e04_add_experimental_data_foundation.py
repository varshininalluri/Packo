"""add experimental data foundation tables

Revision ID: 7f3a1c9d2e04
Revises: 422ac6851b21
Create Date: 2026-12-27 11:46:00.000000

Additive migration creating:
- experimental_import_batches
- experimental_data_records
- data_audit_logs
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7f3a1c9d2e04"
down_revision: Union[str, None] = "422ac6851b21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "experimental_import_batches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("batch_code", sa.String(length=64), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("content_format", sa.String(length=16), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Integer(), nullable=True),
        sa.Column("source_organization", sa.String(length=200), nullable=True),
        sa.Column("source_reference", sa.String(length=300), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("valid_complete_rows", sa.Integer(), nullable=False),
        sa.Column("valid_incomplete_rows", sa.Integer(), nullable=False),
        sa.Column("invalid_rows", sa.Integer(), nullable=False),
        sa.Column("duplicate_rows", sa.Integer(), nullable=False),
        sa.Column("approved_rows", sa.Integer(), nullable=False),
        sa.Column("rejected_rows", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_code"),
    )
    op.create_index(op.f("ix_experimental_import_batches_id"), "experimental_import_batches", ["id"], unique=False)
    op.create_index(op.f("ix_experimental_import_batches_batch_code"), "experimental_import_batches", ["batch_code"], unique=True)
    op.create_index(op.f("ix_experimental_import_batches_content_sha256"), "experimental_import_batches", ["content_sha256"], unique=False)
    op.create_index(op.f("ix_experimental_import_batches_uploaded_by_user_id"), "experimental_import_batches", ["uploaded_by_user_id"], unique=False)
    op.create_index(op.f("ix_experimental_import_batches_status"), "experimental_import_batches", ["status"], unique=False)

    op.create_table(
        "experimental_data_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("batch_id", sa.Integer(), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("material_id", sa.Integer(), nullable=True),
        sa.Column("material_code", sa.String(length=40), nullable=True),
        sa.Column("material_name", sa.String(length=160), nullable=True),
        sa.Column("food_category", sa.String(length=100), nullable=True),
        sa.Column("property_name", sa.String(length=80), nullable=True),
        sa.Column("raw_payload_json", sa.JSON(), nullable=False),
        sa.Column("normalized_value", sa.Float(), nullable=True),
        sa.Column("normalized_unit", sa.String(length=60), nullable=True),
        sa.Column("conversion_factor_applied", sa.Float(), nullable=True),
        sa.Column("test_standard", sa.String(length=120), nullable=True),
        sa.Column("test_temperature_c", sa.Float(), nullable=True),
        sa.Column("test_relative_humidity_pct", sa.Float(), nullable=True),
        sa.Column("thickness_um", sa.Float(), nullable=True),
        sa.Column("sample_id", sa.String(length=120), nullable=True),
        sa.Column("experiment_group_id", sa.String(length=120), nullable=True),
        sa.Column("replicate_id", sa.String(length=60), nullable=True),
        sa.Column("measurement_date", sa.String(length=32), nullable=True),
        sa.Column("lab_organization", sa.String(length=200), nullable=True),
        sa.Column("source_reference", sa.String(length=300), nullable=True),
        sa.Column("measurement_uncertainty", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("data_origin", sa.String(length=40), nullable=False),
        sa.Column("dedupe_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False),
        sa.Column("duplicate_of_record_id", sa.Integer(), nullable=True),
        sa.Column("validation_status", sa.String(length=40), nullable=False),
        sa.Column("validation_errors_json", sa.JSON(), nullable=False),
        sa.Column("validation_warnings_json", sa.JSON(), nullable=False),
        sa.Column("missing_fields_json", sa.JSON(), nullable=False),
        sa.Column("eligibility_note", sa.Text(), nullable=True),
        sa.Column("review_status", sa.String(length=40), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["batch_id"], ["experimental_import_batches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["material_id"], ["packaging_materials.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_id", "row_number", name="uq_exp_record_batch_row"),
    )
    op.create_index(op.f("ix_experimental_data_records_id"), "experimental_data_records", ["id"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_batch_id"), "experimental_data_records", ["batch_id"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_material_id"), "experimental_data_records", ["material_id"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_material_code"), "experimental_data_records", ["material_code"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_property_name"), "experimental_data_records", ["property_name"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_sample_id"), "experimental_data_records", ["sample_id"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_experiment_group_id"), "experimental_data_records", ["experiment_group_id"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_dedupe_fingerprint"), "experimental_data_records", ["dedupe_fingerprint"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_validation_status"), "experimental_data_records", ["validation_status"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_review_status"), "experimental_data_records", ["review_status"], unique=False)
    op.create_index(op.f("ix_experimental_data_records_reviewed_by_user_id"), "experimental_data_records", ["reviewed_by_user_id"], unique=False)

    op.create_table(
        "data_audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("batch_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("before_json", sa.JSON(), nullable=True),
        sa.Column("after_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["batch_id"], ["experimental_import_batches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_data_audit_logs_id"), "data_audit_logs", ["id"], unique=False)
    op.create_index(op.f("ix_data_audit_logs_entity_type"), "data_audit_logs", ["entity_type"], unique=False)
    op.create_index(op.f("ix_data_audit_logs_entity_id"), "data_audit_logs", ["entity_id"], unique=False)
    op.create_index(op.f("ix_data_audit_logs_batch_id"), "data_audit_logs", ["batch_id"], unique=False)
    op.create_index(op.f("ix_data_audit_logs_action"), "data_audit_logs", ["action"], unique=False)
    op.create_index(op.f("ix_data_audit_logs_actor_user_id"), "data_audit_logs", ["actor_user_id"], unique=False)
    op.create_index(op.f("ix_data_audit_logs_created_at"), "data_audit_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_data_audit_logs_created_at"), table_name="data_audit_logs")
    op.drop_index(op.f("ix_data_audit_logs_actor_user_id"), table_name="data_audit_logs")
    op.drop_index(op.f("ix_data_audit_logs_action"), table_name="data_audit_logs")
    op.drop_index(op.f("ix_data_audit_logs_batch_id"), table_name="data_audit_logs")
    op.drop_index(op.f("ix_data_audit_logs_entity_id"), table_name="data_audit_logs")
    op.drop_index(op.f("ix_data_audit_logs_entity_type"), table_name="data_audit_logs")
    op.drop_table("data_audit_logs")

    op.drop_index(op.f("ix_experimental_data_records_reviewed_by_user_id"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_review_status"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_validation_status"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_dedupe_fingerprint"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_experiment_group_id"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_sample_id"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_property_name"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_material_code"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_material_id"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_batch_id"), table_name="experimental_data_records")
    op.drop_index(op.f("ix_experimental_data_records_id"), table_name="experimental_data_records")
    op.drop_table("experimental_data_records")

    op.drop_index(op.f("ix_experimental_import_batches_status"), table_name="experimental_import_batches")
    op.drop_index(op.f("ix_experimental_import_batches_uploaded_by_user_id"), table_name="experimental_import_batches")
    op.drop_index(op.f("ix_experimental_import_batches_content_sha256"), table_name="experimental_import_batches")
    op.drop_index(op.f("ix_experimental_import_batches_batch_code"), table_name="experimental_import_batches")
    op.drop_index(op.f("ix_experimental_import_batches_id"), table_name="experimental_import_batches")
    op.drop_table("experimental_import_batches")
