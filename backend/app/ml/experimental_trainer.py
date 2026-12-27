"""Phase 5 — Stage 3C: Isolated Experimental Regression Training & Evaluation Pipeline.

STRICT SCOPE GUARANTEES:
- NEVER modifies, replaces, or activates the live `SYNTHETIC_DEMO_DATA` model in
  `app.ml.model_manager` or affects live recommendation scoring/rankings.
- Writes isolated artifacts under `backend/app/ml/experimental_artifacts/` ONLY
  with `is_active = False` and `scientific_validation_readiness = "not_established"`.
- Uses Stage 3B authoritative eligibility (`eligible_preliminary`) and leakage-safe
  grouped splitting (`compute_grouped_split`). NEVER relaxes criteria or fabricates data.
- Treats all 9 supported properties strictly as separate `continuous_regression` targets.
- Keeps ALL learned preprocessing strictly inside `sklearn.pipeline.Pipeline` fit on
  training data only; `test` partition stays 100% untouched during CV & model selection.
"""

from collections import defaultdict
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
from typing import Any
import uuid

import joblib
import numpy as np
from fastapi import HTTPException, status
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy.orm import Session

from app.models.experimental import DataAuditLog, ExperimentalDataRecord
from app.services.experimental_data_service import SUPPORTED_PROPERTIES
from app.services.experimental_quality_service import (
    _load_all_assessments,
    get_property_eligibility,
)
from app.services.grouped_split_service import compute_grouped_split


DEFAULT_ARTIFACTS_ROOT = Path(__file__).resolve().parent / "experimental_artifacts"
MIN_TRAIN_ATOMIC_UNITS_FOR_CV = 3
RUN_ID_PATTERN = re.compile(r"^[a-z0-9_]+-\d{8}-\d{6}-[a-f0-9]{6}$")

STAGE_3C_DISCLAIMER = (
    "ISOLATED STAGE 3C ARTIFACT — NOT ACTIVATED. Does NOT replace the active SYNTHETIC_DEMO_DATA model "
    "or affect live Packo recommendations. Passing preliminary eligibility or CV metrics does NOT "
    "establish scientific validity or production readiness."
)


def _get_artifacts_root(override: Path | None = None) -> Path:
    root = override or Path(os.environ.get("PACKO_EXP_ARTIFACTS_DIR", str(DEFAULT_ARTIFACTS_ROOT)))
    return root.resolve()


def _select_feature_columns(property_name: str, train_records: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """Select leak-free, pre-measurement features strictly excluding the target."""
    cat_cols = ["material_code"]
    candidate_num_cols = [
        "test_temperature_c",
        "test_relative_humidity_pct",
        "thickness_um",
    ]
    # Prevent trivial target leakage: never feed thickness_um when predicting thickness
    if property_name == "thickness":
        candidate_num_cols = [c for c in candidate_num_cols if c != "thickness_um"]

    # Include numeric columns that have at least one observed value in TRAIN ONLY
    num_cols = [
        col for col in candidate_num_cols
        if any(r.get(col) is not None for r in train_records)
    ]
    return cat_cols, num_cols


def _build_preprocessor(cat_cols: list[str], num_cols: list[str]) -> ColumnTransformer:
    transformers: list[tuple[str, Any, list[str]]] = [
        (
            "cat",
            Pipeline([
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
            ]),
            cat_cols,
        )
    ]
    if num_cols:
        transformers.append(
            (
                "num",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                ]),
                num_cols,
            )
        )
    return ColumnTransformer(transformers=transformers, remainder="drop")


