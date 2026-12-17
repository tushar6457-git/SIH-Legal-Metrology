import re
from dataclasses import dataclass, asdict
from ocr.extractor import OcrResult, OcrLine
from .lmpc_constants import compute_pdp_area_cm2, get_min_font_height_mm


@dataclass
class ExtractedField:
    field_key: str
    label: str
    found: bool
    value: str | None
    confidence: float
    bbox: tuple[int, int, int, int] | None
    estimated_height_mm: float | None


@dataclass
class ComplianceViolation:
    rule_code: str
    severity: str  # CRITICAL | MAJOR | MINOR
    field_key: str
    title: str
    description: str
    statutory_citation: str


PATTERNS = {
    "mrp": re.compile(
        r"(?:M\.?\s*R\.?\s*P\.?|Maximum\s+Retail\s+Price)\s*[:\-]?\s*(?:Rs\.?|INR|₹)?\s*([0-9]+(?:\.[0-9]{1,2})?)",
        re.IGNORECASE,
    ),
    "inclusive_taxes": re.compile(
        r"incl(?:usive)?\.?\s*(?:of)?\s*all\s*tax(?:es)?",
        re.IGNORECASE,
    ),
    "net_quantity": re.compile(
        r"(?:Net\s*(?:Qty|Quantity|Wt|Weight|Vol|Volume|Content)\.?)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?\s*(?:kg|g|mg|l|ml|m|cm|mm|nos?|units?|pcs?|pieces?))",
        re.IGNORECASE,
    ),
    "net_quantity_standalone": re.compile(
        r"\b([1-9][0-9]*(?:\.[0-9]+)?\s*(?:kg|g|ml|l|litres?|ltr|units?|pcs?))\b",
        re.IGNORECASE,
    ),
    "generic_name": re.compile(
        r"(?:Commodity|Common\s*(?:or\s*Generic)?\s*Name)\s*[:\-]\s*([A-Z][A-Za-z0-9\s\-&/]{2,35})",
        re.IGNORECASE,
    ),
    "mfg_date": re.compile(
        r"(?:Mfg\.?|Manufactured|Pk[dg]\.?|Date\s+of\s+Mfg\.?)\s*[:\-]?\s*([0-9]{2}[\/\-][0-9]{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s,\-\/]*[0-9]{2,4})",
        re.IGNORECASE,
    ),
    "manufacturer": re.compile(
        r"(?:(?:Mfd|Mktd|Manufactured|Packed|Marketed|Imported)\.?\s*by(?!\s+address)\s*[:\-]?|by\s*:)\s*(.+)",
        re.IGNORECASE,
    ),
    "consumer_care": re.compile(
        r"(?:Consumer\s*Care|Customer\s*Care|Toll\s*Free|Care\s*Cell|Feedback)\s*[:\-]?\s*(.+)",
        re.IGNORECASE,
    ),
    "unit_sale_price": re.compile(
        r"(?:USP|Unit\s*Sale\s*Price)\s*[:\-]?\s*(?:Rs\.?|INR|₹)?\s*[0-9]+(?:\.[0-9]{1,2})?\s*\/\s*(?:kg|g|l|ml|m|cm|unit|no|pc)",
        re.IGNORECASE,
    ),
    "country_of_origin": re.compile(
        r"(?:[Cc]ountry\s+of\s+[Oo]rigin|[Oo]f\s+[Oo]rigin|[Mm]ade\s+in)\s*[:\-]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
    ),
    "email_or_phone": re.compile(
        r"(?:[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}|(?:\+91[\-\s]?)?[18]00[\-\s]?[0-9]{3,4}[\-\s]?[0-9]{3,4}|(?:\+91[\-\s]?)?[6-9][0-9]{9})",
        re.IGNORECASE,
    ),
    "crimp_or_outer_pack": re.compile(
        r"(?:see\s+on\s+crimp|without\s+outer\s+pack)",
        re.IGNORECASE,
    ),
}


def _find_matching_line(lines: list[OcrLine], pattern: re.Pattern) -> tuple[OcrLine | None, re.Match | None]:
    for line in lines:
        m = pattern.search(line.text)
        if m:
            return line, m
    return None, None


def _estimate_mm(bbox_h_px: int, image_h_px: int, panel_height_cm: float | None) -> float | None:
    if not panel_height_cm or panel_height_cm <= 0 or image_h_px <= 0:
        return None
    panel_height_mm = panel_height_cm * 10.0
    return round((bbox_h_px / image_h_px) * panel_height_mm, 2)


