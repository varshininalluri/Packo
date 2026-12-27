"""Phase 5 — Stage 3B: Experimental Data Quality, Independence & Training Eligibility.

Derives all quality and eligibility metrics directly from existing Stage 3A
records without modifying raw payloads, approved records, catalog data, or
the active synthetic ML model.

Explicitly distinguishes five lifecycle stages:
1. `imported`                 — persisted in `experimental_data_records`
2. `schema_valid`             — validation_status in {valid_for_review, valid_incomplete}
3. `admin_approved`           — review_status == 'approved'
4. `scientifically_reviewable`— approved, complete conditions/provenance, zero hard failures, non-duplicate
5. `ml_task_eligible`         — scientifically reviewable AND tied to a documented independent group

Numerical thresholds (e.g., 100 records, 10 independent groups, 3 material classes)
are PRELIMINARY eligibility floors only — NEVER proof of scientific validity or
production model reliability.
"""

from collections import Counter, defaultdict
from typing import Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.experimental import ExperimentalDataRecord, ExperimentalImportBatch
from app.services.experimental_data_service import SUPPORTED_PROPERTIES


# Preliminary dataset eligibility floors (documented, NOT proof of model reliability)
MIN_ELIGIBLE_RECORDS = 100
MIN_INDEPENDENT_GROUPS = 10
MIN_MATERIAL_CLASSES = 3
MIN_GROUPS_PER_CLASS = 2
MAX_IMBALANCE_RATIO_WARNING = 10.0
MAX_DUPLICATE_RATE_WARNING = 0.05

# Near-duplicate detection tolerances (same material + property)
NEAR_DUP_REL_VALUE_TOL = 0.01  # 1% relative difference
NEAR_DUP_ABS_TOL_BY_PROPERTY: dict[str, float] = {
    "otr": 0.01,                 # cm3/m2_day_atm (near zero-barrier / instrument floor)
    "wvtr": 0.01,                # g/m2_day
    "co2tr": 0.05,               # cm3/m2_day_atm
    "tensile_strength": 0.1,     # MPa
    "puncture_resistance": 0.05, # N
    "seal_strength": 0.05,       # N/15mm
    "seal_temp": 1.0,            # °C
    "thickness": 0.5,            # µm
    "density": 0.005,            # g/cm3
}
NEAR_DUP_TEMP_TOL_C = 1.0
NEAR_DUP_RH_TOL_PCT = 2.0
NEAR_DUP_THICKNESS_REL_TOL = 0.05  # 5%

STAGE_DISCLAIMER = (
    "Human approval does NOT automatically imply ML training eligibility. "
    "Preliminary floors (100 records, 10 independent groups, 3 material classes) are minimum screening criteria "
    "only — NOT proof of scientific validity or model reliability. No ML models are trained or activated in Stage 3B."
)


def resolve_experimental_group(rec: ExperimentalDataRecord) -> dict[str, Any]:
    """Identify the independent experimental unit for a record without inventing IDs.

    Strict rule to prevent false independence across dates or labs:
    - `experiment_group_id` requires `lab_organization` for an independent group key.
    - `sample_id` requires `lab_organization` (measurement_date is deliberately NOT
      part of the key so re-testing the same sample on different dates stays grouped).
    - Missing `lab_organization` or missing both group/sample IDs returns
      `insufficiently_documented` (never assumed independent).
    """
    lab = (rec.lab_organization or "").strip().lower()
    grp = (rec.experiment_group_id or "").strip()
    sample = (rec.sample_id or "").strip()

    if grp and lab:
        key = f"exp_grp::{lab}::{grp.lower()}"
        return {
            "group_key": key,
            "independence_basis": "explicit_experiment_group",
            "is_independent_documented": True,
            "note": f"Grouped by explicit experiment_group_id='{grp}' and lab='{rec.lab_organization}'.",
        }
    if sample and lab:
        key = f"sample::{lab}::{sample.lower()}"
        return {
            "group_key": key,
            "independence_basis": "sample_identifier_grouped",
            "is_independent_documented": True,
            "note": (
                f"Grouped by sample_id='{sample}' and lab='{rec.lab_organization}' "
                "(replicates and repeat dates sharing this sample stay in one group)."
            ),
        }
    if (grp or sample) and not lab:
        return {
            "group_key": None,
            "independence_basis": "insufficiently_documented",
            "is_independent_documented": False,
            "note": (
                "lab_organization is missing; cannot safely disambiguate reused group/sample IDs "
                "across labs or dates. Marked insufficiently documented (no synthetic group key invented)."
            ),
        }
    return {
        "group_key": None,
        "independence_basis": "insufficiently_documented",
        "is_independent_documented": False,
        "note": (
            "Insufficient documentation to establish experimental independence "
            "(provide lab_organization plus experiment_group_id or sample_id). "
            "No synthetic group identifier was invented."
        ),
    }