def _build_candidates(
    cat_cols: list[str],
    num_cols: list[str],
    seed: int,
) -> list[tuple[str, str, dict[str, Any], Pipeline]]:
    """Return ordered list (simpler first for tie-breaking) of candidate pipelines."""
    return [
        (
            "dummy_median",
            "Baseline Median Regressor",
            {"strategy": "median"},
            Pipeline([("regressor", DummyRegressor(strategy="median"))]),
        ),
        (
            "ridge",
            "Ridge Linear Regression",
            {"alpha": 1.0},
            Pipeline([
                ("prep", _build_preprocessor(cat_cols, num_cols)),
                ("regressor", Ridge(alpha=1.0)),
            ]),
        ),
        (
            "random_forest",
            "Random Forest Regressor",
            {"n_estimators": 100, "min_samples_leaf": 2, "random_state": seed, "n_jobs": 1},
            Pipeline([
                ("prep", _build_preprocessor(cat_cols, num_cols)),
                (
                    "regressor",
                    RandomForestRegressor(
                        n_estimators=100,
                        min_samples_leaf=2,
                        random_state=seed,
                        n_jobs=1,
                    ),
                ),
            ]),
        ),
        (
            "gradient_boosting",
            "Gradient Boosting Regressor",
            {"n_estimators": 80, "max_depth": 3, "learning_rate": 0.05, "random_state": seed},
            Pipeline([
                ("prep", _build_preprocessor(cat_cols, num_cols)),
                (
                    "regressor",
                    GradientBoostingRegressor(
                        n_estimators=80,
                        max_depth=3,
                        learning_rate=0.05,
                        random_state=seed,
                    ),
                ),
            ]),
        ),
    ]


def _records_to_frame_dicts(
    assessments: list[dict[str, Any]],
    orm_by_id: dict[int, ExperimentalDataRecord],
) -> list[dict[str, Any]]:
    rows = []
    for a in assessments:
        orm = orm_by_id[a["record_id"]]
        rows.append({
            **a,
            "test_temperature_c": orm.test_temperature_c,
            "test_relative_humidity_pct": orm.test_relative_humidity_pct,
            "thickness_um": orm.thickness_um,
        })
    return rows


def _to_matrix(rows: list[dict[str, Any]], cat_cols: list[str], num_cols: list[str]) -> Any:
    import pandas as pd
    cols = cat_cols + num_cols
    data = {}
    for c in cat_cols:
        data[c] = [r.get(c) if r.get(c) is not None else "UNKNOWN" for r in rows]
    for c in num_cols:
        data[c] = [float(r[c]) if r.get(c) is not None else np.nan for r in rows]
    return pd.DataFrame(data, columns=cols)


def _compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(math.sqrt(mean_squared_error(y_true, y_pred)))
    r2_val = float(r2_score(y_true, y_pred)) if len(y_true) >= 2 and np.var(y_true) > 0 else None
    return {
        "mae": round(mae, 6),
        "rmse": round(rmse, 6),
        "r2": round(r2_val, 6) if r2_val is not None else None,
        "n_samples": int(len(y_true)),
    }


