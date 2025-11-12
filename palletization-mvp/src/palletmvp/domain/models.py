"""
Domain models for palletization
Core data structures for cases, pallets, and placement
"""
from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum


@dataclass
class Case:
    """
    Represents a single case (box) to be placed on a pallet
    """
    # Identity
    instance_id: str
    sku: str

    # Original dimensions (mm)
    length: float
    width: float
    height: float

    # Weight (kg)
    weight: float

    # Constraints
    keep_upright: bool = False
    can_rotate_z90: bool = True
    can_lay_flat: bool = False

    # Stacking properties
    max_top_load_kg: float = 1000.0
    is_fragile: bool = False
    crush_resistant: bool = False

    # Placement (filled when placed)
    x: Optional[float] = None
    y: Optional[float] = None
    z: Optional[float] = None

    # Orientation applied
    rotated_z90: bool = False
    laid_flat: bool = False

    # Dimensions as placed (after rotation/laying flat)
    placed_length: Optional[float] = None
    placed_width: Optional[float] = None
    placed_height: Optional[float] = None

    # Layer tracking
    layer_number: int = 0

    # Compatibility
    compatibility_tags: List[str] = field(default_factory=lambda: ["general"])

    def __post_init__(self):
        """Initialize placed dimensions to original if not set"""
        if self.placed_length is None:
            self.placed_length = self.length
        if self.placed_width is None:
            self.placed_width = self.width
        if self.placed_height is None:
            self.placed_height = self.height

    @property
    def footprint_area(self) -> float:
        """Calculate footprint area of placed case"""
        return self.placed_length * self.placed_width

    @property
    def volume(self) -> float:
        """Calculate volume of case"""
        return self.placed_length * self.placed_width * self.placed_height

    @property
    def density(self) -> float:
        """Calculate density (kg/mm³)"""
        return self.weight / self.volume if self.volume > 0 else 0

    @property
    def is_placed(self) -> bool:
        """Check if case has been placed"""
        return self.x is not None and self.y is not None and self.z is not None

    @property
    def center(self) -> tuple:
        """Get center point of case"""
        if not self.is_placed:
            return (0, 0, 0)
        return (
            self.x + self.placed_length / 2,
            self.y + self.placed_width / 2,
            self.z + self.placed_height / 2
        )

    def place(self, x: float, y: float, z: float, layer_number: int = 0):
        """
        Mark case as placed at given position

        Args:
            x: X coordinate
            y: Y coordinate
            z: Z coordinate (height)
            layer_number: Layer number (0-indexed)
        """
        self.x = x
        self.y = y
        self.z = z
        self.layer_number = layer_number

    def apply_orientation(self, rotated_z90: bool = False, laid_flat: bool = False):
        """
        Apply orientation transformation

        Args:
            rotated_z90: Rotate 90° around Z-axis (swap length/width)
            laid_flat: Lay case on its side
        """
        self.rotated_z90 = rotated_z90
        self.laid_flat = laid_flat

        if laid_flat:
            # Laying flat: height becomes a horizontal dimension
            # Multiple options - using simple heuristic
            self.placed_length = self.width
            self.placed_width = self.height
            self.placed_height = self.length
        elif rotated_z90:
            # Rotate around Z: swap length and width
            self.placed_length = self.width
            self.placed_width = self.length
            self.placed_height = self.height
        else:
            # Original orientation
            self.placed_length = self.length
            self.placed_width = self.width
            self.placed_height = self.height

    def copy(self):
        """Create a copy of this case"""
        return Case(
            instance_id=self.instance_id,
            sku=self.sku,
            length=self.length,
            width=self.width,
            height=self.height,
            weight=self.weight,
            keep_upright=self.keep_upright,
            can_rotate_z90=self.can_rotate_z90,
            can_lay_flat=self.can_lay_flat,
            max_top_load_kg=self.max_top_load_kg,
            is_fragile=self.is_fragile,
            crush_resistant=self.crush_resistant,
            compatibility_tags=self.compatibility_tags.copy()
        )