def _are_near_duplicates(a: ExperimentalDataRecord, b: ExperimentalDataRecord) -> bool:
    if a.id == b.id:
        return False
    if not a.material_code or not b.material_code or a.material_code.upper() != b.material_code.upper():
        return False
    if not a.property_name or not b.property_name or a.property_name.lower() != b.property_name.lower():
        return False
    if a.normalized_value is None or b.normalized_value is None:
        return False
    if a.normalized_unit != b.normalized_unit:
        return False

    # Do NOT label intentional distinct replicates of the same sample as near-duplicates
    if (
        a.sample_id
        and b.sample_id
        and a.sample_id.strip().lower() == b.sample_id.strip().lower()
        and a.replicate_id
        and b.replicate_id
        and a.replicate_id.strip().lower() != b.replicate_id.strip().lower()
    ):
        return False

    prop_key = a.property_name.lower()
    abs_tol = NEAR_DUP_ABS_TOL_BY_PROPERTY.get(prop_key, 0.0)
    scale_tol = max(abs_tol, NEAR_DUP_REL_VALUE_TOL * max(abs(a.normalized_value), abs(b.normalized_value)))
    if abs(a.normalized_value - b.normalized_value) > scale_tol:
        return False

    if a.test_temperature_c is not None and b.test_temperature_c is not None:
        if abs(a.test_temperature_c - b.test_temperature_c) > NEAR_DUP_TEMP_TOL_C:
            return False
    if a.test_relative_humidity_pct is not None and b.test_relative_humidity_pct is not None:
        if abs(a.test_relative_humidity_pct - b.test_relative_humidity_pct) > NEAR_DUP_RH_TOL_PCT:
            return False
    if a.thickness_um is not None and b.thickness_um is not None:
        td = max(abs(a.thickness_um), abs(b.thickness_um), 1e-9)
        if abs(a.thickness_um - b.thickness_um) / td > NEAR_DUP_THICKNESS_REL_TOL:
            return False

    return True


def _build_near_duplicate_map(records: list[ExperimentalDataRecord]) -> dict[int, list[int]]:
    """Return mapping record_id -> list of near-duplicate peer record_ids."""
    near_dups: dict[int, list[int]] = defaultdict(list)
    by_mat_prop: dict[tuple[str, str], list[ExperimentalDataRecord]] = defaultdict(list)
    for r in records:
        if r.review_status == "rejected":
            continue
        if r.material_code and r.property_name and r.normalized_value is not None:
            by_mat_prop[(r.material_code.upper(), r.property_name.lower())].append(r)

    for bucket in by_mat_prop.values():
        n = len(bucket)
        for i in range(n):
            for j in range(i + 1, n):
                if _are_near_duplicates(bucket[i], bucket[j]):
                    near_dups[bucket[i].id].append(bucket[j].id)
                    near_dups[bucket[j].id].append(bucket[i].id)
    return near_dups


def _build_global_near_dup_clusters(
    records: list[ExperimentalDataRecord],
    near_dups: dict[int, list[int]],
) -> dict[int, str]:
    """Compute transitive connected-component cluster IDs over ALL non-rejected rows
    so two eligible records bridged by an intermediate non-eligible near-duplicate
    still receive the exact same `near_dup_cluster_id`.
    """
    parent = {r.id: r.id for r in records if r.review_status != "rejected"}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    for rid, peers in near_dups.items():
        if rid not in parent:
            continue
        for pid in peers:
            if pid in parent:
                union(rid, pid)

    counts = Counter(find(rid) for rid in parent)
    return {
        rid: f"nd_cluster::{find(rid)}"
        for rid in parent
        if counts[find(rid)] > 1
    }