def _compute_slice_metrics(
    avp_rows: list[dict[str, Any]],
    key_field: str,
) -> dict[str, dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in avp_rows:
        k = str(row.get(key_field) or "unspecified")
        buckets[k].append(row)

    out: dict[str, dict[str, Any]] = {}
    for k, items in sorted(buckets.items()):
        yt = np.array([i["actual"] for i in items], dtype=float)
        yp = np.array([i["predicted"] for i in items], dtype=float)
        m = _compute_regression_metrics(yt, yp)
        m["small_sample_warning"] = len(items) < 5
        out[k] = m
    return out


def _summarize_labs(rows: list[dict[str, Any]]) -> dict[str, Any]:
    labs = sorted({str(r.get("lab_organization") or "unspecified").strip() or "unspecified" for r in rows})
    return {"unique_lab_count": len(labs), "labs": labs}


def _build_laboratory_coverage(
    train_rows: list[dict[str, Any]],
    fold_lab_summaries: list[dict[str, Any]],
    test_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    train_cov = _summarize_labs(train_rows)
    test_cov = _summarize_labs(test_rows)
    absent_from_train = sorted(set(test_cov["labs"]) - set(train_cov["labs"]))
    has_unseen_test_labs = len(absent_from_train) > 0
    return {
        "train": train_cov,
        "validation_folds": fold_lab_summaries,
        "test": test_cov,
        "labs_in_test_absent_from_train": absent_from_train,
        "has_unseen_test_labs": has_unseen_test_labs,
        "cross_lab_generalization_note": (
            f"Test partition includes laboratory identifier(s) absent from training ({', '.join(absent_from_train)}); "
            "treat cross-lab generalization carefully due to sample size and confounding."
            if has_unseen_test_labs
            else "All test laboratories were represented in training — cross-laboratory generalization was NOT evaluated."
        ),
    }


def _build_material_generalization_summary(
    avp_rows: list[dict[str, Any]],
    train_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    train_mats = sorted({str(r.get("material_code")) for r in train_rows if r.get("material_code")})
    train_mat_set = set(train_mats)

    seen_rows: list[dict[str, Any]] = []
    unseen_rows: list[dict[str, Any]] = []
    by_material: dict[str, dict[str, Any]] = {}
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for row in avp_rows:
        mat = str(row.get("material_code") or "unspecified")
        status_label = "seen_in_train" if mat in train_mat_set else "unseen_in_train"
        row["material_seen_status"] = status_label
        if status_label == "seen_in_train":
            seen_rows.append(row)
        else:
            unseen_rows.append(row)
        grouped[mat].append(row)

    for mat, items in sorted(grouped.items()):
        yt = np.array([i["actual"] for i in items], dtype=float)
        yp = np.array([i["predicted"] for i in items], dtype=float)
        m = _compute_regression_metrics(yt, yp)
        m["small_sample_warning"] = len(items) < 5
        m["material_seen_status"] = "seen_in_train" if mat in train_mat_set else "unseen_in_train"
        by_material[mat] = m

    def _agg(subset: list[dict[str, Any]]) -> dict[str, Any]:
        if not subset:
            return {
                "record_count": 0,
                "material_codes": [],
                "metrics": None,
                "small_sample_warning": False,
            }
        yt = np.array([i["actual"] for i in subset], dtype=float)
        yp = np.array([i["predicted"] for i in subset], dtype=float)
        return {
            "record_count": len(subset),
            "material_codes": sorted({str(i.get("material_code") or "unspecified") for i in subset}),
            "metrics": _compute_regression_metrics(yt, yp),
            "small_sample_warning": len(subset) < 5,
        }

    has_unseen = len(unseen_rows) > 0
    return {
        "train_materials": train_mats,
        "by_material": by_material,
        "seen_in_train": _agg(seen_rows),
        "unseen_in_train": _agg(unseen_rows),
        "has_unseen_materials": has_unseen,
        "generalization_note": (
            "Unseen test material(s) evaluated separately from materials represented in training."
            if has_unseen
            else "No unseen materials appeared in the test partition — unseen-material generalization was NOT evaluated."
        ),
    }


def _build_validation_summary(
    fold_manifest: list[dict[str, Any]],
    test_record_count: int,
    test_group_count: int,
    test_atomic_unit_count: int,
) -> dict[str, Any]:
    return {
        "cv_strategy": "GroupKFold (train-only; final test partition excluded)",
        "n_folds": len(fold_manifest),
        "folds": [
            {
                "fold": f["fold"],
                "train_record_count": f["train_record_count"],
                "train_group_count": f["train_group_count"],
                "train_atomic_units": f["train_atomic_units"],
                "val_record_count": f["val_record_count"],
                "val_group_count": f["val_group_count"],
                "val_atomic_units": f["val_atomic_units"],
            }
            for f in fold_manifest
        ],
        "untouched_test_partition": {
            "record_count": test_record_count,
            "group_count": test_group_count,
            "atomic_unit_count": test_atomic_unit_count,
        },
        "note": (
            "GroupKFold validation folds are drawn strictly from the training partition for model selection only. "
            "The final untouched test partition is evaluated once after selection."
            if fold_manifest
            else "No validation folds recorded."
        ),
    }


def _residual_diagnostics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    res = y_true - y_pred
    return {
        "mean_residual": round(float(np.mean(res)), 6),
        "std_residual": round(float(np.std(res)), 6),
        "median_residual": round(float(np.median(res)), 6),
        "min_residual": round(float(np.min(res)), 6),
        "max_residual": round(float(np.max(res)), 6),
        "p90_abs_error": round(float(np.percentile(np.abs(res), 90)), 6),
    }


def get_training_readiness(
    db: Session,
    *,
    test_fraction: float = 0.2,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Report per-property Stage 3C training readiness without training anything."""
    results = []
    _, all_assessments = _load_all_assessments(db)
    for pname in sorted(SUPPORTED_PROPERTIES.keys()):
        elig = get_property_eligibility(db, pname)
        eligible_rows = [
            a for a in all_assessments
            if (a["property_name"] or "").lower() == pname and a["stage_flags"]["ml_task_eligible"]
        ]
        split = compute_grouped_split(eligible_rows, test_fraction=test_fraction, seed=seed)
        train_units = split.get("train", {}).get("atomic_unit_count", 0)
        blocking = list(elig["blocking_reasons"])
        if not split["is_feasible"]:
            blocking.extend(split["blocking_reasons"])
        elif train_units < MIN_TRAIN_ATOMIC_UNITS_FOR_CV:
            blocking.append(
                f"Train partition has only {train_units} atomic unit(s); "
                f"at least {MIN_TRAIN_ATOMIC_UNITS_FOR_CV} are required for grouped cross-validation."
            )
        blocking = list(dict.fromkeys(blocking))
        is_trainable = (
            elig["status"] == "eligible_preliminary"
            and split["is_feasible"]
            and split["meets_preliminary_group_floor"]
            and split["leakage_check"]["passed"]
            and train_units >= MIN_TRAIN_ATOMIC_UNITS_FOR_CV
        )
        results.append({
            "property_name": pname,
            "display_label": elig["display_label"],
            "canonical_unit": elig["canonical_unit"],
            "task_type": "continuous_regression",
            "training_status": "ready_preliminary" if is_trainable else "not_trainable",
            "preliminary_eligibility_status": elig["status"],
            "split_feasibility_status": split["split_feasibility_status"],
            "scientific_validation_readiness": "not_established",
            "eligible_records": elig["counts"]["eligible_records"],
            "independent_groups": elig["counts"]["independent_groups"],
            "atomic_unit_count": split.get("atomic_unit_count", 0),
            "material_classes": elig["counts"]["material_classes"],
            "blocking_reasons": blocking,
            "warnings": elig["warnings"],
        })
    return results


def train_experimental_property_model(
    db: Session,
    property_name: str,
    *,
    actor_user_id: int,
    test_fraction: float = 0.2,
    seed: int = 42,
    artifacts_root: Path | None = None,
) -> dict[str, Any]:
    """Train & evaluate an isolated regression model for one eligible property.

    Raises HTTP 422 (with structured reasons) if the property does not meet
    Stage 3B eligibility, grouped split feasibility, or leakage-free CV requirements.
    Never modifies active synthetic ML artifacts or live recommendation scoring.
    """
    key = property_name.strip().lower()
    if key not in SUPPORTED_PROPERTIES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported property '{property_name}'.",
        )

    spec = SUPPORTED_PROPERTIES[key]
    elig = get_property_eligibility(db, key)
    orm_records, all_assessments = _load_all_assessments(db)
    orm_by_id = {r.id: r for r in orm_records}
    eligible_assessments = [
        a for a in all_assessments
        if (a["property_name"] or "").lower() == key and a["stage_flags"]["ml_task_eligible"]
    ]
    split = compute_grouped_split(eligible_assessments, test_fraction=test_fraction, seed=seed)

    train_unit_count = split.get("train", {}).get("atomic_unit_count", 0)
    blocking = list(elig["blocking_reasons"])
    if not split["is_feasible"]:
        blocking.extend(split["blocking_reasons"])
    if not split["meets_preliminary_group_floor"]:
        blocking.append(
            f"Independent groups ({split.get('total_independent_groups', 0)}) below Stage 3B floor."
        )
    if train_unit_count < MIN_TRAIN_ATOMIC_UNITS_FOR_CV:
        blocking.append(
            f"Train partition has only {train_unit_count} atomic unit(s); "
            f"at least {MIN_TRAIN_ATOMIC_UNITS_FOR_CV} are required for train-only grouped CV."
        )
    blocking = list(dict.fromkeys(blocking))

    if (
        elig["status"] != "eligible_preliminary"
        or not split["is_feasible"]
        or not split["meets_preliminary_group_floor"]
        or not split["leakage_check"]["passed"]
        or train_unit_count < MIN_TRAIN_ATOMIC_UNITS_FOR_CV
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Property '{key}' is not trainable under Stage 3B/3C integrity rules: "
                + " | ".join(blocking)
            ),
        )

    # Build partition records (test partition stays untouched until final evaluation!)
    full_rows = _records_to_frame_dicts(eligible_assessments, orm_by_id)
    row_by_id = {r["record_id"]: r for r in full_rows}
    train_ids = split["train"]["record_ids"]
    test_ids = split["test"]["record_ids"]
    train_rows = [row_by_id[i] for i in train_ids]
    test_rows = [row_by_id[i] for i in test_ids]

    # Map each train record to its indivisible atomic unit ID for train-only GroupKFold
    # (so replicates / samples / transitive near-dup clusters stay inside one CV fold!)
    parent_map = {r["record_id"]: r["record_id"] for r in train_rows}

    def _find(x: int) -> int:
        while parent_map[x] != x:
            parent_map[x] = parent_map[parent_map[x]]
            x = parent_map[x]
        return x

    def _union(a: int, b: int) -> None:
        ra, rb = _find(a), _find(b)
        if ra != rb:
            parent_map[rb] = ra

    by_key: dict[str, list[int]] = defaultdict(list)
    for r in train_rows:
        for k_name in ("group_key", "sample_identity_key", "near_dup_cluster_id"):
            val = r.get(k_name)
            if val:
                by_key[f"{k_name}::{val}"].append(r["record_id"])
    for rids in by_key.values():
        for other in rids[1:]:
            _union(rids[0], other)

    train_groups_arr = np.array([_find(r["record_id"]) for r in train_rows])
    unique_train_units = sorted({int(g) for g in train_groups_arr})
    n_splits = min(5, len(unique_train_units))
    gkf = GroupKFold(n_splits=n_splits)

    cat_cols, num_cols = _select_feature_columns(key, train_rows)
    X_train = _to_matrix(train_rows, cat_cols, num_cols)
    y_train = np.array([float(r["normalized_value"]) for r in train_rows], dtype=float)

    candidates = _build_candidates(cat_cols, num_cols, seed)
    cv_results: list[dict[str, Any]] = []
    fold_manifest: list[dict[str, Any]] = []
    fold_lab_summaries: list[dict[str, Any]] = []
    for fold_idx, (tr_idx, val_idx) in enumerate(gkf.split(X_train, y_train, groups=train_groups_arr), start=1):
        tr_u = set(train_groups_arr[tr_idx].tolist())
        val_u = set(train_groups_arr[val_idx].tolist())
        assert len(tr_u & val_u) == 0, "CV atomic unit leakage detected"
        tr_fold_rows = [train_rows[i] for i in tr_idx]
        val_fold_rows = [train_rows[i] for i in val_idx]
        tr_group_keys = {r["group_key"] for r in tr_fold_rows if r.get("group_key")}
        val_group_keys = {r["group_key"] for r in val_fold_rows if r.get("group_key")}
        val_lab_cov = _summarize_labs(val_fold_rows)
        fold_manifest.append({
            "fold": fold_idx,
            "train_record_count": int(len(tr_idx)),
            "train_group_count": int(len(tr_group_keys)),
            "val_record_count": int(len(val_idx)),
            "val_group_count": int(len(val_group_keys)),
            "train_atomic_units": int(len(tr_u)),
            "val_atomic_units": int(len(val_u)),
            "val_record_ids": [r["record_id"] for r in val_fold_rows],
        })
        fold_lab_summaries.append({"fold": fold_idx, **val_lab_cov})

    for algo_key, algo_label, params, pipe in candidates:
        fold_maes, fold_rmses, fold_r2s = [], [], []
        for tr_idx, val_idx in gkf.split(X_train, y_train, groups=train_groups_arr):
            if algo_key == "dummy_median":
                est = DummyRegressor(strategy="median")
                est.fit(X_train.iloc[tr_idx], y_train[tr_idx])
                preds = est.predict(X_train.iloc[val_idx])
            else:
                from sklearn.base import clone
                est = clone(pipe)
                est.fit(X_train.iloc[tr_idx], y_train[tr_idx])
                preds = est.predict(X_train.iloc[val_idx])
            m = _compute_regression_metrics(y_train[val_idx], preds)
            fold_maes.append(m["mae"])
            fold_rmses.append(m["rmse"])
            if m["r2"] is not None:
                fold_r2s.append(m["r2"])
        cv_results.append({
            "algorithm_key": algo_key,
            "algorithm_label": algo_label,
            "hyperparameters": params,
            "cv_folds": n_splits,
            "mean_cv_mae": round(float(np.mean(fold_maes)), 6),
            "std_cv_mae": round(float(np.std(fold_maes)), 6),
            "mean_cv_rmse": round(float(np.mean(fold_rmses)), 6),
            "std_cv_rmse": round(float(np.std(fold_rmses)), 6),
            "mean_cv_r2": round(float(np.mean(fold_r2s)), 6) if fold_r2s else None,
        })

    baseline_cv = next(c for c in cv_results if c["algorithm_key"] == "dummy_median")
    # Select lowest mean CV RMSE (order in candidates naturally prefers simpler model on ties)
    best_cv = min(cv_results, key=lambda c: c["mean_cv_rmse"])
    selected_key, selected_label, selected_params, selected_pipe = next(
        c for c in candidates if c[0] == best_cv["algorithm_key"]
    )
    beats_baseline_cv = best_cv["mean_cv_rmse"] < baseline_cv["mean_cv_rmse"]

    # Fit baseline + selected pipeline on full TRAIN ONLY; evaluate ONCE on untouched TEST
    X_test = _to_matrix(test_rows, cat_cols, num_cols)
    y_test = np.array([float(r["normalized_value"]) for r in test_rows], dtype=float)

    baseline_pipe = DummyRegressor(strategy="median")
    baseline_pipe.fit(X_train, y_train)
    baseline_preds = baseline_pipe.predict(X_test)
    baseline_test_metrics = _compute_regression_metrics(y_test, baseline_preds)

    selected_pipe.fit(X_train, y_train)
    test_preds = selected_pipe.predict(X_test)
    test_metrics = _compute_regression_metrics(y_test, test_preds)

    beats_baseline_test = test_metrics["rmse"] < baseline_test_metrics["rmse"]
    avp_rows = [
        {
            "record_id": row["record_id"],
            "group_key": row["group_key"],
            "material_code": row["material_code"],
            "lab_organization": row.get("lab_organization") or "unspecified",
            "test_condition": (
                f"T={row.get('test_temperature_c')}°C, RH={row.get('test_relative_humidity_pct')}%, "
                f"t={row.get('thickness_um')}µm"
            ),
            "actual": round(float(y_test[i]), 6),
            "predicted": round(float(test_preds[i]), 6),
            "residual": round(float(y_test[i] - test_preds[i]), 6),
        }
        for i, row in enumerate(test_rows)
    ]

    now_utc = datetime.now(timezone.utc)
    run_id = f"{key}-{now_utc.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    root = _get_artifacts_root(artifacts_root)
    run_dir = root / key / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    split_manifest = {
        "run_id": run_id,
        "property_name": key,
        "created_at_utc": now_utc.isoformat(),
        "seed": seed,
        "test_fraction_requested": test_fraction,
        "original_independent_groups": split["total_independent_groups"],
        "final_atomic_unit_count": split["atomic_unit_count"],
        "train": split["train"],
        "test": split["test"],
        "material_classes_missing_from_test": split["material_classes_missing_from_test"],
        "material_classes_missing_from_train": split["material_classes_missing_from_train"],
        "leakage_check": split["leakage_check"],
        "cv_folds_from_train_only": fold_manifest,
    }

    report = {
        "run_id": run_id,
        "property_name": key,
        "display_label": spec["display_label"],
        "target_unit": spec["canonical_unit"],
        "task_type": "continuous_regression",
        "data_source_type": "EXPERIMENTAL_IMPORTED_DATA",
        "is_active": False,
        "activation_status": "isolated_stage_3c_not_activated",
        "scientific_validation_readiness": "not_established",
        "created_at_utc": now_utc.isoformat(),
        "actor_user_id": actor_user_id,
        "features": {
            "categorical": cat_cols,
            "numeric": num_cols,
            "note": (
                "material_code is used solely as a domain-identity covariate (NOT a target). "
                "thickness_um is excluded when predicting thickness to prevent target leakage."
            ),
        },
        "preprocessing": "Inside sklearn Pipeline (SimpleImputer + OneHotEncoder / StandardScaler fit on train only).",
        "selected_model": {
            "algorithm_key": selected_key,
            "algorithm_label": selected_label,
            "hyperparameters": selected_params,
            "beats_baseline_cv": beats_baseline_cv,
            "beats_baseline_test": beats_baseline_test,
            "improvement_note": (
                "Selected model outperformed the median baseline on untouched grouped test RMSE."
                if beats_baseline_test
                else "Selected model did NOT provide lower RMSE than the median baseline on the untouched test split."
            ),
        },
        "cv_comparison": cv_results,
        "test_metrics": test_metrics,
        "baseline_test_metrics": baseline_test_metrics,
        "mae_improvement_vs_baseline": round(baseline_test_metrics["mae"] - test_metrics["mae"], 6),
        "rmse_improvement_vs_baseline": round(baseline_test_metrics["rmse"] - test_metrics["rmse"], 6),
        "residual_diagnostics": _residual_diagnostics(y_test, test_preds),
        "validation_summary": _build_validation_summary(
            fold_manifest,
            test_record_count=split["test"]["record_count"],
            test_group_count=split["test"]["group_count"],
            test_atomic_unit_count=split["test"]["atomic_unit_count"],
        ),
        "laboratory_coverage": _build_laboratory_coverage(train_rows, fold_lab_summaries, test_rows),
        "material_generalization_summary": _build_material_generalization_summary(avp_rows, train_rows),
        "slice_metrics_by_material": _compute_slice_metrics(avp_rows, "material_code"),
        "slice_metrics_by_lab": _compute_slice_metrics(avp_rows, "lab_organization"),
        "slice_metrics_by_test_condition": _compute_slice_metrics(avp_rows, "test_condition"),
        "actual_vs_predicted": avp_rows,
        "partition_summary": {
            "original_independent_groups": split["total_independent_groups"],
            "final_atomic_unit_count": split["atomic_unit_count"],
            "train_record_count": split["train"]["record_count"],
            "train_group_count": split["train"]["group_count"],
            "train_atomic_unit_count": split["train"]["atomic_unit_count"],
            "train_class_distribution": split["train"]["class_distribution"],
            "test_record_count": split["test"]["record_count"],
            "test_group_count": split["test"]["group_count"],
            "test_atomic_unit_count": split["test"]["atomic_unit_count"],
            "test_class_distribution": split["test"]["class_distribution"],
        },
        "leakage_check": split["leakage_check"],
        "disclaimer": STAGE_3C_DISCLAIMER,
    }

    joblib.dump(selected_pipe, run_dir / "model.joblib")
    (run_dir / "split_manifest.json").write_text(json.dumps(split_manifest, indent=2), encoding="utf-8")
    (run_dir / "evaluation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Audit log entry (never store host absolute path in public JSON)
    db.add(
        DataAuditLog(
            entity_type="experimental_model_run",
            entity_id=0,
            batch_id=None,
            action="experimental_model_trained",
            actor_user_id=actor_user_id,
            reason=f"Isolated Stage 3C run '{run_id}' for '{key}' ({selected_key}; is_active=False).",
            before_json=None,
            after_json={
                "run_id": run_id,
                "property_name": key,
                "selected_algorithm": selected_key,
                "test_mae": test_metrics["mae"],
                "test_rmse": test_metrics["rmse"],
                "test_r2": test_metrics["r2"],
                "beats_baseline_test": beats_baseline_test,
                "is_active": False,
            },
        )
    )
    db.commit()
    return report


def list_training_runs(artifacts_root: Path | None = None) -> list[dict[str, Any]]:
    root = _get_artifacts_root(artifacts_root)
    if not root.exists():
        return []
    runs = []
    for report_path in sorted(root.glob("*/*/evaluation_report.json"), reverse=True):
        try:
            data = json.loads(report_path.read_text(encoding="utf-8"))
            runs.append({
                "run_id": data["run_id"],
                "property_name": data["property_name"],
                "target_unit": data["target_unit"],
                "selected_algorithm": data["selected_model"]["algorithm_key"],
                "beats_baseline_test": data["selected_model"]["beats_baseline_test"],
                "test_metrics": data["test_metrics"],
                "baseline_test_metrics": data["baseline_test_metrics"],
                "is_active": False,
                "scientific_validation_readiness": data.get("scientific_validation_readiness", "not_established"),
                "created_at_utc": data["created_at_utc"],
            })
        except Exception:
            continue
    return runs


def get_training_run_detail(run_id: str, artifacts_root: Path | None = None) -> dict[str, Any]:
    if not RUN_ID_PATTERN.match(run_id):
        raise HTTPException(status_code=404, detail="Experimental training run not found.")
    root = _get_artifacts_root(artifacts_root)
    prop = run_id.split("-")[0]
    run_dir = (root / prop / run_id).resolve()
    # Path traversal guard
    if not str(run_dir).startswith(str(root)):
        raise HTTPException(status_code=404, detail="Experimental training run not found.")
    report_path = run_dir / "evaluation_report.json"
    manifest_path = run_dir / "split_manifest.json"
    if not report_path.exists() or not manifest_path.exists():
        raise HTTPException(status_code=404, detail="Experimental training run not found.")
    return {
        "report": json.loads(report_path.read_text(encoding="utf-8")),
        "split_manifest": json.loads(manifest_path.read_text(encoding="utf-8")),
    }
