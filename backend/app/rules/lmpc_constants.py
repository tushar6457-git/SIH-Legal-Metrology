"""
Legal Metrology (Packaged Commodities) Rules, 2011 (India)
Statutory constants & Rule 7 Table-I minimum type height thresholds.
"""

# Rule 7 Table-I: (max_pdp_area_cm2, min_normal_mm, min_molded_mm)
# Reference: G.S.R. 629(E) & Corrigendum G.S.R. 1373(E)
RULE7_TABLE_1 = [
    (50.0, 1.0, 1.5),
    (100.0, 1.5, 3.0),
    (500.0, 2.5, 4.0),
    (2500.0, 4.0, 6.0),
    (float("inf"), 6.0, 6.0),
]


def compute_pdp_area_cm2(
    shape: str,
    width_cm: float | None,
    height_cm: float | None,
    circumference_cm: float | None = None,
) -> float | None:
    if height_cm is None or height_cm <= 0:
        return None
    if shape in {"cylindrical", "curved"}:
        if circumference_cm is None or circumference_cm <= 0:
            return None
        # LMPC Rule 7(4): 40% of (height x circumference) for cylindrical packages
        return round(0.40 * height_cm * circumference_cm, 2)
    if width_cm is None or width_cm <= 0:
        return None
    return round(width_cm * height_cm, 2)


def get_min_font_height_mm(pdp_area_cm2: float, is_molded_or_embossed: bool = False) -> float:
    for max_area, normal_mm, molded_mm in RULE7_TABLE_1:
        if pdp_area_cm2 <= max_area:
            return molded_mm if is_molded_or_embossed else normal_mm
    return 6.0