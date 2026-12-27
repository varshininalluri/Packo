"""Phase 5 — Stage 3A: Experimental Data Import, Validation, Review & Audit Service.

Scientific integrity rules:
- Never invents measurements or fills missing values with synthetic/literature defaults.
- Never silently drops invalid rows; every row is persisted with errors/warnings.
- Distinguishes `invalid`, `valid_incomplete`, and `valid_for_review`.
- Approval records that a row passed human review — NOT that it is automatically
  scientifically validated or ready for ML model training.
- Approved records cannot be silently overwritten (409 Conflict).
- Raw imported payloads (`raw_payload_json`) remain immutable forever.
- Zero model training, evaluation, activation, or scoring changes in Stage 3A.
"""

from datetime import date, datetime, timezone
import csv
import hashlib
import io
import json
import math
import os
import uuid
from typing import Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.experimental import (
    DataAuditLog,
    ExperimentalDataRecord,
    ExperimentalImportBatch,
)
from app.models.material import PackagingMaterial


MAX_IMPORT_FILE_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_IMPORT_ROWS = 500
REVIEW_DISCLAIMER = (
    "Human approval confirms the record passed the defined review checklist only. "
    "It does NOT automatically certify scientific validity or ML training readiness."
)

# Canonical import fields (CSV headers / JSON keys)
IMPORT_SCHEMA_FIELDS: list[dict[str, Any]] = [
    {"name": "material_code", "required": True, "type": "string", "description": "Catalog material code (e.g., LDPE, PET, MET_FILM)."},
    {"name": "material_name", "required": False, "type": "string", "description": "Optional material name (used as fallback match if code omitted)."},
    {"name": "food_category", "required": False, "type": "string", "description": "Target food/product category, if test involves a food matrix."},
    {"name": "property_name", "required": True, "type": "string", "description": "Supported property identifier (see supported_properties)."},
    {"name": "measured_value", "required": True, "type": "float", "description": "Measured numeric value (must be finite; no booleans/strings)."},
    {"name": "unit", "required": True, "type": "string", "description": "Unit compatible with property_name."},
    {"name": "test_standard", "required": False, "type": "string", "description": "Standard/method (e.g., ASTM D3985, ASTM F1249, ISO 15105-2)."},
    {"name": "test_temperature_c", "required": False, "type": "float", "description": "Test temperature in °C."},
    {"name": "test_relative_humidity_pct", "required": False, "type": "float", "description": "Test relative humidity in % RH (0–100)."},
    {"name": "thickness_um", "required": False, "type": "float", "description": "Tested specimen thickness in µm (> 0)."},
    {"name": "sample_id", "required": False, "type": "string", "description": "Unique physical specimen/lot identifier."},
    {"name": "experiment_group_id", "required": False, "type": "string", "description": "Independent experimental group/batch identifier."},
    {"name": "replicate_id", "required": False, "type": "string", "description": "Replicate identifier within sample/group (e.g., R1, R2)."},
    {"name": "measurement_date", "required": False, "type": "date", "description": "Measurement date in ISO format YYYY-MM-DD (cannot be in future)."},
    {"name": "lab_organization", "required": False, "type": "string", "description": "Testing laboratory or source organization."},
    {"name": "source_reference", "required": False, "type": "string", "description": "Lab report ID, DOI, or source document reference."},
    {"name": "measurement_uncertainty", "required": False, "type": "string", "description": "Reported uncertainty (e.g., ±0.5 cm3/m2_day_atm or SD)."},
    {"name": "data_origin", "required": False, "type": "string", "description": "Defaults to imported_experimental; rejects synthetic/estimated/literature_derived."},
    {"name": "notes", "required": False, "type": "string", "description": "Additional experimental context/notes."},
]

ALLOWED_CORRECTION_FIELDS = {
    "material_code",
    "material_name",
    "food_category",
    "property_name",
    "measured_value",
    "unit",
    "test_standard",
    "test_temperature_c",
    "test_relative_humidity_pct",
    "thickness_um",
    "sample_id",
    "experiment_group_id",
    "replicate_id",
    "measurement_date",
    "lab_organization",
    "source_reference",
    "measurement_uncertainty",
    "notes",
}

FORBIDDEN_DATA_ORIGINS = {"synthetic", "synthetic_demo_data", "estimated", "estimated_range", "literature_derived", "sourced_typical"}