def _detect_ambiguous_sample_warnings(records: list[ExperimentalDataRecord]) -> dict[int, list[str]]:
    """Flag samples reused across multiple materials or multiple experiment_group_ids."""
    by_lab_sample: dict[tuple[str, str], list[ExperimentalDataRecord]] = defaultdict(list)
    for r in records:
        lab = (r.lab_organization or "").strip().lower()
        sample = (r.sample_id or "").strip().lower()
        if lab and sample:
            by_lab_sample[(lab, sample)].append(r)

    warns: dict[int, list[str]] = defaultdict(list)
    for (lab, sample), bucket in by_lab_sample.items():
        mats = {r.material_code.upper() for r in bucket if r.material_code}
        grps = {(r.experiment_group_id or "").strip().lower() for r in bucket if (r.experiment_group_id or "").strip()}
        if len(mats) > 1:
            msg = (
                f"Ambiguous metadata: sample_id='{sample}' (lab='{lab}') is reused across multiple materials "
                f"({', '.join(sorted(mats))}); records are kept grouped conservatively."
            )
            for r in bucket:
                warns[r.id].append(msg)
        if len(grps) > 1:
            msg = (
                f"Ambiguous metadata: sample_id='{sample}' (lab='{lab}') appears under multiple experiment_group_ids "
                f"({', '.join(sorted(grps))}); grouped_split_service fuses them to prevent sample leakage."
            )
            for r in bucket:
                warns[r.id].append(msg)
    return warns