@dataclass
class Pallet:
    """
    Represents a pallet with placed cases
    """
    # Identity
    pallet_id: str

    # Dimensions (mm)
    deck_length: float
    deck_width: float
    max_height: float

    # Weight limits (kg)
    max_gross_weight: float
    pallet_weight: float = 25.0

    # COG tolerances (mm)
    cog_tolerance_x: float = 50.0
    cog_tolerance_y: float = 50.0

    # Support requirements
    min_support_ratio: float = 0.75
    allow_overhang_mm: float = 0.0

    # Placed cases
    placed_cases: List[Case] = field(default_factory=list)

    # Warnings
    warnings: List[str] = field(default_factory=list)

    # Constraints applied
    constraints_applied: List[str] = field(default_factory=list)

    @property
    def current_weight(self) -> float:
        """Calculate current total weight including pallet"""
        cases_weight = sum(c.weight for c in self.placed_cases)
        return cases_weight + self.pallet_weight

    @property
    def current_height(self) -> float:
        """Calculate current maximum height"""
        if not self.placed_cases:
            return 0
        return max(c.z + c.placed_height for c in self.placed_cases)

    @property
    def volume_utilization(self) -> float:
        """Calculate volume utilization percentage"""
        total_volume = self.deck_length * self.deck_width * self.max_height
        used_volume = sum(c.volume for c in self.placed_cases)
        return (used_volume / total_volume * 100) if total_volume > 0 else 0

    @property
    def weight_utilization(self) -> float:
        """Calculate weight utilization percentage"""
        return (self.current_weight / self.max_gross_weight * 100) if self.max_gross_weight > 0 else 0

    @property
    def center(self) -> tuple:
        """Get center of pallet deck"""
        return (self.deck_length / 2, self.deck_width / 2, 0)

    def can_add_case(self, case: Case) -> tuple[bool, Optional[str]]:
        """
        Check if case can be added to pallet (weight check only)

        Returns:
            (can_add, reason): Tuple of boolean and optional reason string
        """
        new_weight = self.current_weight + case.weight

        if new_weight > self.max_gross_weight:
            return False, f"Weight limit exceeded: {new_weight:.1f}kg > {self.max_gross_weight:.1f}kg"

        return True, None

    def add_case(self, case: Case):
        """
        Add a placed case to the pallet

        Args:
            case: Case object (must already have placement coordinates set)
        """
        if not case.is_placed:
            raise ValueError("Case must be placed before adding to pallet")

        self.placed_cases.append(case)

    def add_warning(self, warning: str):
        """Add a warning message"""
        if warning not in self.warnings:
            self.warnings.append(warning)

    def add_constraint(self, constraint: str):
        """Add a constraint that was applied"""
        if constraint not in self.constraints_applied:
            self.constraints_applied.append(constraint)

    def get_cases_at_layer(self, layer_number: int) -> List[Case]:
        """Get all cases at a specific layer"""
        return [c for c in self.placed_cases if c.layer_number == layer_number]

    def get_cases_below(self, z: float, tolerance: float = 0.001) -> List[Case]:
        """
        Get all cases below a given Z height

        Args:
            z: Z coordinate
            tolerance: Tolerance for floating point comparison

        Returns:
            List of cases below Z
        """
        return [c for c in self.placed_cases if c.z + c.placed_height <= z + tolerance]


@dataclass
class PalletizationResult:
    """
    Result of palletization operation
    """
    status: str  # SUCCESS, PARTIAL, INFEASIBLE, ERROR
    pallets: List[Pallet]
    unplaced_cases: List[Case] = field(default_factory=list)
    error_message: Optional[str] = None

    # Diagnostics
    timing_ms: dict = field(default_factory=dict)
    iterations: dict = field(default_factory=dict)
    algorithm_version: str = "mvp-1.0.0"

    @property
    def total_cases_placed(self) -> int:
        """Count total cases placed across all pallets"""
        return sum(len(p.placed_cases) for p in self.pallets)

    @property
    def total_cases(self) -> int:
        """Count total cases (placed + unplaced)"""
        return self.total_cases_placed + len(self.unplaced_cases)

    @property
    def placement_rate(self) -> float:
        """Calculate placement success rate"""
        if self.total_cases == 0:
            return 0.0
        return (self.total_cases_placed / self.total_cases) * 100