# Supported properties with exact canonical units, physical bounds, conversion factors,
# recognized test standards, and which test conditions are required vs optional.
SUPPORTED_PROPERTIES: dict[str, dict[str, Any]] = {
    "otr": {
        "display_label": "Oxygen Transmission Rate (OTR)",
        "canonical_unit": "cm3/m2_day_atm",
        "units": {
            "cm3/m2_day_atm": 1.0,
            "cc/m2/day": 1.0,
            "ml/m2_day_atm": 1.0,
            "cm3/100in2_day": 15.500031,
            "cc/100in2/day": 15.500031,
        },
        "min_value": 0.0,
        "max_value": 250000.0,
        "required_conditions": ["test_standard", "test_temperature_c", "test_relative_humidity_pct", "thickness_um"],
        "recognized_standards": ["ASTM D3985", "ASTM F1927", "ASTM F1307", "ISO 15105-1", "ISO 15105-2", "DIN 53380"],
    },
    "wvtr": {
        "display_label": "Water Vapor Transmission Rate (WVTR)",
        "canonical_unit": "g/m2_day",
        "units": {
            "g/m2_day": 1.0,
            "g/m2/day": 1.0,
            "g/100in2_day": 15.500031,
            "g/100in2/day": 15.500031,
        },
        "min_value": 0.0,
        "max_value": 5000.0,
        "required_conditions": ["test_standard", "test_temperature_c", "test_relative_humidity_pct", "thickness_um"],
        "recognized_standards": ["ASTM F1249", "ASTM E96", "ISO 2528", "ISO 15106-1", "ISO 15106-2", "ISO 15106-3"],
    },
    "co2tr": {
        "display_label": "CO₂ Transmission Rate (CO2TR)",
        "canonical_unit": "cm3/m2_day_atm",
        "units": {
            "cm3/m2_day_atm": 1.0,
            "cc/m2/day": 1.0,
            "ml/m2_day_atm": 1.0,
            "cm3/100in2_day": 15.500031,
        },
        "min_value": 0.0,
        "max_value": 1000000.0,
        "required_conditions": ["test_standard", "test_temperature_c", "test_relative_humidity_pct", "thickness_um"],
        "recognized_standards": ["ASTM F2476", "ISO 15105-1", "ISO 15105-2"],
    },
    "tensile_strength": {
        "display_label": "Tensile Strength",
        "canonical_unit": "MPa",
        "units": {
            "MPa": 1.0,
            "N/mm2": 1.0,
            "kPa": 0.001,
            "psi": 0.00689476,
        },
        "min_value": 0.1,
        "max_value": 1500.0,
        "required_conditions": ["test_standard", "test_temperature_c", "thickness_um"],
        "recognized_standards": ["ASTM D882", "ASTM D638", "ISO 527-1", "ISO 527-3"],
    },
    "puncture_resistance": {
        "display_label": "Puncture Resistance",
        "canonical_unit": "N",
        "units": {
            "N": 1.0,
            "kN": 1000.0,
            "lbf": 4.44822,
        },
        "min_value": 0.01,
        "max_value": 10000.0,
        "required_conditions": ["test_standard", "thickness_um"],
        "recognized_standards": ["ASTM F1306", "ASTM D5748", "EN 14477"],
    },
    "seal_strength": {
        "display_label": "Seal Strength",
        "canonical_unit": "N/15mm",
        "units": {
            "N/15mm": 1.0,
            "N/m": 0.015,
            "g/15mm": 0.00980665,
            "lbf/in": 2.62598,
        },
        "min_value": 0.01,
        "max_value": 500.0,
        "required_conditions": ["test_standard", "thickness_um"],
        "recognized_standards": ["ASTM F88", "ISO 11607", "DIN 55529"],
    },
    "seal_temp": {
        "display_label": "Heat-Seal Initiation Temperature",
        "canonical_unit": "C",
        "units": {
            "C": 1.0,
            "°C": 1.0,
            "F": "fahrenheit_to_celsius",
            "°F": "fahrenheit_to_celsius",
        },
        "min_value": 40.0,
        "max_value": 350.0,
        "required_conditions": ["test_standard"],
        "recognized_standards": ["ASTM F2029", "ASTM F88", "INTERNAL_SEALER_SOP"],
    },
    "thickness": {
        "display_label": "Film / Wall Thickness",
        "canonical_unit": "um",
        "units": {
            "um": 1.0,
            "µm": 1.0,
            "mm": 1000.0,
            "mil": 25.4,
        },
        "min_value": 1.0,
        "max_value": 10000.0,
        "required_conditions": ["test_standard"],
        "recognized_standards": ["ASTM D6988", "ASTM D374", "ISO 4593"],
    },
    "density": {
        "display_label": "Density",
        "canonical_unit": "g/cm3",
        "units": {
            "g/cm3": 1.0,
            "kg/m3": 0.001,
        },
        "min_value": 0.05,
        "max_value": 10.0,
        "required_conditions": ["test_temperature_c"],
        "recognized_standards": ["ASTM D1505", "ASTM D792", "ISO 1183"],
    },
}


def get_import_schema() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "limits": {
            "max_file_size_bytes": MAX_IMPORT_FILE_BYTES,
            "max_rows_per_batch": MAX_IMPORT_ROWS,
            "accepted_formats": ["csv", "json"],
        },
        "fields": IMPORT_SCHEMA_FIELDS,
        "supported_properties": SUPPORTED_PROPERTIES,
        "review_disclaimer": REVIEW_DISCLAIMER,
    }


