"""Phase 5 — Stage 3B: Leakage-Safe Grouped Splitting Utility (Prepared for Stage 3C).

NO model training or model evaluation occurs in Stage 3B.

Guarantees:
1. Union-Find atomic units fuse any records that share:
   - the same independent `group_key`,
   - the same physical `sample_identity_key` (lab + sample_id, even across
     different experiment_group_ids or repeat measurement dates), OR
   - a global transitive `near_dup_cluster_id` (even bridged through
     non-eligible intermediate rows) or direct near-duplicate peer link.
2. Atomic units NEVER cross between train and test partitions.
3. Deterministic class-balanced greedy assignment governed by `seed`.
4. Strict holdout requirement: BOTH train and test must contain >= 2 independent
   atomic units; otherwise returns explicit `infeasible` without relaxing constraints.
5. Keeps `preliminary_eligibility_status`, `split_feasibility_status`, and
   `scientific_validation_readiness` strictly separate.
"""

from collections import Counter, defaultdict
import random
from typing import Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.services.experimental_data_service import SUPPORTED_PROPERTIES
from app.services.experimental_quality_service import (
    MIN_INDEPENDENT_GROUPS,
    STAGE_DISCLAIMER,
    _load_all_assessments,
)


MIN_ATOMIC_GROUPS_FOR_SPLIT = 4
MIN_GROUPS_PER_PARTITION = 2


