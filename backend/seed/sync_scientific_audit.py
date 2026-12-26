"""Non-destructive sync script applying scientific audit corrections to existing DB rows.

Preserves all user accounts, recommendation sessions, saved products, and reports.
Updates only test_conditions, material_properties (test_condition_id, reference_id, notes),
and material.data_source_status to match seed/seed_data.py.
"""

from app.database.session import SessionLocal
from app.models import (
    MaterialProperty,
    MaterialTestCondition,
    PackagingMaterial,
    ScientificReference,
)
from seed.seed_data import PACKAGING_MATERIALS, TEST_CONDITIONS


def sync_audit_fixes() -> None:
    with SessionLocal() as db:
        ref_map = {r.citation_key: r for r in db.query(ScientificReference).all()}

        cond_map = {}
        for cond_data in TEST_CONDITIONS:
            cond = db.query(MaterialTestCondition).filter_by(condition_name=cond_data["condition_name"]).first()
            if not cond:
                cond = MaterialTestCondition(**cond_data)
                db.add(cond)
                db.flush()
            cond_map[cond.condition_name] = cond

        updated_props = 0
        updated_mats = 0
        for mat_raw in PACKAGING_MATERIALS:
            mat = db.query(PackagingMaterial).filter_by(code=mat_raw["code"]).first()
            if not mat:
                continue
            if mat.data_source_status != mat_raw["data_source_status"]:
                mat.data_source_status = mat_raw["data_source_status"]
                updated_mats += 1
            for pr in mat_raw["properties"]:
                prop = (
                    db.query(MaterialProperty)
                    .filter_by(material_id=mat.id, property_name=pr["property_name"])
                    .first()
                )
                if not prop:
                    continue
                cond_key = pr.get("cond")
                ref_key = pr.get("ref")
                prop.test_condition_id = cond_map[cond_key].id if cond_key in cond_map else prop.test_condition_id
                prop.reference_id = ref_map[ref_key].id if ref_key in ref_map else prop.reference_id
                prop.data_status = pr["data_status"]
                prop.notes = pr.get("notes")
                updated_props += 1

        db.commit()
        print(f"Scientific audit sync complete: updated {updated_mats} material statuses and {updated_props} property records.")


if __name__ == "__main__":
    sync_audit_fixes()