def _safe_basename(filename: str | None) -> str:
    base = os.path.basename((filename or "upload").replace("\\", "/")).strip()
    return base[:255] if base else "upload"


def _parse_float_strict(raw: Any, field_name: str, errors: list[str]) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, bool):
        errors.append(f"Field '{field_name}' cannot be a boolean value.")
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
    elif isinstance(raw, str):
        s = raw.strip()
        if s == "":
            return None
        try:
            val = float(s)
        except ValueError:
            errors.append(f"Field '{field_name}' value '{s}' is not a valid number.")
            return None
    else:
        errors.append(f"Field '{field_name}' must be numeric.")
        return None

    if not math.isfinite(val):
        errors.append(f"Field '{field_name}' must be a finite number (no NaN/Infinity).")
        return None
    return val


def _clean_str(raw: Any) -> str | None:
    if raw is None:
        return None
    s = str(raw).strip()
    return s if s != "" else None


def _parse_content_bytes(raw_bytes: bytes) -> tuple[str, list[dict[str, Any]]]:
    """Validate and parse uploaded bytes purely by CONTENT (never trusting extension)."""
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Uploaded file is empty.",
        )
    if len(raw_bytes) > MAX_IMPORT_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {MAX_IMPORT_FILE_BYTES // (1024 * 1024)} MB.",
        )
    if b"\x00" in raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Binary content detected; upload UTF-8 encoded CSV or JSON text only.",
        )
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="File must be valid UTF-8 text.",
        )

    stripped = text.strip()
    if not stripped:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Uploaded file contains only whitespace.",
        )

    # Sniff JSON vs CSV by actual content
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Malformed JSON payload at line {exc.lineno}, column {exc.colno}.",
            )
        if isinstance(parsed, dict) and isinstance(parsed.get("records"), list):
            rows = parsed["records"]
        elif isinstance(parsed, list):
            rows = parsed
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="JSON payload must be an array of record objects or an object with a 'records' array.",
            )
        if not rows:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="JSON import contains zero records.",
            )
        if len(rows) > MAX_IMPORT_ROWS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Import exceeds maximum of {MAX_IMPORT_ROWS} rows per batch (got {len(rows)}).",
            )
        if not all(isinstance(r, dict) for r in rows):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Every item in the JSON import must be an object/dictionary.",
            )
        return "json", rows

    # Parse as CSV
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or len([f for f in reader.fieldnames if f and f.strip()]) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Malformed CSV: expected a valid header row with at least two named columns.",
        )
    if None in reader.fieldnames:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Malformed CSV: empty column header detected.",
        )
    rows = []
    for row in reader:
        # Skip completely empty trailing lines
        if all((v is None or str(v).strip() == "") for v in row.values() if not isinstance(v, list)):
            continue
        if None in row:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Malformed CSV: row {len(rows) + 1} has more columns than the header.",
            )
        rows.append({k.strip(): v for k, v in row.items() if k})
        if len(rows) > MAX_IMPORT_ROWS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Import exceeds maximum of {MAX_IMPORT_ROWS} rows per batch.",
            )

    if not rows:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="CSV file has headers but zero data rows.",
        )
    return "csv", rows


def _normalize_unit_value(prop_spec: dict[str, Any], value: float, raw_unit: str) -> tuple[float | None, float | None, str | None]:
    units_map = prop_spec["units"]
    unit_key = raw_unit.strip()
    if unit_key not in units_map:
        # Case-insensitive fallback check
        match = next((k for k in units_map if k.lower() == unit_key.lower()), None)
        if not match:
            return None, None, f"Unit '{raw_unit}' is incompatible with '{prop_spec['display_label']}'. Allowed: {', '.join(units_map.keys())}."
        unit_key = match

    factor = units_map[unit_key]
    if factor == "fahrenheit_to_celsius":
        return round((value - 32.0) * (5.0 / 9.0), 4), None, None
    return round(value * float(factor), 6), float(factor), None