class _UnionFind:
    def __init__(self, items: list[int]) -> None:
        self.parent = {x: x for x in items}

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def compute_grouped_split(
    eligible_records: list[dict[str, Any]],
    *,
    test_fraction: float = 0.2,
    seed: int = 42,
) -> dict[str, Any]:
    """Deterministically split eligible records into train/test with zero group,
    replicate, physical-sample, or transitive near-duplicate leakage.
    """
    if not (0.05 <= test_fraction <= 0.5):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="test_fraction must be between 0.05 and 0.50.",
        )

    rec_by_id = {r["record_id"]: r for r in eligible_records}
    ids = sorted(rec_by_id.keys())
    if not ids:
        return {
            "is_feasible": False,
            "split_feasibility_status": "infeasible",
            "scientific_validation_readiness": "not_established",
            "meets_preliminary_group_floor": False,
            "test_fraction_requested": test_fraction,
            "seed": seed,
            "atomic_unit_count": 0,
            "total_independent_groups": 0,
            "blocking_reasons": ["Zero ML-task-eligible records available for this property."],
            "material_classes_missing_from_test": [],
            "material_classes_missing_from_train": [],
            "train": {"group_count": 0, "record_count": 0, "class_distribution": {}, "group_keys": [], "record_ids": []},
            "test": {"group_count": 0, "record_count": 0, "class_distribution": {}, "group_keys": [], "record_ids": []},
            "leakage_check": {
                "overlapping_group_keys": 0,
                "overlapping_sample_identities": 0,
                "overlapping_near_dup_clusters": 0,
                "overlapping_near_dup_pairs": 0,
                "overlapping_atomic_units": 0,
                "passed": True,
            },
            "disclaimer": STAGE_DISCLAIMER,
        }

    uf = _UnionFind(ids)
    by_group_key: dict[str, list[int]] = defaultdict(list)
    by_sample_identity: dict[str, list[int]] = defaultdict(list)
    by_cluster: dict[str, list[int]] = defaultdict(list)

    for rid in ids:
        rec = rec_by_id[rid]
        if rec.get("group_key"):
            by_group_key[rec["group_key"]].append(rid)
        if rec.get("sample_identity_key"):
            by_sample_identity[rec["sample_identity_key"]].append(rid)
        if rec.get("near_dup_cluster_id"):
            by_cluster[rec["near_dup_cluster_id"]].append(rid)

    for mapping in (by_group_key, by_sample_identity, by_cluster):
        for rids in mapping.values():
            first = rids[0]
            for other in rids[1:]:
                uf.union(first, other)

    id_set = set(ids)
    for rid in ids:
        for peer_id in rec_by_id[rid].get("near_duplicate_record_ids", []):
            if peer_id in id_set:
                uf.union(rid, peer_id)

    units_map: dict[int, list[int]] = defaultdict(list)
    for rid in ids:
        units_map[uf.find(rid)].append(rid)

    atomic_units = [
        {
            "unit_id": uid,
            "record_ids": sorted(rids),
            "group_keys": sorted({rec_by_id[r]["group_key"] for r in rids if rec_by_id[r].get("group_key")}),
            "class_counts": Counter(rec_by_id[r]["material_code"] for r in rids if rec_by_id[r].get("material_code")),
        }
        for uid, rids in sorted(units_map.items())
    ]

    total_groups = len({gk for u in atomic_units for gk in u["group_keys"]})
    if len(atomic_units) < MIN_ATOMIC_GROUPS_FOR_SPLIT:
        return {
            "is_feasible": False,
            "split_feasibility_status": "infeasible",
            "scientific_validation_readiness": "not_established",
            "meets_preliminary_group_floor": False,
            "test_fraction_requested": test_fraction,
            "seed": seed,
            "atomic_unit_count": len(atomic_units),
            "total_independent_groups": total_groups,
            "blocking_reasons": [
                f"Only {len(atomic_units)} independent atomic group(s) available; at least "
                f"{MIN_ATOMIC_GROUPS_FOR_SPLIT} are required to construct a grouped split with "
                f"≥{MIN_GROUPS_PER_PARTITION} groups per partition "
                f"(preliminary floor for evaluation is {MIN_INDEPENDENT_GROUPS})."
            ],
            "material_classes_missing_from_test": [],
            "material_classes_missing_from_train": [],
            "train": {"group_count": 0, "record_count": 0, "class_distribution": {}, "group_keys": [], "record_ids": []},
            "test": {"group_count": 0, "record_count": 0, "class_distribution": {}, "group_keys": [], "record_ids": []},
            "leakage_check": {
                "overlapping_group_keys": 0,
                "overlapping_sample_identities": 0,
                "overlapping_near_dup_clusters": 0,
                "overlapping_near_dup_pairs": 0,
                "overlapping_atomic_units": 0,
                "passed": True,
            },
            "disclaimer": STAGE_DISCLAIMER,
        }

    # Deterministic seeded shuffle over atomic units avoids biasing the test
    # partition toward larger multi-replicate or fused near-duplicate clusters.
    rng = random.Random(seed)
    shuffled = list(atomic_units)
    rng.shuffle(shuffled)

    total_records = len(ids)
    target_test_records = max(1, round(total_records * test_fraction))
    target_test_units = max(1, min(len(atomic_units) - MIN_GROUPS_PER_PARTITION, round(len(atomic_units) * test_fraction)))

    total_class_counts = Counter(rec_by_id[r]["material_code"] for r in ids if rec_by_id[r].get("material_code"))
    target_test_class = {c: cnt * test_fraction for c, cnt in total_class_counts.items()}

    train_units: list[dict[str, Any]] = []
    test_units: list[dict[str, Any]] = []
    test_class_counts: Counter[str] = Counter()
    test_rec_count = 0

    for u in shuffled:
        remaining_train_if_test = len(atomic_units) - (len(test_units) + 1)
        if remaining_train_if_test < MIN_GROUPS_PER_PARTITION:
            train_units.append(u)
            continue

        gain_if_test = 0.0
        for cls, cnt in u["class_counts"].items():
            cur_err = abs(test_class_counts[cls] - target_test_class[cls])
            new_err = abs((test_class_counts[cls] + cnt) - target_test_class[cls])
            gain_if_test += (cur_err - new_err)

        need_more_units = len(test_units) < target_test_units
        need_more_recs = test_rec_count < target_test_records

        if need_more_units and (gain_if_test >= 0 or need_more_recs):
            test_units.append(u)
            test_class_counts.update(u["class_counts"])
            test_rec_count += len(u["record_ids"])
        else:
            train_units.append(u)

    if not test_units and len(train_units) > MIN_GROUPS_PER_PARTITION:
        test_units.append(train_units.pop())

    train_rids = sorted(r for u in train_units for r in u["record_ids"])
    test_rids = sorted(r for u in test_units for r in u["record_ids"])
    train_gks = sorted({gk for u in train_units for gk in u["group_keys"]})
    test_gks = sorted({gk for u in test_units for gk in u["group_keys"]})
    train_uids = {u["unit_id"] for u in train_units}
    test_uids = {u["unit_id"] for u in test_units}

    overlapping_gks = len(set(train_gks) & set(test_gks))
    overlapping_uids = len(train_uids & test_uids)
    train_samples = {rec_by_id[r]["sample_identity_key"] for r in train_rids if rec_by_id[r].get("sample_identity_key")}
    test_samples = {rec_by_id[r]["sample_identity_key"] for r in test_rids if rec_by_id[r].get("sample_identity_key")}
    overlapping_samples = len(train_samples & test_samples)
    train_clusters = {rec_by_id[r]["near_dup_cluster_id"] for r in train_rids if rec_by_id[r].get("near_dup_cluster_id")}
    test_clusters = {rec_by_id[r]["near_dup_cluster_id"] for r in test_rids if rec_by_id[r].get("near_dup_cluster_id")}
    overlapping_clusters = len(train_clusters & test_clusters)
    test_rid_set = set(test_rids)
    overlapping_near_dups = 0
    for rid in train_rids:
        for peer in rec_by_id[rid].get("near_duplicate_record_ids", []):
            if peer in test_rid_set:
                overlapping_near_dups += 1

    train_class_dist = dict(Counter(rec_by_id[r]["material_code"] for r in train_rids if rec_by_id[r].get("material_code")).most_common())
    test_class_dist = dict(Counter(rec_by_id[r]["material_code"] for r in test_rids if rec_by_id[r].get("material_code")).most_common())
    all_classes = set(total_class_counts.keys())
    missing_from_test = sorted(all_classes - set(test_class_dist.keys()))
    missing_from_train = sorted(all_classes - set(train_class_dist.keys()))

    blocking_reasons: list[str] = []
    if len(test_units) < MIN_GROUPS_PER_PARTITION:
        blocking_reasons.append(
            f"Test partition contains only {len(test_units)} independent atomic unit(s); "
            f"at least {MIN_GROUPS_PER_PARTITION} are required for a grouped holdout "
            "(increase test_fraction or add independent experimental groups)."
        )
    if len(train_units) < MIN_GROUPS_PER_PARTITION:
        blocking_reasons.append(
            f"Train partition contains only {len(train_units)} independent atomic unit(s); "
            f"at least {MIN_GROUPS_PER_PARTITION} are required."
        )
    if total_groups < MIN_INDEPENDENT_GROUPS:
        blocking_reasons.append(
            f"Total independent groups ({total_groups}) is below the preliminary evaluation floor ({MIN_INDEPENDENT_GROUPS})."
        )

    leakage_passed = (
        overlapping_gks == 0
        and overlapping_samples == 0
        and overlapping_clusters == 0
        and overlapping_near_dups == 0
        and overlapping_uids == 0
    )
    is_feasible = len(test_units) >= MIN_GROUPS_PER_PARTITION and len(train_units) >= MIN_GROUPS_PER_PARTITION and leakage_passed

    return {
        "is_feasible": is_feasible,
        "split_feasibility_status": "feasible" if is_feasible else "infeasible",
        "scientific_validation_readiness": "not_established",
        "meets_preliminary_group_floor": total_groups >= MIN_INDEPENDENT_GROUPS,
        "test_fraction_requested": test_fraction,
        "actual_test_record_fraction": round(len(test_rids) / total_records, 4),
        "seed": seed,
        "atomic_unit_count": len(atomic_units),
        "total_independent_groups": total_groups,
        "blocking_reasons": blocking_reasons,
        "material_classes_missing_from_test": missing_from_test,
        "material_classes_missing_from_train": missing_from_train,
        "train": {
            "atomic_unit_count": len(train_units),
            "group_count": len(train_gks),
            "record_count": len(train_rids),
            "class_distribution": train_class_dist,
            "group_keys": train_gks,
            "record_ids": train_rids,
        },
        "test": {
            "atomic_unit_count": len(test_units),
            "group_count": len(test_gks),
            "record_count": len(test_rids),
            "class_distribution": test_class_dist,
            "group_keys": test_gks,
            "record_ids": test_rids,
        },
        "leakage_check": {
            "overlapping_group_keys": overlapping_gks,
            "overlapping_sample_identities": overlapping_samples,
            "overlapping_near_dup_clusters": overlapping_clusters,
            "overlapping_near_dup_pairs": overlapping_near_dups,
            "overlapping_atomic_units": overlapping_uids,
            "passed": leakage_passed,
        },
        "disclaimer": STAGE_DISCLAIMER,
    }


def preview_property_grouped_split(
    db: Session,
    property_name: str,
    *,
    test_fraction: float = 0.2,
    seed: int = 42,
) -> dict[str, Any]:
    key = property_name.strip().lower()
    if key not in SUPPORTED_PROPERTIES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported property '{property_name}'. Supported: {', '.join(sorted(SUPPORTED_PROPERTIES.keys()))}.",
        )
    _, assessments = _load_all_assessments(db)
    eligible = [
        a for a in assessments
        if (a["property_name"] or "").lower() == key and a["stage_flags"]["ml_task_eligible"]
    ]
    split = compute_grouped_split(eligible, test_fraction=test_fraction, seed=seed)
    split["property_name"] = key
    return split
