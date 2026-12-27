"""Food Safety Gate for Low-Acid, High-Water-Activity Ambient Foods.

Scientific & regulatory basis (FDA 21 CFR Part 113/114 principles; ICMSF):
Foods stored at ambient temperature with pH >= 4.6 and water activity (aw) >= 0.85
can support growth and toxin production of Clostridium botulinum and other pathogens
if anaerobic or barrier packaging is applied without validated thermal sterilization
(retort/aseptic) or refrigeration.

IMPORTANT SAFETY POLICIES:
1. A user checkbox is ONLY a declaration — NEVER proof of validated thermal processing.
   Even when a declaration and process details are provided, recommendations remain
   CONDITIONAL pending independent process-authority validation.
2. Never silently treat a moisture-derived estimate as a measured aw value. If aw is
   missing, flag the uncertainty explicitly and apply a conservative safety policy.
3. Never truncate critical food-safety warnings from limitation lists.
"""

from dataclasses import asdict, dataclass, field
from typing import Any, Literal
from app.models.food import FoodCommodity

SafetyStatus = Literal["clear", "blocked", "conditional_declaration"]
AwBasis = Literal["measured_input", "commodity_literature_reference", "unknown_conservative_assumption"]

CRITICAL_WARNING_KEYWORDS = (
    "CRITICAL",
    "FOOD SAFETY",
    "C. BOTULINUM",
    "BOTULINUM",
    "SAFETY BLOCK",
    "PHASE-BOUNDARY",
    "CONDITIONAL — USER DECLARATION",
    "WATER ACTIVITY UNCERTAIN",
    "THERMAL VALIDATION",
)


def is_critical_warning(text: str) -> bool:
    upper = (text or "").upper()
    return any(kw in upper for kw in CRITICAL_WARNING_KEYWORDS)


def cap_preserving_critical(items: list[str], max_regular: int = 4) -> list[str]:
    """Deduplicate items while NEVER dropping critical safety warnings."""
    deduped = list(dict.fromkeys(items))
    critical = [x for x in deduped if is_critical_warning(x)]
    regular = [x for x in deduped if not is_critical_warning(x)]
    return critical + regular[:max_regular]


@dataclass
class SafetyGateResult:
    is_blocked: bool
    status: SafetyStatus
    aw_basis: AwBasis
    aw_used: float | None = None
    aw_uncertainty_note: str | None = None
    reason_code: str | None = None
    headline: str | None = None
    message: str | None = None
    process_declaration_status: str | None = None
    required_actions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def resolve_water_activity(
    food_input: dict[str, Any],
    matched_commodity: FoodCommodity | None = None,
) -> tuple[float | None, AwBasis, str | None]:
    """Return (aw_value, basis, uncertainty_note) without silently inventing aw from moisture."""
    raw_aw = food_input.get("water_activity")
    if raw_aw is not None:
        return float(raw_aw), "measured_input", None

    if (
        matched_commodity is not None
        and matched_commodity.properties is not None
        and matched_commodity.properties.water_activity is not None
    ):
        ref_aw = float(matched_commodity.properties.water_activity)
        note = (
            f"WATER ACTIVITY UNCERTAIN: No measured aw was supplied. Using reference commodity literature value "
            f"(aw ≈ {ref_aw:.2f} for '{matched_commodity.name}') — NOT a measurement of your batch. "
            "Confirm directly with a calibrated water-activity meter."
        )
        return ref_aw, "commodity_literature_reference", note

    note = (
        "WATER ACTIVITY UNCERTAIN: No measured aw or validated commodity-specific aw reference is available. "
        "Moisture content (%) is NOT substituted as measured aw. A conservative safety policy treats unknown aw "
        "as potentially ≥ 0.85 until verified by measurement."
    )
    return None, "unknown_conservative_assumption", note


