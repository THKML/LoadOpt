"""
Converters between API schemas and domain models
"""
import uuid
from typing import List
from datetime import datetime

from ..api.schemas import (
    PlanRequest, PlanResponse, PalletPlan, PlacedCase,
    Position3D, CaseOrientation, COG, PalletMetrics, Diagnostics
)
from ..domain.models import Case, Pallet, PalletizationResult


def request_to_cases(request: PlanRequest) -> List[Case]:
    """
    Convert API request to list of case instances

    Explodes quantities into individual cases

    Args:
        request: PlanRequest object

    Returns:
        List of Case objects
    """
    cases = []

    items = request.order.get('items', [])

    for item in items:
        # Explode quantity into individual cases
        for i in range(item['quantity']):
            case = Case(
                instance_id=f"{item['sku']}-{str(uuid.uuid4())[:8]}",
                sku=item['sku'],
                length=item['dimensions']['length'],
                width=item['dimensions']['width'],
                height=item['dimensions']['height'],
                weight=item['weightKg'],
                keep_upright=item.get('keepUpright', False),
                can_rotate_z90=item.get('canRotateZ90', True),
                can_lay_flat=item.get('canLayFlat', False),
                max_top_load_kg=item.get('stackingProperties', {}).get('maxTopLoadKg', 1000.0),
                is_fragile=item.get('stackingProperties', {}).get('isFragile', False),
                crush_resistant=item.get('stackingProperties', {}).get('crushResistant', False),
                compatibility_tags=item.get('compatibilityTags', ['general'])
            )
            cases.append(case)

    return cases


def result_to_response(result: PalletizationResult, request_id: str) -> PlanResponse:
    """
    Convert PalletizationResult to API response

    Args:
        result: PalletizationResult from solver
        request_id: Original request ID

    Returns:
        PlanResponse object
    """
    pallet_plans = []

    for pallet in result.pallets:
        # Convert placed cases
        placed_cases = []
        for case in pallet.placed_cases:
            placed_cases.append(PlacedCase(
                instanceId=case.instance_id,
                sku=case.sku,
                position=Position3D(x=case.x, y=case.y, z=case.z),
                orientation=CaseOrientation(
                    rotatedZ90=case.rotated_z90,
                    laidFlat=case.laid_flat
                ),
                dimensionsPlaced={
                    'length': case.placed_length,
                    'width': case.placed_width,
                    'height': case.placed_height,
                    'unit': 'mm'
                },
                layerNumber=case.layer_number
            ))

        # Calculate COG
        cog_info = calculate_pallet_cog(pallet)

        # Create pallet plan
        pallet_plan = PalletPlan(
            palletId=pallet.pallet_id,
            metrics=PalletMetrics(
                volumeUtilizationPct=round(pallet.volume_utilization, 2),
                weightUtilizationPct=round(pallet.weight_utilization, 2),
                grossWeightKg=round(pallet.current_weight, 2),
                heightMm=round(pallet.current_height, 2)
            ),
            centerOfGravity=COG(
                x=round(cog_info['x'], 2),
                y=round(cog_info['y'], 2),
                z=round(cog_info['z'], 2),
                withinTolerance=cog_info['within_tolerance']
            ),
            cases=placed_cases,
            warnings=pallet.warnings,
            constraintsApplied=pallet.constraints_applied
        )

        pallet_plans.append(pallet_plan)

    # Unplaced items
    unplaced_skus = [case.sku for case in result.unplaced_cases]

    # Create response
    response = PlanResponse(
        planId=f"PLAN-{request_id}",
        status=result.status,
        timestamp=datetime.utcnow().isoformat() + "Z",
        pallets=pallet_plans,
        unplacedItems=unplaced_skus,
        diagnostics=Diagnostics(
            timingMs=result.timing_ms,
            iterations=result.iterations,
            algorithmVersion=result.algorithm_version
        )
    )

    return response


def calculate_pallet_cog(pallet: Pallet) -> dict:
    """
    Calculate center of gravity for a pallet

    Args:
        pallet: Pallet with placed cases

    Returns:
        Dictionary with x, y, z, within_tolerance
    """
    if not pallet.placed_cases:
        return {
            'x': pallet.deck_length / 2,
            'y': pallet.deck_width / 2,
            'z': 0,
            'within_tolerance': True
        }

    total_weight = sum(c.weight for c in pallet.placed_cases)

    if total_weight == 0:
        return {
            'x': pallet.deck_length / 2,
            'y': pallet.deck_width / 2,
            'z': 0,
            'within_tolerance': True
        }

    cog_x = sum((c.x + c.placed_length/2) * c.weight for c in pallet.placed_cases) / total_weight
    cog_y = sum((c.y + c.placed_width/2) * c.weight for c in pallet.placed_cases) / total_weight
    cog_z = sum((c.z + c.placed_height/2) * c.weight for c in pallet.placed_cases) / total_weight

    # Check tolerance
    center_x = pallet.deck_length / 2
    center_y = pallet.deck_width / 2

    within_tolerance = (
        abs(cog_x - center_x) <= pallet.cog_tolerance_x and
        abs(cog_y - center_y) <= pallet.cog_tolerance_y
    )

    return {
        'x': cog_x,
        'y': cog_y,
        'z': cog_z,
        'within_tolerance': within_tolerance
    }
