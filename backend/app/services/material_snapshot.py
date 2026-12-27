"""Immutable, versioned material catalog snapshots for historical reproducibility.

Captures every PackagingMaterial, PackagingStructure, PackagingCost,
MaterialProperty, MaterialTestCondition, and ScientificReference field that
influences recommendation scoring, cost, sustainability, barrier comparisons,
or provenance explanations.

Stored additively inside `RecommendationSession.summary_json["scoring_snapshot"]`
so existing database tables, rows, and legacy sessions remain completely untouched.
"""

from types import SimpleNamespace
from typing import Any
from app.models.material import PackagingMaterial


MATERIAL_SNAPSHOT_SCHEMA_VERSION = 2


def _snapshot_property(prop: Any) -> dict[str, Any]:
    cond = prop.test_condition
    ref = prop.reference
    return {
        "property_name": prop.property_name,
        "display_label": prop.display_label,
        "value_min": prop.value_min,
        "value_max": prop.value_max,
        "typical_value": prop.typical_value,
        "unit": prop.unit,
        "data_status": prop.data_status,
        "notes": prop.notes,
        "test_condition": {
            "condition_name": cond.condition_name,
            "temperature_c": cond.temperature_c,
            "relative_humidity_pct": cond.relative_humidity_pct,
            "reference_thickness_um": cond.reference_thickness_um,
            "test_standard": cond.test_standard,
            "notes": cond.notes,
        } if cond else None,
        "reference": {
            "citation_key": ref.citation_key,
            "title": ref.title,
            "authors": ref.authors,
            "publication_year": ref.publication_year,
            "source_type": ref.source_type,
            "publisher_or_journal": ref.publisher_or_journal,
            "url_or_doi": ref.url_or_doi,
            "notes": ref.notes,
        } if ref else None,
    }


def _snapshot_structure(st: Any) -> dict[str, Any]:
    return {
        "structure_name": st.structure_name,
        "format_type": st.format_type,
        "layer_description": st.layer_description,
        "thickness_min_um": st.thickness_min_um,
        "thickness_max_um": st.thickness_max_um,
        "typical_unit_weight_g": float(st.typical_unit_weight_g),
        "is_default": bool(st.is_default),
        "seal_method": st.seal_method,
        "notes": st.notes,
    }


def _snapshot_cost(cost: Any) -> dict[str, Any]:
    return {
        "currency": cost.currency,
        "cost_per_kg_usd": float(cost.cost_per_kg_usd),
        "estimated_unit_cost_usd": float(cost.estimated_unit_cost_usd),
        "cost_per_1000_units_usd": float(cost.cost_per_1000_units_usd),
        "assumed_unit_weight_g": float(cost.assumed_unit_weight_g),
        "cost_basis": cost.cost_basis,
        "notes": cost.notes,
    }


def snapshot_material(material: PackagingMaterial) -> dict[str, Any]:
    """Serialize all scoring, cost, sustainability, and provenance fields."""
    props_sorted = sorted(material.properties, key=lambda p: (p.property_name, p.display_label))
    structs_sorted = sorted(material.structures, key=lambda s: (not s.is_default, s.structure_name))
    costs_sorted = sorted(material.costs, key=lambda c: (c.currency, c.cost_basis, c.cost_per_kg_usd))

    return {
        "id": material.id,
        "code": material.code,
        "name": material.name,
        "category": material.category,
        "composition": material.composition,
        "is_multilayer": bool(material.is_multilayer),
        "moisture_barrier_level": material.moisture_barrier_level,
        "oxygen_barrier_level": material.oxygen_barrier_level,
        "light_barrier_level": material.light_barrier_level,
        "gas_permeability_profile": material.gas_permeability_profile,
        "sealability": material.sealability,
        "optical_properties": material.optical_properties,
        "thermal_properties": material.thermal_properties,
        "chemical_compatibility": material.chemical_compatibility,
        "food_contact_suitability": material.food_contact_suitability,
        "low_temp_suitable": bool(material.low_temp_suitable),
        "high_temp_suitable": bool(material.high_temp_suitable),
        "breathable_or_perforated": bool(material.breathable_or_perforated),
        "map_suitable": bool(material.map_suitable),
        "vacuum_suitable": bool(material.vacuum_suitable),
        "recyclability_status": material.recyclability_status,
        "recyclability_score": float(material.recyclability_score),
        "biodegradable": bool(material.biodegradable),
        "biodegradability_note": material.biodegradability_note,
        "compostability_type": material.compostability_type,
        "renewable_content_pct": float(material.renewable_content_pct),
        "reusable": bool(material.reusable),
        "end_of_life_pathway": material.end_of_life_pathway,
        "typical_waste_rating": material.typical_waste_rating,
        "relative_cost_tier": material.relative_cost_tier,
        "data_source_status": material.data_source_status,
        "updated_at": material.updated_at.isoformat() if material.updated_at else None,
        "structures": [_snapshot_structure(s) for s in structs_sorted],
        "properties": [_snapshot_property(p) for p in props_sorted],
        "costs": [_snapshot_cost(c) for c in costs_sorted],
    }