def _compute_dedupe_fingerprint(
    material_code: str | None,
    property_name: str | None,
    normalized_value: float | None,
    test_temp: float | None,
    test_rh: float | None,
    thickness: float | None,
    sample_id: str | None,
    group_id: str | None,
    replicate_id: str | None,
    measurement_date: str | None,
) -> str | None:
    if not material_code or not property_name or normalized_value is None:
        return None
    parts = [
        material_code.upper(),
        property_name.lower(),
        f"{normalized_value:.4f}",
        "" if test_temp is None else f"{test_temp:.2f}",
        "" if test_rh is None else f"{test_rh:.2f}",
        "" if thickness is None else f"{thickness:.2f}",
        (sample_id or "").strip().lower(),
        (group_id or "").strip().lower(),
        (replicate_id or "").strip().lower(),
        (measurement_date or "").strip(),
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def _validate_record_dict(
    row: dict[str, Any],
    mat_by_code: dict[str, PackagingMaterial],
    mat_by_name: dict[str, PackagingMaterial],
    default_org: str | None = None,
    default_ref: str | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    missing_fields: list[str] = []

    raw_origin = (_clean_str(row.get("data_origin")) or "imported_experimental").lower()
    if raw_origin in FORBIDDEN_DATA_ORIGINS:
        errors.append(
            f"data_origin='{raw_origin}' cannot be imported as experimental data. "
            "Do not mix synthetic, estimated, or literature values into experimental batches."
        )
        data_origin = raw_origin
    elif raw_origin != "imported_experimental":
        warnings.append(f"Unrecognized data_origin '{raw_origin}'; recorded as 'imported_experimental'.")
        data_origin = "imported_experimental"
    else:
        data_origin = "imported_experimental"

    mat_code_in = _clean_str(row.get("material_code"))
    mat_name_in = _clean_str(row.get("material_name"))
    matched_mat = None
    if mat_code_in:
        matched_mat = mat_by_code.get(mat_code_in.upper())
        if matched_mat is None:
            errors.append(f"Unknown material_code '{mat_code_in}'.")
    elif mat_name_in:
        matched_mat = mat_by_name.get(mat_name_in.lower())
        if matched_mat is None:
            errors.append(f"Unknown material_name '{mat_name_in}'. Provide a valid catalog material_code.")
    else:
        errors.append("Missing required field 'material_code' (or exact 'material_name').")

    if matched_mat and mat_name_in and matched_mat.name.lower() != mat_name_in.lower():
        warnings.append(
            f"material_name '{mat_name_in}' differs from catalog name '{matched_mat.name}' for code {matched_mat.code}."
        )

    prop_name_raw = _clean_str(row.get("property_name"))
    prop_name = prop_name_raw.lower() if prop_name_raw else None
    prop_spec = SUPPORTED_PROPERTIES.get(prop_name) if prop_name else None
    if not prop_name:
        errors.append("Missing required field 'property_name'.")
    elif prop_spec is None:
        errors.append(
            f"Unsupported property_name '{prop_name_raw}'. Supported: {', '.join(sorted(SUPPORTED_PROPERTIES.keys()))}."
        )

    raw_val = _parse_float_strict(row.get("measured_value"), "measured_value", errors)
    raw_unit = _clean_str(row.get("unit"))
    if row.get("measured_value") is None or _clean_str(row.get("measured_value")) is None:
        if not any("measured_value" in e for e in errors):
            errors.append("Missing required field 'measured_value'.")
    if not raw_unit:
        errors.append("Missing required field 'unit'.")

    normalized_val = None
    normalized_unit = None
    conv_factor = None
    if prop_spec and raw_val is not None and raw_unit:
        normalized_val, conv_factor, unit_err = _normalize_unit_value(prop_spec, raw_val, raw_unit)
        if unit_err:
            errors.append(unit_err)
        else:
            normalized_unit = prop_spec["canonical_unit"]
            if normalized_val < prop_spec["min_value"] or normalized_val > prop_spec["max_value"]:
                errors.append(
                    f"Normalized value {normalized_val:g} {normalized_unit} is outside physical bounds "
                    f"[{prop_spec['min_value']:g}, {prop_spec['max_value']:g}]."
                )

    test_temp = _parse_float_strict(row.get("test_temperature_c"), "test_temperature_c", errors)
    if test_temp is not None and (test_temp < -60.0 or test_temp > 400.0):
        errors.append(f"test_temperature_c ({test_temp:g}°C) is outside reasonable lab bounds [-60, 400]°C.")

    test_rh = _parse_float_strict(row.get("test_relative_humidity_pct"), "test_relative_humidity_pct", errors)
    if test_rh is not None and (test_rh < 0.0 or test_rh > 100.0):
        errors.append(f"test_relative_humidity_pct ({test_rh:g}%) must be between 0 and 100%.")

    thickness = _parse_float_strict(row.get("thickness_um"), "thickness_um", errors)
    if thickness is not None and (thickness <= 0.0 or thickness > 10000.0):
        errors.append(f"thickness_um ({thickness:g} µm) must be > 0 and <= 10000 µm.")

    meas_date = _clean_str(row.get("measurement_date"))
    if meas_date:
        try:
            parsed_d = date.fromisoformat(meas_date)
            if parsed_d > date.today():
                errors.append(f"measurement_date '{meas_date}' cannot be in the future.")
        except ValueError:
            errors.append(f"measurement_date '{meas_date}' must use ISO format YYYY-MM-DD.")

    test_std = _clean_str(row.get("test_standard"))
    if prop_spec and test_std:
        recognized = [s.lower() for s in prop_spec["recognized_standards"]]
        if not any(rec in test_std.lower() for rec in recognized):
            warnings.append(
                f"Test standard '{test_std}' is not in the recognized list for {prop_name} "
                f"({', '.join(prop_spec['recognized_standards'])})."
            )

    sample_id = _clean_str(row.get("sample_id"))
    group_id = _clean_str(row.get("experiment_group_id"))
    replicate_id = _clean_str(row.get("replicate_id"))
    lab_org = _clean_str(row.get("lab_organization")) or _clean_str(default_org)
    source_ref = _clean_str(row.get("source_reference")) or _clean_str(default_ref)
    food_cat = _clean_str(row.get("food_category"))
    uncertainty = _clean_str(row.get("measurement_uncertainty"))
    notes = _clean_str(row.get("notes"))

    # Check applicable test conditions for the selected property
    field_values = {
        "test_standard": test_std,
        "test_temperature_c": test_temp,
        "test_relative_humidity_pct": test_rh,
        "thickness_um": thickness,
    }
    if prop_spec:
        for req_cond in prop_spec["required_conditions"]:
            if field_values.get(req_cond) is None:
                missing_fields.append(req_cond)
                warnings.append(f"Missing recommended test condition '{req_cond}' for {prop_name}.")

    # Provenance / experimental-independence metadata
    for meta_field, meta_val in [
        ("sample_id", sample_id),
        ("experiment_group_id", group_id),
        ("lab_organization", lab_org),
        ("source_reference", source_ref),
    ]:
        if not meta_val:
            missing_fields.append(meta_field)
            warnings.append(f"Missing metadata '{meta_field}' (reduces auditability / future eligibility).")

    if prop_name == "thickness" and normalized_val is not None and thickness is not None:
        if abs(normalized_val - thickness) > max(1.0, thickness * 0.1):
            warnings.append(
                f"Contradictory metadata: measured thickness ({normalized_val:g} µm) differs substantially "
                f"from thickness_um column ({thickness:g} µm)."
            )

    if errors:
        val_status = "invalid"
        elig_note = "Cannot be approved until validation errors are corrected."
    elif missing_fields:
        val_status = "valid_incomplete"
        elig_note = (
            f"Syntactically valid but incomplete (missing: {', '.join(missing_fields)}). "
            "Requires reviewer acknowledgment reason to approve; incomplete records may not qualify for future ML training."
        )
    else:
        val_status = "valid_for_review"
        elig_note = (
            "Passed schema and metadata completeness checks for human review. "
            "Does NOT automatically certify scientific validity or ML training readiness."
        )

    fp = _compute_dedupe_fingerprint(
        matched_mat.code if matched_mat else mat_code_in,
        prop_name,
        normalized_val,
        test_temp,
        test_rh,
        thickness,
        sample_id,
        group_id,
        replicate_id,
        meas_date,
    )

    return {
        "material_id": matched_mat.id if matched_mat else None,
        "material_code": matched_mat.code if matched_mat else (mat_code_in.upper() if mat_code_in else None),
        "material_name": matched_mat.name if matched_mat else mat_name_in,
        "food_category": food_cat,
        "property_name": prop_name,
        "normalized_value": normalized_val,
        "normalized_unit": normalized_unit,
        "conversion_factor_applied": conv_factor,
        "test_standard": test_std,
        "test_temperature_c": test_temp,
        "test_relative_humidity_pct": test_rh,
        "thickness_um": thickness,
        "sample_id": sample_id,
        "experiment_group_id": group_id,
        "replicate_id": replicate_id,
        "measurement_date": meas_date,
        "lab_organization": lab_org,
        "source_reference": source_ref,
        "measurement_uncertainty": uncertainty,
        "notes": notes,
        "data_origin": data_origin,
        "dedupe_fingerprint": fp,
        "validation_status": val_status,
        "validation_errors_json": errors,
        "validation_warnings_json": warnings,
        "missing_fields_json": missing_fields,
        "eligibility_note": elig_note,
    }


def _refresh_batch_counters(db: Session, batch: ExperimentalImportBatch) -> None:
    recs = db.query(ExperimentalDataRecord).filter_by(batch_id=batch.id).all()
    batch.total_rows = len(recs)
    batch.valid_complete_rows = sum(1 for r in recs if r.validation_status == "valid_for_review")
    batch.valid_incomplete_rows = sum(1 for r in recs if r.validation_status == "valid_incomplete")
    batch.invalid_rows = sum(1 for r in recs if r.validation_status == "invalid")
    batch.duplicate_rows = sum(1 for r in recs if r.is_duplicate)
    batch.approved_rows = sum(1 for r in recs if r.review_status == "approved")
    batch.rejected_rows = sum(1 for r in recs if r.review_status == "rejected")

    if batch.approved_rows == 0 and batch.rejected_rows == 0:
        batch.status = "import_has_invalid_rows" if batch.invalid_rows > 0 else "pending_review"
    elif batch.approved_rows + batch.rejected_rows < batch.total_rows:
        batch.status = "partially_reviewed"
    elif batch.approved_rows > 0:
        batch.status = "reviewed_approved_records"
    else:
        batch.status = "reviewed_all_rejected"


def _serialize_record(rec: ExperimentalDataRecord) -> dict[str, Any]:
    return {
        "id": rec.id,
        "batch_id": rec.batch_id,
        "row_number": rec.row_number,
        "material_id": rec.material_id,
        "material_code": rec.material_code,
        "material_name": rec.material_name,
        "food_category": rec.food_category,
        "property_name": rec.property_name,
        "raw_payload_json": rec.raw_payload_json,
        "normalized_value": rec.normalized_value,
        "normalized_unit": rec.normalized_unit,
        "conversion_factor_applied": rec.conversion_factor_applied,
        "test_standard": rec.test_standard,
        "test_temperature_c": rec.test_temperature_c,
        "test_relative_humidity_pct": rec.test_relative_humidity_pct,
        "thickness_um": rec.thickness_um,
        "sample_id": rec.sample_id,
        "experiment_group_id": rec.experiment_group_id,
        "replicate_id": rec.replicate_id,
        "measurement_date": rec.measurement_date,
        "lab_organization": rec.lab_organization,
        "source_reference": rec.source_reference,
        "measurement_uncertainty": rec.measurement_uncertainty,
        "notes": rec.notes,
        "data_origin": rec.data_origin,
        "is_duplicate": rec.is_duplicate,
        "duplicate_of_record_id": rec.duplicate_of_record_id,
        "validation_status": rec.validation_status,
        "validation_errors": rec.validation_errors_json or [],
        "validation_warnings": rec.validation_warnings_json or [],
        "missing_fields": rec.missing_fields_json or [],
        "eligibility_note": rec.eligibility_note,
        "review_status": rec.review_status,
        "reviewed_by_user_id": rec.reviewed_by_user_id,
        "reviewed_at": rec.reviewed_at.isoformat() if rec.reviewed_at else None,
        "review_reason": rec.review_reason,
        "created_at": rec.created_at.isoformat(),
        "updated_at": rec.updated_at.isoformat(),
    }


def _serialize_batch(b: ExperimentalImportBatch) -> dict[str, Any]:
    return {
        "id": b.id,
        "batch_code": b.batch_code,
        "original_filename": b.original_filename,
        "content_format": b.content_format,
        "content_sha256": b.content_sha256,
        "file_size_bytes": b.file_size_bytes,
        "uploaded_by_user_id": b.uploaded_by_user_id,
        "source_organization": b.source_organization,
        "source_reference": b.source_reference,
        "status": b.status,
        "total_rows": b.total_rows,
        "valid_complete_rows": b.valid_complete_rows,
        "valid_incomplete_rows": b.valid_incomplete_rows,
        "invalid_rows": b.invalid_rows,
        "duplicate_rows": b.duplicate_rows,
        "approved_rows": b.approved_rows,
        "rejected_rows": b.rejected_rows,
        "notes": b.notes,
        "created_at": b.created_at.isoformat(),
        "updated_at": b.updated_at.isoformat(),
        "review_disclaimer": REVIEW_DISCLAIMER,
    }


def _serialize_audit(log: DataAuditLog) -> dict[str, Any]:
    return {
        "id": log.id,
        "entity_type": log.entity_type,
        "entity_id": log.entity_id,
        "batch_id": log.batch_id,
        "action": log.action,
        "actor_user_id": log.actor_user_id,
        "reason": log.reason,
        "before_json": log.before_json,
        "after_json": log.after_json,
        "created_at": log.created_at.isoformat(),
    }


def import_experimental_file(
    db: Session,
    *,
    raw_bytes: bytes,
    filename: str,
    actor_user_id: int,
    source_organization: str | None = None,
    source_reference: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    content_format, rows = _parse_content_bytes(raw_bytes)
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    safe_name = _safe_basename(filename)

    materials = db.query(PackagingMaterial).all()
    mat_by_code = {m.code.upper(): m for m in materials}
    mat_by_name = {m.name.lower(): m for m in materials}

    existing_fps = {
        r.dedupe_fingerprint: r.id
        for r in db.query(ExperimentalDataRecord)
        .filter(
            ExperimentalDataRecord.dedupe_fingerprint.isnot(None),
            ExperimentalDataRecord.review_status != "rejected",
        )
        .all()
    }

    batch_code = f"EXP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    batch = ExperimentalImportBatch(
        batch_code=batch_code,
        original_filename=safe_name,
        content_format=content_format,
        content_sha256=sha256,
        file_size_bytes=len(raw_bytes),
        uploaded_by_user_id=actor_user_id,
        source_organization=_clean_str(source_organization),
        source_reference=_clean_str(source_reference),
        notes=_clean_str(notes),
        status="pending_review",
    )
    db.add(batch)
    db.flush()

    seen_in_batch: dict[str, int] = {}
    created_records: list[ExperimentalDataRecord] = []

    for idx, row in enumerate(rows, start=1):
        parsed = _validate_record_dict(
            row,
            mat_by_code,
            mat_by_name,
            default_org=source_organization,
            default_ref=source_reference,
        )
        fp = parsed["dedupe_fingerprint"]
        is_dup = False
        dup_of_id = None
        if fp:
            if fp in seen_in_batch:
                is_dup = True
                dup_of_id = seen_in_batch[fp]
                parsed["validation_warnings_json"].append(
                    f"Duplicate measurement detected within this import batch (matches record #{dup_of_id})."
                )
            elif fp in existing_fps:
                is_dup = True
                dup_of_id = existing_fps[fp]
                parsed["validation_warnings_json"].append(
                    f"Duplicate measurement detected against existing catalog import record #{dup_of_id}."
                )

        rec = ExperimentalDataRecord(
            batch_id=batch.id,
            row_number=idx,
            raw_payload_json=row,
            is_duplicate=is_dup,
            duplicate_of_record_id=dup_of_id,
            review_status="pending_review",
            **parsed,
        )
        db.add(rec)
        db.flush()
        if fp and fp not in seen_in_batch:
            seen_in_batch[fp] = rec.id
        created_records.append(rec)

    _refresh_batch_counters(db, batch)

    db.add(
        DataAuditLog(
            entity_type="import_batch",
            entity_id=batch.id,
            batch_id=batch.id,
            action="batch_imported",
            actor_user_id=actor_user_id,
            reason=f"Imported {len(created_records)} row(s) from '{safe_name}' ({content_format.upper()}).",
            before_json=None,
            after_json={
                "batch_code": batch.batch_code,
                "content_sha256": sha256,
                "total_rows": batch.total_rows,
                "valid_complete_rows": batch.valid_complete_rows,
                "valid_incomplete_rows": batch.valid_incomplete_rows,
                "invalid_rows": batch.invalid_rows,
                "duplicate_rows": batch.duplicate_rows,
            },
        )
    )
    db.commit()
    db.refresh(batch)
    return {
        "batch": _serialize_batch(batch),
        "records": [_serialize_record(r) for r in created_records],
    }


def list_batches(db: Session) -> list[dict[str, Any]]:
    batches = db.query(ExperimentalImportBatch).order_by(ExperimentalImportBatch.created_at.desc()).all()
    return [_serialize_batch(b) for b in batches]


def get_batch_detail(db: Session, batch_id: int) -> dict[str, Any]:
    batch = db.query(ExperimentalImportBatch).filter_by(id=batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Experimental import batch not found.")
    records = (
        db.query(ExperimentalDataRecord)
        .filter_by(batch_id=batch.id)
        .order_by(ExperimentalDataRecord.row_number.asc())
        .all()
    )
    logs = (
        db.query(DataAuditLog)
        .filter_by(batch_id=batch.id)
        .order_by(DataAuditLog.created_at.desc())
        .all()
    )
    return {
        "batch": _serialize_batch(batch),
        "records": [_serialize_record(r) for r in records],
        "audit_logs": [_serialize_audit(l) for l in logs],
    }


def get_record_detail(db: Session, record_id: int) -> dict[str, Any]:
    rec = db.query(ExperimentalDataRecord).filter_by(id=record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Experimental data record not found.")
    logs = (
        db.query(DataAuditLog)
        .filter_by(entity_type="experimental_record", entity_id=rec.id)
        .order_by(DataAuditLog.created_at.desc())
        .all()
    )
    return {
        "record": _serialize_record(rec),
        "audit_logs": [_serialize_audit(l) for l in logs],
    }


def approve_record(
    db: Session,
    *,
    record_id: int,
    actor_user_id: int,
    reason: str | None = None,
) -> dict[str, Any]:
    rec = db.query(ExperimentalDataRecord).filter_by(id=record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Experimental data record not found.")
    if rec.review_status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Record is already approved and cannot be silently overwritten.",
        )
    if rec.validation_status == "invalid":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid records cannot be approved. Correct validation errors first or reject the record.",
        )
    clean_reason = _clean_str(reason)
    if rec.validation_status == "valid_incomplete" and (not clean_reason or len(clean_reason) < 5):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Approving an incomplete record requires a review reason (min 5 characters) acknowledging missing fields.",
        )

    before = {"review_status": rec.review_status, "review_reason": rec.review_reason}
    rec.review_status = "approved"
    rec.reviewed_by_user_id = actor_user_id
    rec.reviewed_at = datetime.now(timezone.utc)
    rec.review_reason = clean_reason or "Passed admin review checklist (NOT automatically ML-training-ready)."

    batch = db.query(ExperimentalImportBatch).filter_by(id=rec.batch_id).first()
    if batch:
        _refresh_batch_counters(db, batch)

    db.add(
        DataAuditLog(
            entity_type="experimental_record",
            entity_id=rec.id,
            batch_id=rec.batch_id,
            action="record_approved",
            actor_user_id=actor_user_id,
            reason=rec.review_reason,
            before_json=before,
            after_json={"review_status": rec.review_status, "validation_status": rec.validation_status},
        )
    )
    db.commit()
    db.refresh(rec)
    return _serialize_record(rec)


def reject_record(
    db: Session,
    *,
    record_id: int,
    actor_user_id: int,
    reason: str,
) -> dict[str, Any]:
    rec = db.query(ExperimentalDataRecord).filter_by(id=record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Experimental data record not found.")
    if rec.review_status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approved records cannot be silently overwritten or rejected without an explicit governance workflow.",
        )
    clean_reason = _clean_str(reason)
    if not clean_reason or len(clean_reason) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Rejection requires a clear reason (at least 5 characters).",
        )

    before = {"review_status": rec.review_status, "review_reason": rec.review_reason}
    rec.review_status = "rejected"
    rec.reviewed_by_user_id = actor_user_id
    rec.reviewed_at = datetime.now(timezone.utc)
    rec.review_reason = clean_reason

    batch = db.query(ExperimentalImportBatch).filter_by(id=rec.batch_id).first()
    if batch:
        _refresh_batch_counters(db, batch)

    db.add(
        DataAuditLog(
            entity_type="experimental_record",
            entity_id=rec.id,
            batch_id=rec.batch_id,
            action="record_rejected",
            actor_user_id=actor_user_id,
            reason=clean_reason,
            before_json=before,
            after_json={"review_status": rec.review_status},
        )
    )
    db.commit()
    db.refresh(rec)
    return _serialize_record(rec)


def correct_record(
    db: Session,
    *,
    record_id: int,
    actor_user_id: int,
    reason: str,
    updates: dict[str, Any],
) -> dict[str, Any]:
    rec = db.query(ExperimentalDataRecord).filter_by(id=record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Experimental data record not found.")
    if rec.review_status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approved records cannot be overwritten. Raw imported values remain immutable.",
        )
    unsupported = sorted(set(updates.keys()) - ALLOWED_CORRECTION_FIELDS)
    if unsupported:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported correction field(s): {', '.join(unsupported)}.",
        )

    # Start from original raw payload merged with current normalized fields, apply updates ONLY
    # to the working validation view — `rec.raw_payload_json` itself is NEVER modified!
    before_snap = {
        "normalized_value": rec.normalized_value,
        "normalized_unit": rec.normalized_unit,
        "validation_status": rec.validation_status,
        "review_status": rec.review_status,
        "material_code": rec.material_code,
        "property_name": rec.property_name,
        "test_standard": rec.test_standard,
        "test_temperature_c": rec.test_temperature_c,
        "test_relative_humidity_pct": rec.test_relative_humidity_pct,
        "thickness_um": rec.thickness_um,
    }
    merged = dict(rec.raw_payload_json or {})
    merged.update(updates)

    materials = db.query(PackagingMaterial).all()
    mat_by_code = {m.code.upper(): m for m in materials}
    mat_by_name = {m.name.lower(): m for m in materials}

    parsed = _validate_record_dict(merged, mat_by_code, mat_by_name)
    for k, v in parsed.items():
        setattr(rec, k, v)
    rec.review_status = "pending_review"
    rec.reviewed_by_user_id = None
    rec.reviewed_at = None
    rec.review_reason = None

    batch = db.query(ExperimentalImportBatch).filter_by(id=rec.batch_id).first()
    if batch:
        _refresh_batch_counters(db, batch)

    db.add(
        DataAuditLog(
            entity_type="experimental_record",
            entity_id=rec.id,
            batch_id=rec.batch_id,
            action="record_corrected",
            actor_user_id=actor_user_id,
            reason=reason.strip(),
            before_json=before_snap,
            after_json={
                "updates_applied": updates,
                "normalized_value": rec.normalized_value,
                "normalized_unit": rec.normalized_unit,
                "validation_status": rec.validation_status,
                "review_status": rec.review_status,
            },
        )
    )
    db.commit()
    db.refresh(rec)
    return _serialize_record(rec)


def list_audit_logs(db: Session, limit: int = 100) -> list[dict[str, Any]]:
    logs = (
        db.query(DataAuditLog)
        .order_by(DataAuditLog.created_at.desc())
        .limit(max(1, min(limit, 500)))
        .all()
    )
    return [_serialize_audit(l) for l in logs]