def assess_record_quality(
    rec: ExperimentalDataRecord,
    near_dup_ids: list[int] | None = None,
    near_dup_cluster_id: str | None = None,
    extra_warnings: list[str] | None = None,
) -> dict[str, Any]:
    hard_failures: list[str] = []
    warnings: list[str] = list(rec.validation_warnings_json or []) + list(extra_warnings or [])

    schema_valid = rec.validation_status in {"valid_for_review", "valid_incomplete"}
    admin_approved = rec.review_status == "approved"
    prop_spec = SUPPORTED_PROPERTIES.get((rec.property_name or "").lower())

    # 1. Stage 3A schema errors
    for err in rec.validation_errors_json or []:
        hard_failures.append(f"Schema validation error: {err}")

    # 2. Human approval gate
    if not admin_approved:
        hard_failures.append(
            f"Record review_status is '{rec.review_status}' (must be 'approved' before eligibility review)."
        )

    # 3. Material identity & property canonical unit checks
    if rec.material_id is None or not rec.material_code:
        hard_failures.append("Material is not linked to a known catalog packaging_material.")
    if not prop_spec:
        hard_failures.append(f"Property '{rec.property_name}' is not supported for eligibility evaluation.")
    else:
        if rec.normalized_value is None or rec.normalized_unit != prop_spec["canonical_unit"]:
            hard_failures.append(
                f"Normalized measurement or canonical unit '{prop_spec['canonical_unit']}' is missing."
            )
        elif rec.normalized_value < prop_spec["min_value"] or rec.normalized_value > prop_spec["max_value"]:
            hard_failures.append(
                f"Normalized value {rec.normalized_value:g} {rec.normalized_unit} is outside physical bounds."
            )

        # Required test conditions for scientific reviewability
        cond_vals = {
            "test_standard": rec.test_standard,
            "test_temperature_c": rec.test_temperature_c,
            "test_relative_humidity_pct": rec.test_relative_humidity_pct,
            "thickness_um": rec.thickness_um,
        }
        missing_conds = [c for c in prop_spec["required_conditions"] if cond_vals.get(c) is None]
        if missing_conds:
            hard_failures.append(
                f"Missing required test condition(s) for '{rec.property_name}': {', '.join(missing_conds)}."
            )
        if rec.test_standard:
            recognized = [s.lower() for s in prop_spec["recognized_standards"]]
            if not any(std in rec.test_standard.lower() for std in recognized):
                warnings.append(
                    f"Unrecognized test_standard '{rec.test_standard}' for '{rec.property_name}'."
                )

    # 4. Data origin separation (never mix synthetic/literature/estimated)
    if rec.data_origin != "imported_experimental":
        hard_failures.append(
            f"data_origin='{rec.data_origin}' is not permitted in experimental ML eligibility pools."
        )

    # 5. Provenance completeness
    missing_prov = []
    if not (rec.lab_organization or "").strip():
        missing_prov.append("lab_organization")
    if not (rec.source_reference or "").strip():
        missing_prov.append("source_reference")
    if missing_prov:
        hard_failures.append(f"Missing provenance metadata: {', '.join(missing_prov)}.")
    if not (rec.measurement_date or "").strip():
        warnings.append("Missing measurement_date (recommended for auditability).")
    if not (rec.measurement_uncertainty or "").strip():
        warnings.append("Measurement uncertainty not reported (recommended for weighted calibration).")

    # 6. Duplicate & near-duplicate contamination
    if rec.is_duplicate:
        hard_failures.append(
            f"Exact duplicate of record #{rec.duplicate_of_record_id}; excluded from independent eligibility."
        )
    peer_near_dups = sorted(set(near_dup_ids or []))
    if peer_near_dups:
        warnings.append(
            f"Potential near-duplicate of record(s) {peer_near_dups[:5]}; grouped together to prevent split leakage."
        )

    # 7. Experimental independence
    group_info = resolve_experimental_group(rec)
    if not group_info["is_independent_documented"]:
        hard_failures.append(group_info["note"])

    # Deduplicate messages preserving order
    hard_failures = list(dict.fromkeys(hard_failures))
    warnings = list(dict.fromkeys(warnings))

    scientifically_reviewable = (
        admin_approved
        and schema_valid
        and not rec.is_duplicate
        and not any("Missing required test condition" in h or "Missing provenance" in h or "Schema validation error" in h or "canonical unit" in h or "Material is not linked" in h for h in hard_failures)
    )
    ml_task_eligible = len(hard_failures) == 0

    return {
        "record_id": rec.id,
        "batch_id": rec.batch_id,
        "row_number": rec.row_number,
        "material_id": rec.material_id,
        "material_code": rec.material_code,
        "material_name": rec.material_name,
        "property_name": rec.property_name,
        "normalized_value": rec.normalized_value,
        "normalized_unit": rec.normalized_unit,
        "validation_status": rec.validation_status,
        "review_status": rec.review_status,
        "data_origin": rec.data_origin,
        "is_duplicate": rec.is_duplicate,
        "near_duplicate_record_ids": peer_near_dups,
        "near_dup_cluster_id": near_dup_cluster_id,
        "group_key": group_info["group_key"],
        "sample_identity_key": (
            f"sample::{(rec.lab_organization or '').strip().lower()}::{(rec.sample_id or '').strip().lower()}"
            if (rec.lab_organization or "").strip() and (rec.sample_id or "").strip()
            else None
        ),
        "independence_basis": group_info["independence_basis"],
        "is_independent_documented": group_info["is_independent_documented"],
        "stage_flags": {
            "imported": True,
            "schema_valid": schema_valid,
            "admin_approved": admin_approved,
            "scientifically_reviewable": scientifically_reviewable,
            "ml_task_eligible": ml_task_eligible,
        },
        "eligibility_status": "eligible" if ml_task_eligible else "ineligible",
        "hard_failures": hard_failures,
        "warnings": warnings,
        "missing_fields": list(rec.missing_fields_json or []),
        "lab_organization": rec.lab_organization,
        "source_reference": rec.source_reference,
        "measurement_date": rec.measurement_date,
        "sample_id": rec.sample_id,
        "experiment_group_id": rec.experiment_group_id,
        "replicate_id": rec.replicate_id,
    }


