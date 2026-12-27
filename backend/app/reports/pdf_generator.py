"""Professional PDF Report Generator using ReportLab.

Generates industry- and academia-ready reports containing:
- Product & input parameters
- Storage & transportation requirements
- Top 5 ranked packaging recommendations & scores
- Technical specification comparison table
- MAP analysis (where applicable)
- Shelf-life estimate with assumptions & disclaimer
- Sustainability & cost summary
- Triggered food-science rules, ML disclosure, and scientific references
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

PRIMARY_GREEN = colors.HexColor("#14532D")
ACCENT_TEAL = colors.HexColor("#0F766E")
LIGHT_GREEN = colors.HexColor("#ECFDF5")
LIGHT_GRAY = colors.HexColor("#F8FAFC")
BORDER_GRAY = colors.HexColor("#CBD5E1")
WARN_BG = colors.HexColor("#FFFBEB")
WARN_BORDER = colors.HexColor("#D97706")
TEXT_DARK = colors.HexColor("#0F172A")
TEXT_MUTED = colors.HexColor("#475569")


def _build_styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="BrandTitle",
            fontName="Helvetica-Bold",
            fontSize=19,
            textColor=colors.white,
            leading=24,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BrandSub",
            fontName="Helvetica",
            fontSize=9.5,
            textColor=colors.HexColor("#D1FAE5"),
            leading=13,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SecHeading",
            fontName="Helvetica-Bold",
            fontSize=12,
            textColor=PRIMARY_GREEN,
            spaceBefore=12,
            spaceAfter=6,
            leading=15,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodySmall",
            fontName="Helvetica",
            fontSize=8.5,
            textColor=TEXT_DARK,
            leading=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="MutedNote",
            fontName="Helvetica-Oblique",
            fontSize=8,
            textColor=TEXT_MUTED,
            leading=11,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TableCell",
            fontName="Helvetica",
            fontSize=7.5,
            textColor=TEXT_DARK,
            leading=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TableHeader",
            fontName="Helvetica-Bold",
            fontSize=7.5,
            textColor=colors.white,
            leading=10,
        )
    )
    return styles


def generate_recommendation_pdf(
    output_path: Path,
    session_data: dict[str, Any],
    references: list[dict[str, Any]] | None = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = _build_styles()
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.6 * cm,
        title=f"Packo Report - {session_data.get('food_name', 'Analysis')}",
    )
    story: list[Any] = []
    usable_w = A4[0] - 3.2 * cm

    # Header Banner
    banner = Table(
        [
            [
                Paragraph("Packo — Food Packaging Recommendation Report", styles["BrandTitle"]),
            ],
            [
                Paragraph(
                    f"Smart Packaging. Smarter Freshness.  |  Session #{session_data.get('id', '—')}  |  Generated: "
                    f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}  |  "
                    f"Hybrid Food-Science & ML Decision-Support Output",
                    styles["BrandSub"],
                ),
            ],
        ],
        colWidths=[usable_w],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PRIMARY_GREEN),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (0, 0), 12),
                ("BOTTOMPADDING", (0, 1), (0, 1), 12),
                ("TOPPADDING", (0, 1), (0, 1), 2),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 10))

    # Executive Summary Strip
    inp = session_data.get("input_payload", {})
    summary = session_data.get("summary", {})
    recs = session_data.get("recommendations", [])
    sl = session_data.get("shelf_life_prediction") or {}
    map_info = session_data.get("map_analysis") or {}
    ml_meta = session_data.get("ml_metadata") or {}

    kpi_table = Table(
        [
            [
                Paragraph("<b>FOOD COMMODITY</b>", styles["TableCell"]),
                Paragraph("<b>BEST-RANKED MATERIAL</b>", styles["TableCell"]),
                Paragraph("<b>COMPATIBILITY SCORE</b>", styles["TableCell"]),
                Paragraph("<b>EST. SHELF-LIFE RANGE</b>", styles["TableCell"]),
            ],
            [
                Paragraph(
                    f"{summary.get('food_name', '—')}<br/><font color='#475569'>{summary.get('food_category', '')} ({summary.get('processing_condition', '')})</font>",
                    styles["BodySmall"],
                ),
                Paragraph(
                    f"<b>{summary.get('best_material_code', '—')}</b><br/><font color='#475569'>{summary.get('best_material_name', '')}</font>",
                    styles["BodySmall"],
                ),
                Paragraph(
                    f"<font size='13' color='#14532D'><b>{summary.get('best_compatibility_score', 0):.1f}/100</b></font><br/><font color='#475569'>Weighted score (not prob.)</font>",
                    styles["BodySmall"],
                ),
                Paragraph(
                    f"<b>{sl.get('estimated_min_days', '—')}–{sl.get('estimated_max_days', '—')} days</b><br/><font color='#475569'>Target: {sl.get('desired_shelf_life_days', summary.get('desired_shelf_life_days', '—'))} days</font>",
                    styles["BodySmall"],
                ),
            ],
        ],
        colWidths=[usable_w * 0.28, usable_w * 0.30, usable_w * 0.21, usable_w * 0.21],
    )
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT_GREEN),
                ("BACKGROUND", (0, 1), (-1, 1), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 8))

    # Scientific Disclaimer Box
    disc = Table(
        [
            [
                Paragraph(
                    "<b>Scientific Scope & Limitations:</b> This report is generated by a decision-support platform combining "
                    "food-science heuristics, sourced literature typical property ranges, and a scikit-learn ML model trained on "
                    "<i>synthetic demonstration data</i>. Compatibility scores are NOT validated probabilities, cost values are "
                    "illustrative assumptions unless updated with supplier quotes, and shelf-life outputs are estimates requiring "
                    "laboratory barrier, migration, and microbiological validation.",
                    styles["TableCell"],
                )
            ]
        ],
        colWidths=[usable_w],
    )
    disc.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), WARN_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, WARN_BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(disc)

    # Safety-Gate Blocked Banner (if applicable)
    safety_gate = summary.get("safety_gate") or {}
    if summary.get("safety_blocked"):
        story.append(Spacer(1, 8))
        blk = Table(
            [
                [
                    Paragraph(
                        f"<b>{safety_gate.get('headline', 'FOOD SAFETY BLOCK')}</b><br/>"
                        f"{safety_gate.get('message', '')}<br/>"
                        + "<br/>".join(f"• {a}" for a in safety_gate.get("required_actions", [])),
                        styles["TableCell"],
                    )
                ]
            ],
            colWidths=[usable_w],
        )
        blk.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF2F2")),
                    ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#DC2626")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(blk)
    elif safety_gate.get("status") == "conditional_declaration":
        story.append(Spacer(1, 8))
        story.append(
            Paragraph(
                f"<b>{safety_gate.get('headline', 'Conditional Output')}:</b> {safety_gate.get('message', '')}",
                styles["BodySmall"],
            )
        )

    # Section 1: Input Parameters
    story.append(Paragraph("1. Food Commodity & Storage / Logistics Parameters", styles["SecHeading"]))
    input_rows = [
        [
            Paragraph("<b>Moisture Content</b>", styles["TableCell"]),
            Paragraph(f"{inp.get('moisture_content_pct', '—')} %", styles["TableCell"]),
            Paragraph("<b>Storage Type / Temp</b>", styles["TableCell"]),
            Paragraph(f"{inp.get('storage_type', '—').title()} / {inp.get('storage_temp_c', '—')} °C", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Oil / Fat Content</b>", styles["TableCell"]),
            Paragraph(f"{inp.get('fat_content_pct', '—')} %", styles["TableCell"]),
            Paragraph("<b>Relative Humidity</b>", styles["TableCell"]),
            Paragraph(f"{inp.get('relative_humidity_pct', '—')} % RH", styles["TableCell"]),
        ],
        [
            Paragraph("<b>pH / Water Activity (aw)</b>", styles["TableCell"]),
            Paragraph(f"pH {inp.get('ph_value', '—')} / aw {inp.get('water_activity') if inp.get('water_activity') is not None else 'N/A'}", styles["TableCell"]),
            Paragraph("<b>Desired Shelf Life</b>", styles["TableCell"]),
            Paragraph(f"{inp.get('desired_shelf_life_days', '—')} days", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Microbial Risk</b>", styles["TableCell"]),
            Paragraph(str(inp.get("microbial_risk", "—")).title(), styles["TableCell"]),
            Paragraph("<b>Transport Duration / Handling</b>", styles["TableCell"]),
            Paragraph(f"{inp.get('transport_duration_hours', '—')} h / {inp.get('mechanical_handling_intensity', '—')}", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Sensitivities (O2/Light/Moist/Ox)</b>", styles["TableCell"]),
            Paragraph(
                f"{inp.get('oxygen_sensitivity', '—')} / {inp.get('light_sensitivity', '—')} / "
                f"{inp.get('moisture_sensitivity', '—')} / {inp.get('oxidation_sensitivity', '—')}",
                styles["TableCell"],
            ),
            Paragraph("<b>Respiration Rate (O2)</b>", styles["TableCell"]),
            Paragraph(
                f"{inp.get('respiration_rate_ml_o2_kg_h')} mL/(kg·h)" if inp.get("respiration_rate_ml_o2_kg_h") is not None else "N/A (non-respiring / omitted)",
                styles["TableCell"],
            ),
        ],
    ]
    inp_table = Table(input_rows, colWidths=[usable_w * 0.25, usable_w * 0.25, usable_w * 0.25, usable_w * 0.25])
    inp_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GRAY),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(inp_table)

    # Section 2: Top 5 Recommendations
    story.append(Paragraph("2. Top 5 Ranked Packaging Recommendations", styles["SecHeading"]))
    rec_rows = [
        [
            Paragraph("#", styles["TableHeader"]),
            Paragraph("Material & Structure", styles["TableHeader"]),
            Paragraph("Compat.", styles["TableHeader"]),
            Paragraph("Rule / Sust. / Cost", styles["TableHeader"]),
            Paragraph("Est. Cost / 1,000*", styles["TableHeader"]),
            Paragraph("MAP Suitability", styles["TableHeader"]),
        ]
    ]
    for r in recs:
        rec_rows.append(
            [
                Paragraph(f"<b>{r.get('rank')}</b>", styles["TableCell"]),
                Paragraph(
                    f"<b>{r.get('material_name')}</b><br/><font color='#475569'>{r.get('suggested_structure')} ({r.get('suggested_thickness_range')})</font>",
                    styles["TableCell"],
                ),
                Paragraph(f"<b>{r.get('compatibility_score', 0):.1f}</b>", styles["TableCell"]),
                Paragraph(
                    f"{r.get('rule_score', 0):.0f} / {r.get('sustainability_score', 0):.0f} / {r.get('cost_score', 0):.0f}",
                    styles["TableCell"],
                ),
                Paragraph(f"${r.get('estimated_cost_per_1000_usd', 0):.2f}", styles["TableCell"]),
                Paragraph(str(r.get("map_suitability", "—")), styles["TableCell"]),
            ]
        )
    rec_table = Table(
        rec_rows,
        colWidths=[usable_w * 0.05, usable_w * 0.36, usable_w * 0.09, usable_w * 0.16, usable_w * 0.13, usable_w * 0.21],
    )
    rec_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_GREEN),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(rec_table)
    story.append(Paragraph("*Cost figures reflect illustrative assumptions in USD unless updated by an administrator with supplier quotes.", styles["MutedNote"]))

    # Section 3: Technical Specs for Top Recommendation
    if recs:
        best = recs[0]
        story.append(Paragraph(f"3. Technical Specification Comparison — {best.get('material_name')}", styles["SecHeading"]))
        spec_rows = [
            [
                Paragraph("Parameter", styles["TableHeader"]),
                Paragraph("Target Requirement", styles["TableHeader"]),
                Paragraph("Selected Material Value", styles["TableHeader"]),
            ]
        ]
        for sp in best.get("specifications", []):
            spec_rows.append(
                [
                    Paragraph(f"<b>{sp.get('parameter_name')}</b>", styles["TableCell"]),
                    Paragraph(str(sp.get("recommended_requirement", "—")), styles["TableCell"]),
                    Paragraph(str(sp.get("selected_material_value", "—")), styles["TableCell"]),
                ]
            )
        spec_table = Table(spec_rows, colWidths=[usable_w * 0.25, usable_w * 0.38, usable_w * 0.37])
        spec_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ACCENT_TEAL),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(spec_table)

        story.append(Paragraph("4. Why Is This Packaging Recommended?", styles["SecHeading"]))
        story.append(Paragraph(best.get("ranking_explanation", ""), styles["BodySmall"]))
        story.append(Spacer(1, 4))
        for reason in best.get("reasons", []):
            story.append(Paragraph(f"• {reason}", styles["BodySmall"]))
        if best.get("limitations"):
            story.append(Spacer(1, 4))
            story.append(Paragraph("<b>Key Limitations & Watch-outs:</b>", styles["BodySmall"]))
            for lim in best.get("limitations", []):
                story.append(Paragraph(f"– {lim}", styles["BodySmall"]))

    # Section 5: MAP Analysis & Shelf-Life
    story.append(Paragraph("5. Modified Atmosphere Packaging (MAP) & Shelf-Life Assessment", styles["SecHeading"]))
    map_lines = [
        f"<b>MAP Mode:</b> {map_info.get('recommended_mode', '—')}",
        f"<b>Required OTR Guidance:</b> {map_info.get('required_film_otr_estimate', '—')}",
        f"<b>Gas Notes:</b> {map_info.get('gas_composition_note', '—')}",
    ]
    if map_info.get("suggested_o2_range_pct"):
        map_lines.append(f"<b>Literature Gas Range:</b> O2 {map_info.get('suggested_o2_range_pct')} | CO2 {map_info.get('suggested_co2_range_pct', '—')}")
    for line in map_lines:
        story.append(Paragraph(line, styles["BodySmall"]))
    for risk in map_info.get("anaerobic_risks", []):
        story.append(Paragraph(f"• Risk: {risk}", styles["MutedNote"]))

    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            f"<b>Shelf-Life Estimate ({sl.get('model_method', 'Hybrid')}):</b> "
            f"Baseline {sl.get('baseline_shelf_life_days', '—')} days → "
            f"Recommended Packaging Estimate <b>{sl.get('estimated_min_days', '—')}–{sl.get('estimated_max_days', '—')} days</b> "
            f"(midpoint {sl.get('estimated_midpoint_days', '—')} days vs target {sl.get('desired_shelf_life_days', '—')} days).",
            styles["BodySmall"],
        )
    )
    story.append(Paragraph(sl.get("confidence_note", ""), styles["MutedNote"]))

    # Section 6: Sustainability & ML Disclosure
    story.append(Paragraph("6. Sustainability Notes & AI/ML Transparency", styles["SecHeading"]))
    if recs:
        sd = recs[0].get("sustainability_details", {})
        story.append(
            Paragraph(
                f"<b>Top Material Sustainability Score:</b> {sd.get('overall_score', '—')}/100 "
                f"(Recyclability: {sd.get('recyclability_component', '—')}, Biodegradability: {sd.get('biodegradability_component', '—')}, "
                f"Renewable: {sd.get('renewable_component', '—')}, Weight Eff.: {sd.get('weight_efficiency_component', '—')}, "
                f"Reusability: {sd.get('reusability_component', '—')}).",
                styles["BodySmall"],
            )
        )
        story.append(Paragraph(f"<b>End-of-life:</b> {sd.get('end_of_life_note', '—')}", styles["BodySmall"]))
        if sd.get("caution_note"):
            story.append(Paragraph(f"<i>Note: {sd.get('caution_note')}</i>", styles["MutedNote"]))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"<b>ML Pipeline Status:</b> {ml_meta.get('algorithm', 'RandomForest')} | Data Source: "
            f"<b>{ml_meta.get('data_source_type', 'SYNTHETIC_DEMO_DATA')}</b> | "
            f"{ml_meta.get('scientific_validation_status', '')}",
            styles["MutedNote"],
        )
    )

    # References
    if references:
        story.append(Paragraph("7. Key Scientific References & Standards", styles["SecHeading"]))
        for ref in references[:8]:
            yr = f" ({ref['publication_year']})" if ref.get("publication_year") else ""
            story.append(
                Paragraph(
                    f"• {ref.get('authors', '')}{yr}. <i>{ref.get('title', '')}</i>. {ref.get('publisher_or_journal') or ''}",
                    styles["MutedNote"],
                )
            )

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_GRAY))
    story.append(
        Paragraph(
            "Packo — Intelligent Food Packaging Recommendation System | For academic & industry decision support only.",
            styles["MutedNote"],
        )
    )

    doc.build(story)
    return output_path