def validate_lmpc_compliance(
    ocr: OcrResult,
    *,
    package_shape: str = "rectangular",
    panel_width_cm: float | None = None,
    panel_height_cm: float | None = None,
    circumference_cm: float | None = None,
    is_imported: bool = False,
    is_molded_or_embossed: bool = False,
) -> dict:
    pdp_area_cm2 = compute_pdp_area_cm2(
        package_shape, panel_width_cm, panel_height_cm, circumference_cm
    )
    min_req_mm = (
        get_min_font_height_mm(pdp_area_cm2, is_molded_or_embossed)
        if pdp_area_cm2 is not None
        else None
    )

    fields: list[ExtractedField] = []
    violations: list[ComplianceViolation] = []

    def check_field(field_key: str, label: str, pattern: re.Pattern, group_idx: int = 0) -> ExtractedField:
        line, match = _find_matching_line(ocr.lines, pattern)
        if not line or not match:
            full_match = pattern.search(ocr.full_text)
            if full_match:
                val = full_match.group(group_idx).strip()
                return ExtractedField(field_key, label, True, val, 0.75, None, None)
            return ExtractedField(field_key, label, False, None, 0.0, None, None)

        val = match.group(group_idx).strip()
        est_mm = _estimate_mm(line.bbox[3], ocr.image_height_px, panel_height_cm)
        return ExtractedField(field_key, label, True, val, line.confidence, line.bbox, est_mm)

    # 1. MRP + Inclusive of all taxes
    mrp_field = check_field("mrp", "Maximum Retail Price (MRP)", PATTERNS["mrp"], 0)
    fields.append(mrp_field)
    if not mrp_field.found:
        violations.append(
            ComplianceViolation(
                "RULE_6_1_E_MRP_MISSING",
                "CRITICAL",
                "mrp",
                "Missing MRP Declaration",
                "Maximum Retail Price (MRP) in Indian currency was not detected on the label.",
                "LMPC Rules 2011, Rule 6(1)(e) & LM Act 2009 Sec 36(1)",
            )
        )
    elif not PATTERNS["inclusive_taxes"].search(ocr.full_text):
        violations.append(
            ComplianceViolation(
                "RULE_6_1_E_TAX_PHRASE",
                "MAJOR",
                "mrp",
                "Missing 'Inclusive of All Taxes' Phrase",
                "MRP must explicitly state '(inclusive of all taxes)'.",
                "LMPC Rules 2011, Rule 6(1)(e)",
            )
        )

    # 2. Net Quantity
    qty_field = check_field("net_quantity", "Net Quantity", PATTERNS["net_quantity"], 1)
    if not qty_field.found:
        alt_qty = check_field("net_quantity", "Net Quantity", PATTERNS["net_quantity_standalone"], 1)
        if alt_qty.found and alt_qty.confidence >= 0.72:
            qty_field = alt_qty
    fields.append(qty_field)
    if not qty_field.found:
        violations.append(
            ComplianceViolation(
                "RULE_6_1_C_NET_QTY",
                "CRITICAL",
                "net_quantity",
                "Missing Net Quantity",
                "Net quantity in standard metric units (g/kg/ml/l/cm/m/number) was not detected.",
                "LMPC Rules 2011, Rule 6(1)(c)",
            )
        )

    # 3. Common / Generic Name (Rule 6(1)(b))
    generic_field = check_field("generic_name", "Common / Generic Name", PATTERNS["generic_name"], 1)
    if generic_field.found and generic_field.value:
        generic_field.value = re.sub(r"\s+[a-z]{1,2}(?:\s+\d+)?$", "", generic_field.value).strip()
    fields.append(generic_field)
    if not generic_field.found:
        violations.append(
            ComplianceViolation(
                "RULE_6_1_B_GENERIC_NAME",
                "MAJOR",
                "generic_name",
                "Missing Common / Generic Name",
                "Common or generic name of the commodity was not detected.",
                "LMPC Rules 2011, Rule 6(1)(b)",
            )
        )

    # 4. Month & Year of Manufacture
    mfg_date_field = check_field("mfg_date", "Month & Year of Manufacture", PATTERNS["mfg_date"], 1)
    fields.append(mfg_date_field)
    if not mfg_date_field.found:
        violations.append(
            ComplianceViolation(
                "RULE_6_1_D_MFG_DATE",
                "CRITICAL",
                "mfg_date",
                "Missing Date of Manufacture",
                "Month and year of manufacture must be declared on pre-packaged commodities.",
                "LMPC Rules 2011, Rule 6(1)(d) (as amended 2021)",
            )
        )

    # 5. Manufacturer / Packer / Importer Details
    mfr_field = check_field("manufacturer", "Manufacturer / Packer / Importer", PATTERNS["manufacturer"], 0)
    fields.append(mfr_field)
    if not mfr_field.found:
        violations.append(
            ComplianceViolation(
                "RULE_6_1_A_MFR_MISSING",
                "CRITICAL",
                "manufacturer",
                "Missing Manufacturer / Packer / Importer Details",
                "Name and complete address of manufacturer/packer/importer could not be verified.",
                "LMPC Rules 2011, Rule 6(1)(a) & Rule 10",
            )
        )

    # 6. Consumer Care Details
    care_field = check_field("consumer_care", "Consumer Care Contact", PATTERNS["consumer_care"], 0)
    contact_match = PATTERNS["email_or_phone"].search(ocr.full_text)
    if contact_match and (
        not care_field.found
        or (care_field.value and "@" not in care_field.value and not re.search(r"\d{6,}", care_field.value))
    ):
        care_field.found = True
        care_field.value = contact_match.group(0)
        care_field.confidence = max(care_field.confidence, 0.75)
    fields.append(care_field)
    if not care_field.found:
        violations.append(
            ComplianceViolation(
                "RULE_6_2_CONSUMER_CARE",
                "MAJOR",
                "consumer_care",
                "Missing Consumer Care Details",
                "Every package must declare consumer complaint contact address, phone, and email (if available).",
                "LMPC Rules 2011, Rule 6(2)",
            )
        )

    # 7. Unit Sale Price (Rule 6(11))
    usp_field = check_field("unit_sale_price", "Unit Sale Price", PATTERNS["unit_sale_price"], 0)
    fields.append(usp_field)
    if not usp_field.found:
        violations.append(
            ComplianceViolation(
                "RULE_6_11_UNIT_SALE_PRICE",
                "MINOR",
                "unit_sale_price",
                "Unit Sale Price Not Detected (Verify Exemption)",
                "Unit sale price (Rs./g, Rs./kg, Rs./ml, Rs./L) is required unless retail price equals unit price.",
                "LMPC Rules 2011, Rule 6(11) (Amended 2022)",
            )
        )

    # 8. Country of Origin (Mandatory for imported products)
    origin_field = check_field("country_of_origin", "Country of Origin", PATTERNS["country_of_origin"], 1)
    fields.append(origin_field)
    if is_imported and not origin_field.found:
        violations.append(
            ComplianceViolation(
                "RULE_6_1_AA_ORIGIN",
                "CRITICAL",
                "country_of_origin",
                "Missing Country of Origin (Imported Package)",
                "Imported packages must explicitly declare the country of origin or manufacture.",
                "LMPC Rules 2011, Rule 6(1)(aa)",
            )
        )

    # 9. Rule 7 Font Height Legibility Check (when PDP physical dimensions provided)
    if min_req_mm is not None:
        for f in fields:
            if f.found and f.estimated_height_mm is not None and f.estimated_height_mm < min_req_mm:
                violations.append(
                    ComplianceViolation(
                        "RULE_7_FONT_HEIGHT",
                        "MAJOR",
                        f.field_key,
                        f"{f.label}: Font Height Below Rule 7 Minimum",
                        f"Estimated height {f.estimated_height_mm} mm is below Table-I minimum {min_req_mm} mm for PDP area {pdp_area_cm2} cm².",
                        "LMPC Rules 2011, Rule 7(2) & Table-I",
                    )
                )

    # 10. Enrich MRP / Mfg Date / USP violations if label points to crimp or outer pack
    if PATTERNS["crimp_or_outer_pack"].search(ocr.full_text):
        for v in violations:
            if v.field_key in {"mrp", "mfg_date", "unit_sale_price"}:
                v.description += " (Note: Label states 'See on Crimp / outer pack' — scan crimp close-up or outer carton to verify.)"

    critical_count = sum(1 for v in violations if v.severity == "CRITICAL")
    major_count = sum(1 for v in violations if v.severity == "MAJOR")
    minor_count = sum(1 for v in violations if v.severity == "MINOR")
    score = max(0, 100 - (critical_count * 25 + major_count * 15 + minor_count * 5))
    status = "COMPLIANT" if critical_count == 0 and major_count == 0 else "NON_COMPLIANT"

    return {
        "status": status,
        "compliance_score": score,
        "pdp_calibration": {
            "pdp_area_cm2": pdp_area_cm2,
            "min_required_font_mm": min_req_mm,
            "note": "Font height in mm is camera-calibrated against user-supplied panel height."
            if min_req_mm is not None
            else "Supply physical panel dimensions (cm) to enable Rule 7 font-height verification.",
        },
        "fields": [asdict(f) for f in fields],
        "violations": [asdict(v) for v in violations],
        "ocr_lines": [asdict(line) for line in ocr.lines],
        "raw_text": ocr.full_text,
    }