def _evaluate_property_dataset(
    property_name: str,
    assessments: list[dict[str, Any]],
) -> dict[str, Any]:
    spec = SUPPORTED_PROPERTIES[property_name]
    prop_all = [a for a in assessments if (a["property_name"] or "").lower() == property_name]
    approved = [a for a in prop_all if a["stage_flags"]["admin_approved"]]
    eligible = [a for a in prop_all if a["stage_flags"]["ml_task_eligible"]]

    group_keys = {a["group_key"] for a in eligible if a["group_key"]}
    class_counts = Counter(a["material_code"] for a in eligible if a["material_code"])
    class_groups: dict[str, set[str]] = defaultdict(set)
    for a in eligible:
        if a["material_code"] and a["group_key"]:
            class_groups[a["material_code"]].add(a["group_key"])

    classes_with_min_groups = sum(1 for gs in class_groups.values() if len(gs) >= MIN_GROUPS_PER_CLASS)
    dup_count = sum(1 for a in approved if a["is_duplicate"] or a["near_duplicate_record_ids"])
    dup_rate = round(dup_count / len(approved), 4) if approved else 0.0

    imbalance_ratio = None
    if len(class_counts) >= 2:
        imbalance_ratio = round(max(class_counts.values()) / max(min(class_counts.values()), 1), 2)

    blocking_reasons: list[str] = []
    warnings: list[str] = []

    if len(eligible) < MIN_ELIGIBLE_RECORDS:
        blocking_reasons.append(
            f"Only {len(eligible)} eligible record(s) for '{property_name}'; preliminary floor is {MIN_ELIGIBLE_RECORDS}."
        )
    if len(group_keys) < MIN_INDEPENDENT_GROUPS:
        blocking_reasons.append(
            f"Only {len(group_keys)} independent experimental group(s); minimum required is {MIN_INDEPENDENT_GROUPS} "
            "for grouped validation (correlated replicates do not count as independent observations)."
        )
    if len(class_counts) < MIN_MATERIAL_CLASSES:
        blocking_reasons.append(
            f"Only {len(class_counts)} material class(es) represented; minimum required is {MIN_MATERIAL_CLASSES}."
        )
    if classes_with_min_groups < min(2, MIN_MATERIAL_CLASSES):
        blocking_reasons.append(
            f"Insufficient material classes spanning ≥{MIN_GROUPS_PER_CLASS} independent groups (found {classes_with_min_groups})."
        )

    if imbalance_ratio is not None and imbalance_ratio > MAX_IMBALANCE_RATIO_WARNING:
        warnings.append(
            f"Material class imbalance ratio is {imbalance_ratio}:1 (> {MAX_IMBALANCE_RATIO_WARNING}:1 threshold)."
        )
    if dup_rate > MAX_DUPLICATE_RATE_WARNING:
        warnings.append(
            f"Duplicate / near-duplicate rate among approved rows is {dup_rate * 100:.1f}% (> {MAX_DUPLICATE_RATE_WARNING * 100:.0f}%)."
        )
    missing_cond_rows = sum(
        1 for a in approved if any("Missing required test condition" in h for h in a["hard_failures"])
    )
    if missing_cond_rows:
        warnings.append(
            f"{missing_cond_rows} approved record(s) lack required test conditions for '{property_name}'."
        )

    # Test condition coverage summary among eligible rows
    cond_coverage = {}
    for cond in spec["required_conditions"]:
        present = sum(1 for a in eligible if cond not in (a["missing_fields"] or []))
        cond_coverage[cond] = round(present / len(eligible), 3) if eligible else 0.0

    # Unit consistency among approved rows
    units_seen = sorted({a["normalized_unit"] for a in approved if a["normalized_unit"]})

    dataset_status = "eligible_preliminary" if not blocking_reasons else "ineligible"

    return {
        "property_name": property_name,
        "display_label": spec["display_label"],
        "canonical_unit": spec["canonical_unit"],
        "task_type": "continuous_regression",
        "material_coverage_note": (
            "material_code tracks packaging-material domain coverage and grouping only — "
            "it is NOT a classification target. All 9 supported properties are continuous regression targets."
        ),
        "status": dataset_status,
        "preliminary_eligibility_status": dataset_status,
        "scientific_validation_readiness": "not_established",
        "thresholds": {
            "min_eligible_records": MIN_ELIGIBLE_RECORDS,
            "min_independent_groups": MIN_INDEPENDENT_GROUPS,
            "min_material_classes": MIN_MATERIAL_CLASSES,
            "min_groups_per_class": MIN_GROUPS_PER_CLASS,
            "max_imbalance_ratio_warning": MAX_IMBALANCE_RATIO_WARNING,
            "max_duplicate_rate_warning": MAX_DUPLICATE_RATE_WARNING,
        },
        "counts": {
            "total_records": len(prop_all),
            "approved_records": len(approved),
            "eligible_records": len(eligible),
            "ineligible_records": len(prop_all) - len(eligible),
            "independent_groups": len(group_keys),
            "material_classes": len(class_counts),
            "classes_with_min_groups": classes_with_min_groups,
            "duplicate_or_near_duplicate_approved": dup_count,
        },
        "duplicate_rate": dup_rate,
        "class_distribution": dict(class_counts.most_common()),
        "groups_per_class": {k: len(v) for k, v in sorted(class_groups.items())},
        "imbalance_ratio": imbalance_ratio,
        "units_present": units_seen,
        "test_condition_coverage": cond_coverage,
        "blocking_reasons": blocking_reasons,
        "warnings": warnings,
        "disclaimer": STAGE_DISCLAIMER,
    }


