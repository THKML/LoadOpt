"""
Basic integration tests for palletization MVP
"""
import pytest
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from palletmvp.domain.models import Case, Pallet
from palletmvp.solver.palletizer import Palletizer
from palletmvp.geometry.skyline import Skyline
from palletmvp.geometry.visualization import visualize_pallet


def test_skyline_basic():
    """Test basic skyline functionality"""
    skyline = Skyline(1200, 800)

    # Should find position at origin
    pos = skyline.find_position(400, 300)
    assert pos == (0, 0)

    # Place case
    skyline.place_case(0, 0, 400, 300)
    assert len(skyline.segments) >= 2

    # Should find next position
    pos2 = skyline.find_position(300, 300)
    assert pos2 is not None
    print(f"✓ Skyline basic test passed. Next position: {pos2}")


def test_case_creation():
    """Test case model creation"""
    case = Case(
        instance_id="TEST-001",
        sku="BOX-A",
        length=400,
        width=300,
        height=200,
        weight=12.0,
        keep_upright=True
    )

    assert case.footprint_area == 120000
    assert case.volume == 24000000
    assert not case.is_placed

    case.place(100, 200, 0, layer_number=0)
    assert case.is_placed
    assert case.x == 100
    assert case.y == 200
    assert case.z == 0
    print("✓ Case creation test passed")


def test_simple_palletization():
    """Test simple palletization with a few cases"""
    # Create test cases
    cases = [
        Case(
            instance_id="BOX-1",
            sku="BOX-LARGE",
            length=400,
            width=300,
            height=200,
            weight=12.0,
            keep_upright=True
        ),
        Case(
            instance_id="BOX-2",
            sku="BOX-MEDIUM",
            length=300,
            width=300,
            height=150,
            weight=8.0,
            keep_upright=False
        ),
        Case(
            instance_id="BOX-3",
            sku="BOX-SMALL",
            length=200,
            width=200,
            height=100,
            weight=4.0,
            keep_upright=False
        )
    ]

    # Create palletizer
    pallet_spec = {
        'deckDimensions': {'length': 1200, 'width': 800},
        'maxHeightMm': 1800,
        'maxGrossWeightKg': 500,
        'palletWeightKg': 25,
        'cogToleranceX': 50,
        'cogToleranceY': 50,
        'minSupportRatio': 0.75,
        'allowOverhangMm': 0
    }

    options = {
        'deterministic': True,
        'timeBudgetMs': 2000,
        'acceptPartialSolution': True
    }

    palletizer = Palletizer(pallet_spec, options)
    result = palletizer.palletize(cases)

    # Check result
    assert result.status in ['SUCCESS', 'PARTIAL']
    assert len(result.pallets) >= 1
    assert result.total_cases_placed >= 1

    print(f"✓ Simple palletization test passed")
    print(f"  Status: {result.status}")
    print(f"  Cases placed: {result.total_cases_placed}/{result.total_cases}")
    print(f"  Timing: {result.timing_ms.get('total', 0):.1f}ms")
    print(f"  Iterations: {result.iterations}")

    # Visualize result
    if result.pallets:
        pallet = result.pallets[0]
        output_dir = os.path.join(os.path.dirname(__file__), '..', 'test_output')
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, 'test_simple_palletization.png')

        try:
            visualize_pallet(pallet, save_path=output_path)
            print(f"  Visualization saved to: {output_path}")
        except Exception as e:
            print(f"  Warning: Could not save visualization: {e}")

    return result


if __name__ == "__main__":
    print("Running basic palletization tests...\n")

    test_skyline_basic()
    print()

    test_case_creation()
    print()

    test_simple_palletization()
    print()

    print("All basic tests passed! ✓")
