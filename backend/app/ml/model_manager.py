"""ML Model Manager — Scikit-learn Recommendation & Shelf-Life Pipelines.

Maintains strict separation between synthetic demonstration training data and
real experimental validation data. Artifacts are cached via joblib so startup
and inference stay fast, and can be retrained by an administrator.
"""

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from app.core.config import settings
from app.ml.dataset_generator import generate_synthetic_dataset

logger = logging.getLogger("packsense.ml")

CATEGORICAL_FEATURES = ["food_category", "processing_condition", "storage_type"]
NUMERIC_FEATURES = [
    "moisture_content_pct",
    "fat_content_pct",
    "ph_value",
    "water_activity",
    "respiration_rate_ml_o2_kg_h",
    "storage_temp_c",
    "relative_humidity_pct",
    "desired_shelf_life_days",
    "transport_duration_hours",
]


def _build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
            ("num", StandardScaler(), NUMERIC_FEATURES),
        ]
    )


class MLModelManager:
    def __init__(self, models_dir: Path | None = None):
        self.models_dir = models_dir or settings.ml_models_path
        self.classifier_path = self.models_dir / "rf_packaging_classifier.joblib"
        self.regressor_path = self.models_dir / "rf_shelflife_regressor.joblib"
        self.metadata_path = self.models_dir / "model_metadata.joblib"
        self.classifier: Pipeline | None = None
        self.regressor: Pipeline | None = None
        self.metadata: dict[str, Any] = {}

    def ensure_loaded(self) -> None:
        if self.classifier is not None and self.regressor is not None:
            return
        if self.classifier_path.exists() and self.regressor_path.exists() and self.metadata_path.exists():
            try:
                self.classifier = joblib.load(self.classifier_path)
                self.regressor = joblib.load(self.regressor_path)
                self.metadata = joblib.load(self.metadata_path)
                logger.info("Loaded ML artifacts from %s", self.models_dir)
                return
            except Exception as exc:
                logger.warning("Failed to load cached ML models (%s); retraining.", exc)
        self.train_and_save()

    def train_and_save(self, n_samples: int = 1200) -> dict[str, Any]:
        logger.info("Training scikit-learn RandomForest pipelines on SYNTHETIC demonstration dataset (n=%d).", n_samples)
        df = generate_synthetic_dataset(n_samples=n_samples, random_state=42)
        X = df[CATEGORICAL_FEATURES + NUMERIC_FEATURES]
        y_cls = df["target_material_code"]
        y_reg = df["synthetic_achieved_shelf_life_days"]

        clf = Pipeline(
            steps=[
                ("preprocessor", _build_preprocessor()),
                (
                    "model",
                    RandomForestClassifier(
                        n_estimators=120,
                        max_depth=14,
                        random_state=42,
                        n_jobs=-1,
                    ),
                ),
            ]
        )
        reg = Pipeline(
            steps=[
                ("preprocessor", _build_preprocessor()),
                (
                    "model",
                    RandomForestRegressor(
                        n_estimators=100,
                        max_depth=12,
                        random_state=42,
                        n_jobs=-1,
                    ),
                ),
            ]
        )

        # Compute internal synthetic cross-validation scores (explicitly labeled synthetic!)
        cls_cv = cross_val_score(clf, X, y_cls, cv=3, scoring="accuracy")
        reg_cv = cross_val_score(reg, X, y_reg, cv=3, scoring="r2")

        clf.fit(X, y_cls)
        reg.fit(X, y_reg)

        # Extract grouped top feature importances
        rf_model: RandomForestClassifier = clf.named_steps["model"]
        feat_names = clf.named_steps["preprocessor"].get_feature_names_out()
        raw_imp = list(zip(feat_names, rf_model.feature_importances_))
        raw_imp.sort(key=lambda x: x[1], reverse=True)
        top_features = [
            {"feature": str(name).replace("num__", "").replace("cat__", ""), "importance": round(float(val), 4)}
            for name, val in raw_imp[:10]
        ]

        self.classifier = clf
        self.regressor = reg
        self.metadata = {
            "algorithm_classifier": "RandomForestClassifier (scikit-learn)",
            "algorithm_regressor": "RandomForestRegressor (scikit-learn)",
            "data_source_type": "SYNTHETIC_DEMO_DATA",
            "scientific_validation_status": "NOT experimentally validated — synthetic demonstration dataset only",
            "training_samples": n_samples,
            "classes_supported": list(clf.classes_),
            "synthetic_cv_accuracy_mean": round(float(np.mean(cls_cv)), 3),
            "synthetic_cv_r2_mean": round(float(np.mean(reg_cv)), 3),
            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            "top_features": top_features,
            "limitations": [
                "Model is trained on a synthetic dataset generated from food-science heuristics, NOT laboratory shelf-life or packaging trial records.",
                "Internal cross-validation metrics reflect agreement with synthetic heuristics only — do NOT interpret as real-world predictive accuracy.",
                "Design supports drop-in replacement with validated experimental datasets in future iterations.",
            ],
        }

        self.models_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(clf, self.classifier_path)
        joblib.dump(reg, self.regressor_path)
        joblib.dump(self.metadata, self.metadata_path)
        return self.metadata

    def _to_feature_frame(self, food_input: dict[str, Any]) -> pd.DataFrame:
        aw = food_input.get("water_activity")
        if aw is None:
            # Conservative fallback estimate from moisture if omitted
            m = float(food_input.get("moisture_content_pct", 50.0))
            aw = 0.35 if m < 10 else (0.65 if m < 25 else 0.96)
        resp = float(food_input.get("respiration_rate_ml_o2_kg_h") or 0.0)
        row = {
            "food_category": str(food_input.get("food_category", "Processed Foods")),
            "processing_condition": str(food_input.get("processing_condition", "processed")),
            "storage_type": str(food_input.get("storage_type", "ambient")),
            "moisture_content_pct": float(food_input.get("moisture_content_pct", 50.0)),
            "fat_content_pct": float(food_input.get("fat_content_pct", 5.0)),
            "ph_value": float(food_input.get("ph_value", 6.0)),
            "water_activity": float(aw),
            "respiration_rate_ml_o2_kg_h": resp,
            "storage_temp_c": float(food_input.get("storage_temp_c", 20.0)),
            "relative_humidity_pct": float(food_input.get("relative_humidity_pct", 60.0)),
            "desired_shelf_life_days": int(food_input.get("desired_shelf_life_days", 30)),
            "transport_duration_hours": float(food_input.get("transport_duration_hours", 24.0)),
        }
        return pd.DataFrame([row])

    def predict_material_signals(self, food_input: dict[str, Any]) -> dict[str, float]:
        """Return normalized relative signal scores (0–100) — NOT validated probabilities."""
        self.ensure_loaded()
        X = self._to_feature_frame(food_input)
        probs = self.classifier.predict_proba(X)[0]
        classes = self.classifier.classes_
        max_p = max(float(p) for p in probs) if len(probs) else 1.0
        if max_p <= 0:
            max_p = 1.0
        # Scale relative to top class to keep signal clearly distinct from calibrated probabilities
        return {str(cls): round(min(100.0, (float(p) / max_p) * 100.0), 1) for cls, p in zip(classes, probs)}

    def predict_shelf_life_days(self, food_input: dict[str, Any]) -> float:
        self.ensure_loaded()
        X = self._to_feature_frame(food_input)
        pred = float(self.regressor.predict(X)[0])
        return max(1.0, round(pred, 1))

    def get_model_info(self) -> dict[str, Any]:
        self.ensure_loaded()
        return dict(self.metadata)


ml_manager = MLModelManager()