def _load_all_assessments(db: Session) -> tuple[list[ExperimentalDataRecord], list[dict[str, Any]]]:
    records = db.query(ExperimentalDataRecord).order_by(ExperimentalDataRecord.id.asc()).all()
    near_dups = _build_near_duplicate_map(records)
    clusters = _build_global_near_dup_clusters(records, near_dups)
    amb_warns = _detect_ambiguous_sample_warnings(records)
    assessments = [
        assess_record_quality(
            r,
            near_dup_ids=near_dups.get(r.id),
            near_dup_cluster_id=clusters.get(r.id),
            extra_warnings=amb_warns.get(r.id),
        )
        for r in records
    ]
    return records, assessments


def get_quality_summary(db: Session) -> dict[str, Any]:
    records, assessments = _load_all_assessments(db)
    total_batches = db.query(ExperimentalImportBatch).count()

    funnel = {
        "imported": len(assessments),
        "schema_valid": sum(1 for a in assessments if a["stage_flags"]["schema_valid"]),
        "admin_approved": sum(1 for a in assessments if a["stage_flags"]["admin_approved"]),
        "scientifically_reviewable": sum(1 for a in assessments if a["stage_flags"]["scientifically_reviewable"]),
        "ml_task_eligible": sum(1 for a in assessments if a["stage_flags"]["ml_task_eligible"]),
    }

    mat_dist = Counter(a["material_code"] for a in assessments if a["material_code"])
    prop_dist = Counter(a["property_name"] for a in assessments if a["property_name"])
    missing_cond_counter: Counter[str] = Counter()
    for a in assessments:
        for mf in a["missing_fields"]:
            missing_cond_counter[mf] += 1

    indep_groups = {a["group_key"] for a in assessments if a["group_key"]}
    undoc_indep = sum(1 for a in assessments if not a["is_independent_documented"])

    per_property = [
        _evaluate_property_dataset(pname, assessments)
        for pname in sorted(SUPPORTED_PROPERTIES.keys())
    ]

    return {
        "total_batches": total_batches,
        "funnel_counts": funnel,
        "review_counts": {
            "pending_review": sum(1 for a in assessments if a["review_status"] == "pending_review"),
            "approved": sum(1 for a in assessments if a["review_status"] == "approved"),
            "rejected": sum(1 for a in assessments if a["review_status"] == "rejected"),
        },
        "validation_counts": {
            "valid_for_review": sum(1 for a in assessments if a["validation_status"] == "valid_for_review"),
            "valid_incomplete": sum(1 for a in assessments if a["validation_status"] == "valid_incomplete"),
            "invalid": sum(1 for a in assessments if a["validation_status"] == "invalid"),
        },
        "eligibility_counts": {
            "eligible": sum(1 for a in assessments if a["eligibility_status"] == "eligible"),
            "ineligible": sum(1 for a in assessments if a["eligibility_status"] == "ineligible"),
        },
        "duplicate_stats": {
            "exact_duplicates": sum(1 for a in assessments if a["is_duplicate"]),
            "near_duplicate_records": sum(1 for a in assessments if a["near_duplicate_record_ids"]),
        },
        "independent_groups_total": len(indep_groups),
        "insufficiently_documented_independence_count": undoc_indep,
        "material_class_distribution": dict(mat_dist.most_common()),
        "property_distribution": dict(prop_dist.most_common()),
        "missing_condition_warnings": dict(missing_cond_counter.most_common()),
        "property_eligibility": per_property,
        "disclaimer": STAGE_DISCLAIMER,
    }


