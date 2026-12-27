"""Pydantic schemas for Phase 5 — Stage 3A: Experimental Data Foundation."""

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class RecordApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Optional[str] = Field(default=None, max_length=1000)


class RecordRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=5, max_length=1000)


class RecordCorrectionRequest(BaseModel):
    """Auditable correction of a non-approved experimental record.
    Never modifies `raw_payload_json` (original imported values stay immutable).
    """

    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=5, max_length=1000)
    updates: dict[str, Any] = Field(min_length=1)
