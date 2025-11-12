"""
Main palletizer solver
Implements layer-by-layer placement with skyline algorithm and COG optimization
"""
import time
import random
from typing import List, Optional, Tuple
import uuid

from ..domain.models import Case, Pallet, PalletizationResult
from ..domain.constraints import (
    preprocess_cases,
    check_all_hard_constraints,
    get_orientation_priority,
    check_cog_tolerance
)
from ..geometry.skyline import Skyline


def ensure_determinism(seed: int = 42):
    """
    Make entire pipeline deterministic

    Args:
        seed: Random seed
    """
    random.seed(seed)
    # Note: numpy seeding would go here if we use numpy random


class Palletizer:
    """
    Main palletization solver using layer-by-layer skyline algorithm
    """

    def __init__(self, pallet_spec: dict, options: dict = None):
        """
        Initialize palletizer

        Args:
            pallet_spec: Pallet specification dictionary
            options: Solver options
        """
        self.pallet_spec = pallet_spec
        self.options = options or {}

        # Extract pallet parameters
        self.deck_length = pallet_spec['deckDimensions']['length']
        self.deck_width = pallet_spec['deckDimensions']['width']
        self.max_height = pallet_spec['maxHeightMm']
        self.max_gross_weight = pallet_spec['maxGrossWeightKg']
        self.pallet_weight = pallet_spec.get('palletWeightKg', 25.0)
        self.cog_tolerance_x = pallet_spec.get('cogToleranceX', 50.0)
        self.cog_tolerance_y = pallet_spec.get('cogToleranceY', 50.0)
        self.min_support_ratio = pallet_spec.get('minSupportRatio', 0.75)
        self.allow_overhang = pallet_spec.get('allowOverhangMm', 0.0)

        # Options
        self.deterministic = self.options.get('deterministic', False)
        self.time_budget_ms = self.options.get('timeBudgetMs', 2000)
        self.accept_partial = self.options.get('acceptPartialSolution', True)

        # Diagnostics
        self.timing = {}
        self.iterations = {
            'placementAttempts': 0,
            'cogSwaps': 0,
            'layersCreated': 0
        }

    def palletize(self, cases: List[Case]) -> PalletizationResult:
        """
        Main palletization algorithm

        Args:
            cases: List of cases to place

        Returns:
            PalletizationResult with placed cases and diagnostics
        """
        start_time = time.time()

        # Ensure determinism if requested
        if self.deterministic:
            ensure_determinism(seed=42)

        try:
            # Phase 1: Preprocessing
            t0 = time.time()
            sorted_cases = preprocess_cases(cases)
            self.timing['preprocessing'] = (time.time() - t0) * 1000

            # Phase 2: Layer-by-layer placement
            t0 = time.time()
            pallet = self._create_pallet()
            unplaced_cases = self._place_cases_layered(sorted_cases, pallet)
            self.timing['palletization'] = (time.time() - t0) * 1000

            # Phase 3: COG improvement
            t0 = time.time()
            self._improve_cog(pallet)
            self.timing['cogImprovement'] = (time.time() - t0) * 1000

            # Phase 4: Validation
            within_tolerance, cog_info = check_cog_tolerance(pallet)
            if not within_tolerance:
                pallet.add_warning("WARNING_COG_VIOLATION")

            # Determine status
            if len(unplaced_cases) == 0:
                status = "SUCCESS"
            elif len(pallet.placed_cases) > 0 and self.accept_partial:
                status = "PARTIAL"
            else:
                status = "INFEASIBLE"

            self.timing['total'] = (time.time() - start_time) * 1000

            return PalletizationResult(
                status=status,
                pallets=[pallet],
                unplaced_cases=unplaced_cases,
                timing_ms=self.timing,
                iterations=self.iterations
            )

        except Exception as e:
            self.timing['total'] = (time.time() - start_time) * 1000
            return PalletizationResult(
                status="ERROR",
                pallets=[],
                unplaced_cases=cases,
                error_message=str(e),
                timing_ms=self.timing,
                iterations=self.iterations
            )

    def _create_pallet(self) -> Pallet:
        """Create a new empty pallet"""
        return Pallet(
            pallet_id=f"P{str(uuid.uuid4())[:8]}",
            deck_length=self.deck_length,
            deck_width=self.deck_width,
            max_height=self.max_height,
            max_gross_weight=self.max_gross_weight,
            pallet_weight=self.pallet_weight,
            cog_tolerance_x=self.cog_tolerance_x,
            cog_tolerance_y=self.cog_tolerance_y,
            min_support_ratio=self.min_support_ratio,
            allow_overhang_mm=self.allow_overhang
        )

    def _place_cases_layered(self, cases: List[Case], pallet: Pallet) -> List[Case]:
        """
        Place cases layer by layer using skyline algorithm

        Args:
            cases: Sorted list of cases to place
            pallet: Pallet to place cases on

        Returns:
            List of unplaced cases
        """
        current_z = 0.0
        layer_number = 0
        unplaced_cases = []

        # Create skyline for first layer
        skyline = Skyline(self.deck_length, self.deck_width)

        cases_to_place = cases.copy()

        while cases_to_place:
            # Try to place cases in current layer
            placed_in_layer = []
            remaining_cases = []

            for case in cases_to_place:
                placed = self._try_place_case(case, current_z, layer_number, skyline, pallet)

                if placed:
                    placed_in_layer.append(case)
                else:
                    remaining_cases.append(case)

            # If no cases placed in this layer, stop
            if not placed_in_layer:
                unplaced_cases.extend(remaining_cases)
                break

            # Move to next layer
            layer_height = max(c.placed_height for c in placed_in_layer)
            current_z += layer_height
            layer_number += 1
            self.iterations['layersCreated'] += 1

            # Check height limit
            if current_z >= self.max_height:
                unplaced_cases.extend(remaining_cases)
                break

            # Reset skyline for next layer (start fresh at new Z)
            skyline = Skyline(self.deck_length, self.deck_width)

            cases_to_place = remaining_cases

        return unplaced_cases

    def _try_place_case(
        self,
        case: Case,
        z: float,
        layer_number: int,
        skyline: Skyline,
        pallet: Pallet
    ) -> bool:
        """
        Try to place a case using skyline algorithm

        Args:
            case: Case to place
            z: Current Z height
            layer_number: Current layer number
            skyline: Skyline object for current layer
            pallet: Pallet object

        Returns:
            True if placed successfully, False otherwise
        """
        # Try different orientations
        orientations = get_orientation_priority(case)

        for orientation_name, length, width, height in orientations:
            self.iterations['placementAttempts'] += 1

            # Apply orientation to case
            case_copy = case.copy()
            case_copy.placed_length = length
            case_copy.placed_width = width
            case_copy.placed_height = height

            # Set orientation flags
            if orientation_name == 'rotated_z90':
                case_copy.rotated_z90 = True
            elif 'laid' in orientation_name:
                case_copy.laid_flat = True

            # Try to find position using skyline
            position = skyline.find_position(length, width)

            if position is None:
                continue

            x, y = position

            # Check all hard constraints
            is_valid, errors = check_all_hard_constraints(case_copy, x, y, z, pallet)

            if is_valid:
                # Place case
                case_copy.place(x, y, z, layer_number)
                pallet.add_case(case_copy)

                # Update skyline
                skyline.place_case(x, y, length, width)

                # Update original case reference
                case.x = case_copy.x
                case.y = case_copy.y
                case.z = case_copy.z
                case.placed_length = case_copy.placed_length
                case.placed_width = case_copy.placed_width
                case.placed_height = case_copy.placed_height
                case.layer_number = case_copy.layer_number
                case.rotated_z90 = case_copy.rotated_z90
                case.laid_flat = case_copy.laid_flat

                return True

        return False

    def _improve_cog(self, pallet: Pallet, max_swaps: int = 10):
        """
        Improve center of gravity by swapping cases

        Simple heuristic:
        - If COG is left of center, try swapping left-side heavy cases with right-side light cases
        - If COG is right of center, do the opposite
        - Similar for Y direction

        Args:
            pallet: Pallet with placed cases
            max_swaps: Maximum number of swap attempts
        """
        if not pallet.placed_cases or len(pallet.placed_cases) < 2:
            return

        center_x = pallet.deck_length / 2
        center_y = pallet.deck_width / 2

        for _ in range(max_swaps):
            within_tolerance, cog_info = check_cog_tolerance(pallet)

            if within_tolerance:
                break

            cog_x = cog_info['x']
            cog_y = cog_info['y']

            # Determine swap direction
            if abs(cog_x - center_x) > pallet.cog_tolerance_x:
                # X-direction imbalance
                if cog_x < center_x:
                    # COG is left, swap left-heavy with right-light
                    self._try_swap_x(pallet, 'left_to_right')
                else:
                    # COG is right, swap right-heavy with left-light
                    self._try_swap_x(pallet, 'right_to_left')

            if abs(cog_y - center_y) > pallet.cog_tolerance_y:
                # Y-direction imbalance
                if cog_y < center_y:
                    self._try_swap_y(pallet, 'front_to_back')
                else:
                    self._try_swap_y(pallet, 'back_to_front')

    def _try_swap_x(self, pallet: Pallet, direction: str):
        """
        Try to swap cases to improve X-direction COG

        Args:
            pallet: Pallet object
            direction: 'left_to_right' or 'right_to_left'
        """
        center_x = pallet.deck_length / 2

        # Find candidates
        if direction == 'left_to_right':
            left_cases = [c for c in pallet.placed_cases if c.x < center_x]
            right_cases = [c for c in pallet.placed_cases if c.x >= center_x]

            if not left_cases or not right_cases:
                return

            # Sort: heaviest left, lightest right
            left_heavy = max(left_cases, key=lambda c: c.weight)
            right_light = min(right_cases, key=lambda c: c.weight)

        else:  # right_to_left
            left_cases = [c for c in pallet.placed_cases if c.x < center_x]
            right_cases = [c for c in pallet.placed_cases if c.x >= center_x]

            if not left_cases or not right_cases:
                return

            right_heavy = max(right_cases, key=lambda c: c.weight)
            left_light = min(left_cases, key=lambda c: c.weight)
            left_heavy = left_light
            right_light = right_heavy

        # Perform swap (simple position swap)
        # Note: This is a simplified swap that doesn't re-validate constraints
        # A full implementation would need to check if swap is valid
        temp_x = left_heavy.x
        left_heavy.x = right_light.x
        right_light.x = temp_x

        self.iterations['cogSwaps'] += 1

    def _try_swap_y(self, pallet: Pallet, direction: str):
        """
        Try to swap cases to improve Y-direction COG

        Args:
            pallet: Pallet object
            direction: 'front_to_back' or 'back_to_front'
        """
        center_y = pallet.deck_width / 2

        # Similar logic to _try_swap_x but for Y direction
        if direction == 'front_to_back':
            front_cases = [c for c in pallet.placed_cases if c.y < center_y]
            back_cases = [c for c in pallet.placed_cases if c.y >= center_y]

            if not front_cases or not back_cases:
                return

            front_heavy = max(front_cases, key=lambda c: c.weight)
            back_light = min(back_cases, key=lambda c: c.weight)

            temp_y = front_heavy.y
            front_heavy.y = back_light.y
            back_light.y = temp_y

        else:  # back_to_front
            front_cases = [c for c in pallet.placed_cases if c.y < center_y]
            back_cases = [c for c in pallet.placed_cases if c.y >= center_y]

            if not front_cases or not back_cases:
                return

            back_heavy = max(back_cases, key=lambda c: c.weight)
            front_light = min(front_cases, key=lambda c: c.weight)

            temp_y = back_heavy.y
            back_heavy.y = front_light.y
            front_light.y = temp_y

        self.iterations['cogSwaps'] += 1