def hydrate_material_snapshot(data: dict[str, Any]) -> SimpleNamespace:
    """Reconstruct a read-only duck-typed material object from a saved snapshot dict."""
    properties = []
    for p in data.get("properties", []):
        cond_d = p.get("test_condition")
        ref_d = p.get("reference")
        properties.append(
            SimpleNamespace(
                property_name=p["property_name"],
                display_label=p["display_label"],
                value_min=p.get("value_min"),
                value_max=p.get("value_max"),
                typical_value=p.get("typical_value"),
                unit=p["unit"],
                data_status=p.get("data_status", "unavailable"),
                notes=p.get("notes"),
                test_condition=SimpleNamespace(**cond_d) if cond_d else None,
                reference=SimpleNamespace(**ref_d) if ref_d else None,
            )
        )

    structures = [SimpleNamespace(**s) for s in data.get("structures", [])]
    costs = [SimpleNamespace(**c) for c in data.get("costs", [])]

    return SimpleNamespace(
        id=data["id"],
        code=data["code"],
        name=data["name"],
        category=data["category"],
        composition=data["composition"],
        is_multilayer=bool(data.get("is_multilayer", False)),
        moisture_barrier_level=data["moisture_barrier_level"],
        oxygen_barrier_level=data["oxygen_barrier_level"],
        light_barrier_level=data["light_barrier_level"],
        gas_permeability_profile=data.get("gas_permeability_profile", ""),
        sealability=data.get("sealability", ""),
        optical_properties=data.get("optical_properties", ""),
        thermal_properties=data.get("thermal_properties", ""),
        chemical_compatibility=data.get("chemical_compatibility", ""),
        food_contact_suitability=data.get("food_contact_suitability", ""),
        low_temp_suitable=bool(data.get("low_temp_suitable", True)),
        high_temp_suitable=bool(data.get("high_temp_suitable", False)),
        breathable_or_perforated=bool(data.get("breathable_or_perforated", False)),
        map_suitable=bool(data.get("map_suitable", False)),
        vacuum_suitable=bool(data.get("vacuum_suitable", False)),
        recyclability_status=data.get("recyclability_status", ""),
        recyclability_score=float(data.get("recyclability_score", 50.0)),
        biodegradable=bool(data.get("biodegradable", False)),
        biodegradability_note=data.get("biodegradability_note", ""),
        compostability_type=data.get("compostability_type", "not_compostable"),
        renewable_content_pct=float(data.get("renewable_content_pct", 0.0)),
        reusable=bool(data.get("reusable", False)),
        end_of_life_pathway=data.get("end_of_life_pathway", ""),
        typical_waste_rating=data.get("typical_waste_rating", "medium"),
        relative_cost_tier=data.get("relative_cost_tier", "medium"),
        data_source_status=data.get("data_source_status", "sourced_typical"),
        updated_at=data.get("updated_at"),
        structures=structures,
        properties=properties,
        costs=costs,
    )


def _scalar_diff_fields(snap: dict[str, Any], live: dict[str, Any]) -> list[str]:
    changed: list[str] = []
    scalar_keys = [
        "code",
        "name",
        "category",
        "composition",
        "is_multilayer",
        "moisture_barrier_level",
        "oxygen_barrier_level",
        "light_barrier_level",
        "sealability",
        "food_contact_suitability",
        "low_temp_suitable",
        "high_temp_suitable",
        "breathable_or_perforated",
        "map_suitable",
        "vacuum_suitable",
        "recyclability_status",
        "recyclability_score",
        "biodegradable",
        "biodegradability_note",
        "compostability_type",
        "renewable_content_pct",
        "reusable",
        "end_of_life_pathway",
        "relative_cost_tier",
        "data_source_status",
    ]
    for k in scalar_keys:
        if snap.get(k) != live.get(k):
            changed.append(k)
    return changed


def detect_material_catalog_drift(
    snap_mat: dict[str, Any],
    live_mat: PackagingMaterial | None,
) -> tuple[bool, list[str]]:
    """Return (has_diff, changed_field_labels) comparing snapshot dict vs live DB record."""
    if live_mat is None:
        return True, ["material_removed_from_current_catalog"]

    live_dict = snapshot_material(live_mat)
    changed = _scalar_diff_fields(snap_mat, live_dict)

    if snap_mat.get("structures") != live_dict.get("structures"):
        changed.append("structures_and_unit_weight")
    if snap_mat.get("costs") != live_dict.get("costs"):
        changed.append("packaging_costs")

    snap_props = {p["property_name"]: p for p in snap_mat.get("properties", [])}
    live_props = {p["property_name"]: p for p in live_dict.get("properties", [])}
    all_prop_names = sorted(set(snap_props.keys()) | set(live_props.keys()))
    for pname in all_prop_names:
        if snap_props.get(pname) != live_props.get(pname):
            changed.append(f"property:{pname}")

    return bool(changed), changed
