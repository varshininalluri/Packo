"""Strict Pydantic schemas and allow-list for Phase 5 Feature 2: What-If Analysis."""

from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class WhatIfRequest(BaseModel):
    """Strictly allows changing EXACTLY ONE allow-listed input variable
    with between 1 and 5 candidate values.

    `extra='forbid'` rejects attempts to supply additional variables, custom
    scores, baseline overrides, safety statuses, or unsupported fields.
    """

    model_config = ConfigDict(extra="forbid")

    variable: str = Field(min_length=2, max_length=80)
    values: list[Any] = Field(min_length=1, max_length=5)


class WhatIfVariableSpec(BaseModel):
    key: str
    label: str
    group: str
    data_type: str  # float | int | enum | bool
    unit: str | None = None
    nullable: bool = False
    min_value: float | None = None
    max_value: float | None = None
    exclusive_min: bool = False
    allowed_values: list[str] | None = None
    description: str
    affects_ml_signal: bool = True
