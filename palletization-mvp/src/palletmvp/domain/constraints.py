"""
Constraint checking for palletization
Hard constraints (HC) that must be satisfied
"""
from typing import List, Tuple, Optional
from .models import Case, Pallet
from ..geometry.support import (
    check_support,
    check_weight_support,
    check_footprint_within_bounds
)


def check_all_hard_constraints(
    case: Case,
    x: float,
    y: float,
    z: float,
    pallet: Pallet
) -> Tuple[bool, List[str]]:
    """
    Check all hard constraints for placing a case

    Args:
        case: Case to place
        x, y, z: Position to place case
        pallet: Pallet object

    Returns:
        (is_valid, errors): Tuple of validity boolean and list of error messages
    """
    errors = []

    # HC-1: Geometry bounds check
    valid, error = check_footprint_within_bounds(
        x, y,
        case.placed_length,
        case.placed_width,
        pallet.deck_length,
        pallet.deck_width,
        pallet.allow_overhang_mm
    )
    if not valid:
        errors.append(f"HC-1: {error}")

    # Check height limit
    if z + case.placed_height > pallet.max_height:
        errors.append(f"HC-1: Height exceeded: {z + case.placed_height:.1f} > {pallet.max_height:.1f}")

    # HC-2: Weight check
    valid, error = pallet.can_add_case(case)
    if not valid:
        errors.append(f"HC-2: {error}")

    # HC-3: Support check
    valid, error = check_support(
        case, x, y, z,
        pallet.placed_cases,
        pallet,
        pallet.min_support_ratio
    )
    if not valid:
        errors.append(f"HC-3: {error}")

    # HC-3b: Weight support check
    valid, error = check_weight_support(case, z, pallet.placed_cases)
    if not valid:
        errors.append(f"HC-3b: {error}")

    # HC-4: Fragile items cannot have anything on top
    if case.is_fragile:
        # Check if placing at non-ground level
        if z > 0:
            errors.append("HC-4: Fragile items must be placed on ground level or top layer")

    # HC-5: Check for cases that would be placed on fragile items
    if z > 0:
        # Find supporting cases
        supporting_cases = [
            c for c in pallet.placed_cases
            if c.z < z and abs((c.z + c.placed_height) - z) < 0.001
        ]

        for support_case in supporting_cases:
            if support_case.is_fragile:
                errors.append(f"HC-4: Cannot place on fragile case {support_case.sku}")

    return (len(errors) == 0, errors)


def get_orientation_priority(case: Case) -> List[Tuple[str, float, float, float]]:
    """
    Return orientations sorted by priority

    POLICY: Stability First
    - Prefer larger footprints (more stable)
    - Secondary: prefer lower height (lower COG)
    - Tertiary: original orientation (determinism)

    Args:
        case: Case object

    Returns:
        List of (name, length, width, height) tuples sorted by priority
    """
    orientations = []

    if case.keep_upright:
        # Only Z-axis rotation allowed
        original = ('original', case.length, case.width, case.height)
        if case.can_rotate_z90:
            rotated = ('rotated_z90', case.width, case.length, case.height)
            orientations = [original, rotated]
        else:
            orientations = [original]

    elif case.can_lay_flat:
        # All orientations possible
        orientations = [
            ('original', case.length, case.width, case.height),
            ('rotated_z90', case.width, case.length, case.height),
            ('laid_on_length', case.width, case.height, case.length),
            ('laid_on_width', case.length, case.height, case.width),
        ]

    else:
        # Only Z-axis rotation
        original = ('original', case.length, case.width, case.height)
        if case.can_rotate_z90:
            rotated = ('rotated_z90', case.width, case.length, case.height)
            orientations = [original, rotated]
        else:
            orientations = [original]

    # Sort by: footprint DESC (larger better), height ASC (lower better), name ASC (determinism)
    orientations.sort(key=lambda o: (-(o[1] * o[2]), o[3], o[0]))

    return orientations


def calculate_case_priority(case: Case) -> Tuple:
    """
    Calculate priority for case placement order

    Sort order:
    1. keepUpright DESC (upright items first)
    2. isFragile ASC (non-fragile first)
    3. density DESC (heavier items first)
    4. volume DESC (larger items first)
    5. sku ASC (determinism)

    Args:
        case: Case object

    Returns:
        Tuple for sorting (higher priority = placed first)
    """
    return (
        -int(case.keep_upright),  # Negative so True (1) comes before False (0)
        int(case.is_fragile),      # Fragile=True (1) comes after non-fragile (0)
        -case.density,             # Higher density first
        -case.volume,              # Larger volume first
        case.sku                   # Alphabetical for determinism
    )


def preprocess_cases(cases: List[Case]) -> List[Case]:
    """
    Sort cases by placement priority

    Args:
        cases: List of cases to sort

    Returns:
        Sorted list of cases
    """
    return sorted(cases, key=calculate_case_priority)


def check_cog_tolerance(pallet: Pallet) -> Tuple[bool, dict]:
    """
    Check if center of gravity is within tolerance

    Args:
        pallet: Pallet with placed cases

    Returns:
        (within_tolerance, cog_info): Tuple of boolean and COG information dict
    """
    if not pallet.placed_cases:
        return True, {"x": 0, "y": 0, "z": 0, "within_tolerance": True}

    # Calculate COG
    total_weight = sum(c.weight for c in pallet.placed_cases)

    cog_x = sum((c.x + c.placed_length/2) * c.weight for c in pallet.placed_cases) / total_weight
    cog_y = sum((c.y + c.placed_width/2) * c.weight for c in pallet.placed_cases) / total_weight
    cog_z = sum((c.z + c.placed_height/2) * c.weight for c in pallet.placed_cases) / total_weight

    # Check tolerances
    center_x = pallet.deck_length / 2
    center_y = pallet.deck_width / 2

    deviation_x = abs(cog_x - center_x)
    deviation_y = abs(cog_y - center_y)

    within_tolerance = (
        deviation_x <= pallet.cog_tolerance_x and
        deviation_y <= pallet.cog_tolerance_y
    )

    return within_tolerance, {
        "x": cog_x,
        "y": cog_y,
        "z": cog_z,
        "within_tolerance": within_tolerance,
        "deviation_x": deviation_x,
        "deviation_y": deviation_y
    }