def evaluate_food_safety_gate(
    food_input: dict[str, Any],
    matched_commodity: FoodCommodity | None = None,
) -> SafetyGateResult:
    storage_type = (food_input.get("storage_type") or "ambient").lower()
    proc = (food_input.get("processing_condition") or "fresh").lower()
    ph = float(food_input.get("ph_value", 6.0))
    moisture = float(food_input.get("moisture_content_pct", 50.0))

    aw_val, aw_basis, aw_note = resolve_water_activity(food_input, matched_commodity)
    warnings: list[str] = []
    if aw_note:
        warnings.append(aw_note)

    # Not ambient, or clearly acidic (pH < 4.6), or confirmed low aw (< 0.85)
    if storage_type != "ambient":
        return SafetyGateResult(
            is_blocked=False,
            status="clear",
            aw_basis=aw_basis,
            aw_used=aw_val,
            aw_uncertainty_note=aw_note,
            warnings=warnings,
        )

    if ph < 4.6:
        return SafetyGateResult(
            is_blocked=False,
            status="clear",
            aw_basis=aw_basis,
            aw_used=aw_val,
            aw_uncertainty_note=aw_note,
            warnings=warnings,
        )

    if aw_val is not None and aw_val < 0.85:
        return SafetyGateResult(
            is_blocked=False,
            status="clear",
            aw_basis=aw_basis,
            aw_used=aw_val,
            aw_uncertainty_note=aw_note,
            warnings=warnings,
        )

    # Dried products with unknown aw: do not silently assume safe if moisture looks elevated
    if proc == "dried" and aw_val is None:
        if moisture >= 15.0:
            warnings.append(
                "CRITICAL FOOD SAFETY WARNING: Product is marked 'dried' with unknown water activity (aw) and "
                f"moisture ≥ 15% ({moisture:g}%). Measure aw directly to confirm aw < 0.85 before ambient storage."
            )
            return SafetyGateResult(
                is_blocked=True,
                status="blocked",
                aw_basis=aw_basis,
                aw_used=None,
                aw_uncertainty_note=aw_note,
                reason_code="LOW_ACID_AMBIENT_DRIED_UNVERIFIED_AW",
                headline="SAFETY BLOCK: Water Activity Verification Required",
                message=(
                    f"This ambient low-acid product (pH {ph:g}) has unknown water activity (aw) and "
                    f"relatively high moisture ({moisture:g}%). Packo does NOT estimate aw from moisture content "
                    "to bypass safety controls. Packaging recommendations and shelf-life estimates are blocked "
                    "until aw is measured directly."
                ),
                required_actions=[
                    "Measure water activity (aw) at 25°C using a calibrated aw meter.",
                    "Confirm aw < 0.85 (or pH < 4.6) before selecting ambient storage packaging.",
                    "Otherwise transition to chilled/frozen cold-chain storage.",
                ],
                warnings=warnings,
            )
        return SafetyGateResult(
            is_blocked=False,
            status="clear",
            aw_basis=aw_basis,
            aw_used=None,
            aw_uncertainty_note=aw_note,
            warnings=warnings,
        )

    # Now: storage_type == "ambient", pH >= 4.6, and (aw >= 0.85 OR aw is unknown and proc != "dried")
    aw_desc = (
        f"aw = {aw_val:.2f} ({aw_basis.replace('_', ' ')})"
        if aw_val is not None
        else "aw UNKNOWN (conservatively treated as potentially ≥ 0.85)"
    )

    # Fresh, ready-to-eat, or frozen declared at ambient storage -> hard block
    if proc in {"fresh", "ready-to-eat", "frozen"}:
        reason_code = (
            "LOW_ACID_UNKNOWN_AW_AMBIENT_UNSAFE_STATE"
            if aw_val is None
            else "LOW_ACID_HIGH_AW_AMBIENT_UNSAFE_STATE"
        )
        msg = (
            f"SAFETY BLOCK: Ambient storage of a '{proc}' low-acid food (pH {ph:g}, {aw_desc}) presents a "
            "severe food-safety risk, including Clostridium botulinum spore germination/toxin production and "
            "rapid pathogen growth. Packaging material selection alone CANNOT make this product safe at ambient "
            "temperature. No packaging ranking or shelf-life estimate has been generated."
        )
        warnings.insert(0, f"CRITICAL {msg}")
        return SafetyGateResult(
            is_blocked=True,
            status="blocked",
            aw_basis=aw_basis,
            aw_used=aw_val,
            aw_uncertainty_note=aw_note,
            reason_code=reason_code,
            headline="SAFETY BLOCK: Ambient Storage Unsafe for Low-Acid High-aw Food",
            message=msg,
            required_actions=[
                "Switch storage type to Chilled (≤4°C) or Frozen (≤−18°C) with validated cold-chain controls.",
                "If water activity is actually < 0.85, enter the measured aw value from a calibrated aw meter.",
                "If this product is commercially sterilized (retort/aseptic), set processing condition to 'processed' and provide thermal process documentation details.",
                "Consult a qualified food-safety specialist / process authority before commercial distribution.",
            ],
            warnings=warnings,
        )

    # Processing condition == "processed": require explicit declaration + process details (NOT proof!)
    declared = bool(food_input.get("thermal_process_confirmed", False))
    proc_type = (food_input.get("thermal_process_type") or "").strip()
    proc_authority = (food_input.get("thermal_process_authority") or "").strip()
    proc_details = (food_input.get("thermal_process_details") or "").strip()

    missing_details: list[str] = []
    if not declared:
        missing_details.append("User declaration acknowledging retort/aseptic commercial sterilization status")
    if not proc_type:
        missing_details.append("Thermal process type (e.g., retort, aseptic, UHT)")
    if len(proc_details) < 10:
        missing_details.append("Process details (e.g., scheduled time/temperature, target F₀, commercial sterility/incubation protocol; min 10 chars)")

    if missing_details:
        msg = (
            f"SAFETY BLOCK: Ambient storage of a processed low-acid food (pH {ph:g}, {aw_desc}) requires "
            "declaration AND documented details of a validated retort or aseptic commercial sterilization process "
            "before Packo can generate conditional packaging recommendations or shelf-life estimates. "
            "No packaging ranking or shelf-life estimate has been generated."
        )
        warnings.insert(0, f"CRITICAL {msg}")
        return SafetyGateResult(
            is_blocked=True,
            status="blocked",
            aw_basis=aw_basis,
            aw_used=aw_val,
            aw_uncertainty_note=aw_note,
            reason_code="LOW_ACID_HIGH_AW_AMBIENT_UNCONFIRMED_PROCESS",
            headline="SAFETY BLOCK: Thermal Sterilization Process Details Required",
            message=msg,
            process_declaration_status="missing_required_declaration_and_details",
            required_actions=missing_details + [
                "NOTE: A user checkbox is only a declaration, NOT proof of validation. Independent process-authority verification is required.",
            ],
            warnings=warnings,
        )

    # User provided declaration AND process details -> ALLOW CONDITIONALLY with unmistakable disclaimer
    cond_warning = (
        "CRITICAL — CONDITIONAL — USER DECLARATION ONLY (NOT INDEPENDENTLY VERIFIED): "
        f"You declared process type '{proc_type}'"
        + (f" (ref: {proc_authority})" if proc_authority else "")
        + ". A checkbox and entered description are NOT proof of validated thermal processing or commercial "
        "sterility. All recommendations and shelf-life estimates below remain strictly CONDITIONAL until "
        "validated by a qualified process authority (e.g., scheduled process filing, F₀ heat-penetration study, "
        "container integrity testing, and microbiological challenge testing)."
    )
    warnings.insert(0, cond_warning)

    return SafetyGateResult(
        is_blocked=False,
        status="conditional_declaration",
        aw_basis=aw_basis,
        aw_used=aw_val,
        aw_uncertainty_note=aw_note,
        reason_code="LOW_ACID_HIGH_AW_AMBIENT_CONDITIONAL_PROCESS",
        headline="Conditional Output — Unverified Thermal Process Declaration",
        message=cond_warning,
        process_declaration_status="user_declared_not_verified",
        required_actions=[
            "Obtain written validation from a recognized process authority prior to production.",
            "Verify hermetic seal/double-seam integrity and thermal compatibility of the chosen laminate/can/jar.",
            "Perform commercial sterility incubation and microbial challenge verification.",
        ],
        warnings=warnings,
    )
