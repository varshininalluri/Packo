import logging
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import hash_password
from app.models import (
    FoodCategory,
    FoodCommodity,
    FoodProperty,
    MaterialProperty,
    MaterialTestCondition,
    PackagingCompatibilityRule,
    PackagingCost,
    PackagingMaterial,
    PackagingStructure,
    Role,
    ScientificReference,
    User,
)
from seed.seed_data import (
    COMPATIBILITY_RULES,
    FOOD_CATEGORIES,
    FOOD_COMMODITIES,
    PACKAGING_MATERIALS,
    REFERENCES,
    TEST_CONDITIONS,
)

logger = logging.getLogger("packo.seed")


def seed_database(db: Session) -> dict[str, int]:
    counts: dict[str, int] = {}

    # 1. Roles
    for name, desc in [
        ("user", "General food industry user / researcher"),
        ("admin", "System administrator with database management permissions"),
    ]:
        if not db.query(Role).filter_by(name=name).first():
            db.add(Role(name=name, description=desc))
    db.flush()
    admin_role = db.query(Role).filter_by(name="admin").first()
    user_role = db.query(Role).filter_by(name="user").first()

    # 2. Default Admin (only created if missing; existing accounts/passwords are preserved)
    if not db.query(User).filter_by(email=settings.DEFAULT_ADMIN_EMAIL).first():
        db.add(
            User(
                full_name="Packo Administrator",
                email=settings.DEFAULT_ADMIN_EMAIL,
                hashed_password=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
                organization="Packo Platform",
                job_title="Packaging Systems Administrator",
                role_id=admin_role.id,
            )
        )
    # Seed demo researcher account ONLY in development environments when configured
    demo_email = (settings.DEFAULT_DEMO_USER_EMAIL or "").strip().lower()
    demo_password = (settings.DEFAULT_DEMO_USER_PASSWORD or "").strip()
    if settings.is_development and demo_email and demo_password:
        if not db.query(User).filter_by(email=demo_email).first():
            db.add(
                User(
                    full_name="Dr. Maya Patel",
                    email=demo_email,
                    hashed_password=hash_password(demo_password),
                    organization="AgriFood Packaging Lab",
                    job_title="Food Packaging Technologist",
                    role_id=user_role.id,
                )
            )
    elif not settings.is_development:
        logger.info("Skipping demo account seeding outside development environment.")
    db.flush()
    counts["users"] = db.query(User).count()

    # 3. Scientific References
    ref_map: dict[str, ScientificReference] = {}
    for ref_data in REFERENCES:
        ref = db.query(ScientificReference).filter_by(citation_key=ref_data["citation_key"]).first()
        if not ref:
            ref = ScientificReference(**ref_data)
            db.add(ref)
            db.flush()
        ref_map[ref.citation_key] = ref
    counts["references"] = len(ref_map)

    # 4. Material Test Conditions
    cond_map: dict[str, MaterialTestCondition] = {}
    for cond_data in TEST_CONDITIONS:
        cond = db.query(MaterialTestCondition).filter_by(condition_name=cond_data["condition_name"]).first()
        if not cond:
            cond = MaterialTestCondition(**cond_data)
            db.add(cond)
            db.flush()
        cond_map[cond.condition_name] = cond
    counts["test_conditions"] = len(cond_map)

    # 5. Food Categories
    cat_map: dict[str, FoodCategory] = {}
    for cat_data in FOOD_CATEGORIES:
        cat = db.query(FoodCategory).filter_by(slug=cat_data["slug"]).first()
        if not cat:
            cat = FoodCategory(**cat_data)
            db.add(cat)
            db.flush()
        cat_map[cat.name] = cat
    counts["food_categories"] = len(cat_map)

    # 6. Packaging Materials (20 materials)
    for mat_raw in PACKAGING_MATERIALS:
        existing = db.query(PackagingMaterial).filter_by(code=mat_raw["code"]).first()
        if existing:
            continue
        cost_data = mat_raw["cost"]
        structures_data = mat_raw["structures"]
        props_data = mat_raw["properties"]

        mat_fields = {k: v for k, v in mat_raw.items() if k not in {"cost", "structures", "properties"}}
        mat = PackagingMaterial(**mat_fields)
        db.add(mat)
        db.flush()

        for st in structures_data:
            db.add(PackagingStructure(material_id=mat.id, **st))

        for pr in props_data:
            cond_key = pr.get("cond")
            ref_key = pr.get("ref")
            db.add(
                MaterialProperty(
                    material_id=mat.id,
                    property_name=pr["property_name"],
                    display_label=pr["display_label"],
                    value_min=pr["value_min"],
                    value_max=pr["value_max"],
                    typical_value=pr["typical_value"],
                    unit=pr["unit"],
                    data_status=pr["data_status"],
                    test_condition_id=cond_map[cond_key].id if cond_key in cond_map else None,
                    reference_id=ref_map[ref_key].id if ref_key in ref_map else None,
                    notes=pr.get("notes"),
                )
            )

        unit_wt = cost_data["assumed_unit_weight_g"]
        unit_cost = round((cost_data["cost_per_kg_usd"] * unit_wt) / 1000.0, 4)
        db.add(
            PackagingCost(
                material_id=mat.id,
                currency="USD",
                cost_per_kg_usd=cost_data["cost_per_kg_usd"],
                assumed_unit_weight_g=unit_wt,
                estimated_unit_cost_usd=unit_cost,
                cost_per_1000_units_usd=round(unit_cost * 1000.0, 2),
                cost_basis="illustrative_assumption",
                notes=cost_data.get("notes"),
            )
        )
    db.flush()
    counts["packaging_materials"] = db.query(PackagingMaterial).count()

    # 7. Food Commodities
    for fc in FOOD_COMMODITIES:
        existing_fc = (
            db.query(FoodCommodity)
            .filter_by(name=fc["name"], variety=fc.get("variety"))
            .first()
        )
        if existing_fc:
            continue
        cat = cat_map.get(fc["category"])
        if not cat:
            continue
        commodity = FoodCommodity(
            name=fc["name"],
            variety=fc.get("variety"),
            category_id=cat.id,
            processing_condition=fc["processing_condition"],
            description=fc["description"],
            default_storage_type=fc["storage_type"],
            default_storage_temp_c=fc["storage_temp_c"],
            default_relative_humidity_pct=fc["rh"],
            typical_shelf_life_days=fc["shelf_life_days"],
            map_gas_o2_min_pct=fc.get("map_o2_min"),
            map_gas_o2_max_pct=fc.get("map_o2_max"),
            map_gas_co2_min_pct=fc.get("map_co2_min"),
            map_gas_co2_max_pct=fc.get("map_co2_max"),
            map_notes=fc.get("map_notes"),
            data_source_status="sourced_typical",
            reference_note="Typical literature values (Robertson 2012; Kader 2002); verify against actual product batch.",
        )
        db.add(commodity)
        db.flush()
        db.add(
            FoodProperty(
                commodity_id=commodity.id,
                moisture_content_pct=fc["moisture"],
                fat_content_pct=fc["fat"],
                ph_value=fc["ph"],
                water_activity=fc.get("aw"),
                microbial_risk=fc["microbial_risk"],
                respiration_rate_ml_o2_kg_h=fc.get("resp_o2"),
                respiration_rate_ml_co2_kg_h=fc.get("resp_co2"),
                respiration_class=fc.get("resp_class", "none"),
                oxygen_sensitivity=fc["o2_sens"],
                light_sensitivity=fc["light_sens"],
                moisture_sensitivity=fc["moisture_sens"],
                oxidation_sensitivity=fc["ox_sens"],
                ethylene_sensitive=fc.get("ethylene_sensitive", False),
                q10_factor=fc.get("q10"),
                data_status="sourced_typical",
            )
        )
    db.flush()
    counts["food_commodities"] = db.query(FoodCommodity).count()

    # 8. Compatibility Rules
    for rule_data in COMPATIBILITY_RULES:
        if not db.query(PackagingCompatibilityRule).filter_by(rule_code=rule_data["rule_code"]).first():
            db.add(PackagingCompatibilityRule(**rule_data))
    db.flush()
    counts["compatibility_rules"] = db.query(PackagingCompatibilityRule).count()

    db.commit()
    logger.info("Database seeded successfully: %s", counts)
    return counts


if __name__ == "__main__":
    from app.database.base import Base
    from app.database.session import SessionLocal, engine
    import app.models  # noqa: F401

    logging.basicConfig(level=logging.INFO)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        result = seed_database(session)
        print("Seed complete:", result)
