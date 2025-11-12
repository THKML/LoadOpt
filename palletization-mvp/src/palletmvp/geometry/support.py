"""
Support validation using Shapely
Complete implementation from specification Section 4.5
"""
from typing import Tuple, Optional, List
from shapely.geometry import box, Polygon


def check_support(
    case,
    x: float,
    y: float,
    z: float,
    placed_cases: List,
    pallet_spec,
    min_support_ratio: float = 0.75
) -> Tuple[bool, Optional[str]]:
    """
    HC-3: Support validation using Shapely

    Requirements:
    - ≥75% of case base area must be supported
    - Support from deck (z=0) or cases directly below
    - Each quadrant must have >25% support

    Args:
        case: Case object with dimensions
        x: X position of case
        y: Y position of case
        z: Z position (height) of case
        placed_cases: List of already placed cases
        pallet_spec: Pallet specification
        min_support_ratio: Minimum support ratio (default 0.75 = 75%)

    Returns:
        (is_valid, error_message): Tuple of validity and optional error message
    """
    # On deck, 100% support
    if z == 0:
        return True, None

    # Create case footprint polygon
    case_poly = box(x, y, x + case.placed_length, y + case.placed_width)
    case_area = case_poly.area

    # Find supporting cases (directly below at z-height)
    supporting_cases = [
        c for c in placed_cases
        if c.z < z and abs((c.z + c.placed_height) - z) < 0.001
    ]

    if not supporting_cases:
        return False, "No support below (floating case)"

    # Calculate total supported area
    total_support = 0.0
    for support_case in supporting_cases:
        support_poly = box(
            support_case.x,
            support_case.y,
            support_case.x + support_case.placed_length,
            support_case.y + support_case.placed_width
        )

        intersection = case_poly.intersection(support_poly)
        total_support += intersection.area

    support_ratio = total_support / case_area

    if support_ratio < min_support_ratio:
        return False, f"Insufficient support: {support_ratio:.2%} < {min_support_ratio:.0%}"

    # Quadrant check: prevent corner-only support
    quad_w = case.placed_length / 2
    quad_h = case.placed_width / 2

    for qx in [0, 1]:
        for qy in [0, 1]:
            quad_x = x + qx * quad_w
            quad_y = y + qy * quad_h
            quad_poly = box(quad_x, quad_y, quad_x + quad_w, quad_y + quad_h)
            quad_area = quad_poly.area

            quad_support = sum(
                quad_poly.intersection(box(
                    sc.x, sc.y,
                    sc.x + sc.placed_length,
                    sc.y + sc.placed_width
                )).area
                for sc in supporting_cases
            )

            if quad_support / quad_area < 0.25:
                return False, f"Quadrant ({qx},{qy}) unsupported: {quad_support/quad_area:.1%}"

    return True, None


def check_weight_support(
    case,
    z: float,
    placed_cases: List
) -> Tuple[bool, Optional[str]]:
    """
    Check if cases below can support the weight of this case

    Args:
        case: Case with weight property
        z: Z position of case
        placed_cases: List of already placed cases

    Returns:
        (is_valid, error_message): Tuple of validity and optional error message
    """
    if z == 0:
        return True, None  # Deck can support anything

    # Find cases directly below
    supporting_cases = [
        c for c in placed_cases
        if c.z < z and abs((c.z + c.placed_height) - z) < 0.001
    ]

    if not supporting_cases:
        return False, "No cases below to support weight"

    # Check each supporting case's maxTopLoadKg
    for support_case in supporting_cases:
        if hasattr(support_case, 'max_top_load_kg'):
            # Calculate weight already on this case
            weight_on_case = sum(
                c.weight for c in placed_cases
                if c.z > support_case.z and c.z <= support_case.z + support_case.placed_height
            )

            # Check if adding new case would exceed limit
            if weight_on_case + case.weight > support_case.max_top_load_kg:
                return False, f"Case {support_case.sku} maxTopLoad {support_case.max_top_load_kg}kg exceeded"

    return True, None


def check_footprint_within_bounds(
    x: float,
    y: float,
    case_length: float,
    case_width: float,
    deck_length: float,
    deck_width: float,
    allow_overhang: float = 0
) -> Tuple[bool, Optional[str]]:
    """
    Check if case footprint is within pallet bounds

    Args:
        x: X position
        y: Y position
        case_length: Case length (X dimension)
        case_width: Case width (Y dimension)
        deck_length: Pallet deck length
        deck_width: Pallet deck width
        allow_overhang: Allowed overhang in mm (default 0)

    Returns:
        (is_valid, error_message): Tuple of validity and optional error message
    """
    if x + case_length > deck_length + allow_overhang:
        return False, f"Case exceeds deck length: {x + case_length:.1f} > {deck_length + allow_overhang:.1f}"

    if y + case_width > deck_width + allow_overhang:
        return False, f"Case exceeds deck width: {y + case_width:.1f} > {deck_width + allow_overhang:.1f}"

    if x < -allow_overhang:
        return False, f"Case X position negative: {x:.1f}"

    if y < -allow_overhang:
        return False, f"Case Y position negative: {y:.1f}"

    return True, None