def validate_multi_panel_lmpc(
    panel_results: list[tuple[str, OcrResult]],
    *,
    package_shape: str = "rectangular",
    panel_width_cm: float | None = None,
    panel_height_cm: float | None = None,
    circumference_cm: float | None = None,
    is_imported: bool = False,
    is_molded_or_embossed: bool = False,
) -> dict:
    """
    Aggregates OCR results across multiple sides of a single package
    (e.g., front_pdp, back_panel, side_panel, top_bottom).
    """
    per_panel_reports = []
    merged_fields: dict[str, dict] = {}
    conflicts: list[ComplianceViolation] = []
    combined_text_parts: list[str] = []

    for panel_name, ocr in panel_results:
        combined_text_parts.append(f"[{panel_name}]\n{ocr.full_text}")
        use_h = panel_height_cm if panel_name == "front_pdp" or len(panel_results) == 1 else None
        sub = validate_lmpc_compliance(
            ocr,
            package_shape=package_shape,
            panel_width_cm=panel_width_cm,
            panel_height_cm=use_h,
            circumference_cm=circumference_cm,
            is_imported=is_imported,
            is_molded_or_embossed=is_molded_or_embossed,
        )
        per_panel_reports.append(
            {
                "panel": panel_name,
                "image_dimensions_px": {"width": ocr.image_width_px, "height": ocr.image_height_px},
                "ocr_lines": sub["ocr_lines"],
                "raw_text": ocr.full_text,
                "fields": sub["fields"],
            }
        )

        for f in sub["fields"]:
            key = f["field_key"]
            if not f["found"]:
                merged_fields.setdefault(key, {**f, "panel": None})
                continue

            prev = merged_fields.get(key)
            if not prev or not prev.get("found"):
                merged_fields[key] = {**f, "panel": panel_name}
            else:
                if key in {"mrp", "net_quantity"}:
                    prev_val = re.sub(r"\s+", "", (prev["value"] or "").lower())
                    curr_val = re.sub(r"\s+", "", (f["value"] or "").lower())
                    if prev_val and curr_val and prev_val != curr_val:
                        conflicts.append(
                            ComplianceViolation(
                                f"CROSS_PANEL_CONFLICT_{key.upper()}",
                                "CRITICAL",
                                key,
                                f"Conflicting {f['label']} Across Panels",
                                f"{prev['panel']} declares '{prev['value']}', while {panel_name} declares '{f['value']}'.",
                                "LM Act 2009 Sec 18 / LMPC Rules 2011 Rule 6",
                            )
                        )
                if f["confidence"] > prev["confidence"]:
                    merged_fields[key] = {**f, "panel": panel_name}

    combined_ocr = OcrResult(
        engine="tesseract_multipass",
        image_width_px=panel_results[0][1].image_width_px,
        image_height_px=panel_results[0][1].image_height_px,
        lines=[],
        full_text="\n".join(combined_text_parts),
    )
    aggregate = validate_lmpc_compliance(
        combined_ocr,
        package_shape=package_shape,
        panel_width_cm=panel_width_cm,
        panel_height_cm=panel_height_cm,
        circumference_cm=circumference_cm,
        is_imported=is_imported,
        is_molded_or_embossed=is_molded_or_embossed,
    )

    final_fields = []
    for agg_f in aggregate["fields"]:
        best = merged_fields.get(agg_f["field_key"])
        if best and best.get("found"):
            final_fields.append(best)
        else:
            final_fields.append({**agg_f, "panel": None})

    all_violations = aggregate["violations"] + [asdict(c) for c in conflicts]
    critical_count = sum(1 for v in all_violations if v["severity"] == "CRITICAL")
    major_count = sum(1 for v in all_violations if v["severity"] == "MAJOR")
    minor_count = sum(1 for v in all_violations if v["severity"] == "MINOR")
    score = max(0, 100 - (critical_count * 25 + major_count * 15 + minor_count * 5))
    status = "COMPLIANT" if critical_count == 0 and major_count == 0 else "NON_COMPLIANT"

    return {
        "status": status,
        "compliance_score": score,
        "panels_scanned": [p[0] for p in panel_results],
        "pdp_calibration": aggregate["pdp_calibration"],
        "fields": final_fields,
        "violations": all_violations,
        "panels": per_panel_reports,
        "raw_text": combined_ocr.full_text,
    }