def list_record_quality(
    db: Session,
    *,
    property_name: str | None = None,
    material_code: str | None = None,
    batch_id: int | None = None,
    review_status: str | None = None,
    eligibility_status: str | None = None,
    validation_status: str | None = None,
) -> list[dict[str, Any]]:
    _, assessments = _load_all_assessments(db)
    out = []
    for a in assessments:
        if property_name and (a["property_name"] or "").lower() != property_name.strip().lower():
            continue
        if material_code and (a["material_code"] or "").upper() != material_code.strip().upper():
            continue
        if batch_id is not None and a["batch_id"] != batch_id:
            continue
        if review_status and a["review_status"] != review_status:
            continue
        if eligibility_status and a["eligibility_status"] != eligibility_status:
            continue
        if validation_status and a["validation_status"] != validation_status:
            continue
        out.append(a)
    return out


def get_record_quality_detail(db: Session, record_id: int) -> dict[str, Any]:
    records, assessments = _load_all_assessments(db)
    target = next((a for a in assessments if a["record_id"] == record_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Experimental data record not found.")
    return target


def get_all_eligibility(db: Session) -> list[dict[str, Any]]:
    _, assessments = _load_all_assessments(db)
    return [_evaluate_property_dataset(pname, assessments) for pname in sorted(SUPPORTED_PROPERTIES.keys())]


def get_property_eligibility(db: Session, property_name: str) -> dict[str, Any]:
    key = property_name.strip().lower()
    if key not in SUPPORTED_PROPERTIES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported property '{property_name}'. Supported: {', '.join(sorted(SUPPORTED_PROPERTIES.keys()))}.",
        )
    _, assessments = _load_all_assessments(db)
    return _evaluate_property_dataset(key, assessments)


def get_groups_summary(db: Session) -> dict[str, Any]:
    _, assessments = _load_all_assessments(db)
    groups: dict[str, dict[str, Any]] = {}
    undocumented_ids: list[int] = []

    for a in assessments:
        gk = a["group_key"]
        if not gk:
            undocumented_ids.append(a["record_id"])
            continue
        if gk not in groups:
            groups[gk] = {
                "group_key": gk,
                "independence_basis": a["independence_basis"],
                "record_count": 0,
                "eligible_record_count": 0,
                "material_codes": set(),
                "properties": set(),
                "batch_ids": set(),
                "labs": set(),
                "measurement_dates": set(),
            }
        entry = groups[gk]
        entry["record_count"] += 1
        if a["stage_flags"]["ml_task_eligible"]:
            entry["eligible_record_count"] += 1
        if a["material_code"]:
            entry["material_codes"].add(a["material_code"])
        if a["property_name"]:
            entry["properties"].add(a["property_name"])
        entry["batch_ids"].add(a["batch_id"])
        if a["lab_organization"]:
            entry["labs"].add(a["lab_organization"])
        if a["measurement_date"]:
            entry["measurement_dates"].add(a["measurement_date"])

    serialized = [
        {
            "group_key": g["group_key"],
            "independence_basis": g["independence_basis"],
            "record_count": g["record_count"],
            "eligible_record_count": g["eligible_record_count"],
            "material_codes": sorted(g["material_codes"]),
            "properties": sorted(g["properties"]),
            "batch_ids": sorted(g["batch_ids"]),
            "labs": sorted(g["labs"]),
            "measurement_dates": sorted(g["measurement_dates"]),
        }
        for _, g in sorted(groups.items())
    ]

    return {
        "total_independent_groups": len(serialized),
        "insufficiently_documented_record_count": len(undocumented_ids),
        "insufficiently_documented_record_ids": undocumented_ids,
        "groups": serialized,
        "disclaimer": (
            "Replicates sharing an explicit experiment_group_id or sample_id are kept together "
            "as one independent experimental unit. No synthetic group identifiers are created."
        ),
    }
