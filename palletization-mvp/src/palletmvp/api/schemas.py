"""
Data contracts for Palletization MVP API
Based on specification Section 3.2
"""
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum
from datetime import datetime


class DimensionsInput(BaseModel):
    length: float = Field(..., gt=0, description="Length in mm")
    width: float = Field(..., gt=0, description="Width in mm")
    height: float = Field(..., gt=0, description="Height in mm")
    unit: str = Field(default="mm", description="Unit of measurement")


class StackingProperties(BaseModel):
    maxTopLoadKg: float = Field(default=1000, ge=0, description="Maximum weight that can be placed on top")
    isFragile: bool = Field(default=False, description="Item is fragile, nothing can be placed on top")
    crushResistant: bool = Field(default=False, description="Item can withstand high top loads")


class ItemInput(BaseModel):
    sku: str = Field(..., description="Stock keeping unit identifier")
    quantity: int = Field(..., ge=1, description="Number of items")
    dimensions: DimensionsInput
    weightKg: float = Field(..., gt=0, description="Weight of single item in kg")
    keepUpright: bool = Field(default=False, description="Must remain upright, no laying flat")
    canRotateZ90: bool = Field(default=True, description="Can rotate 90° around Z-axis")
    canLayFlat: bool = Field(default=False, description="Can be laid on side")
    stackingProperties: StackingProperties = Field(default_factory=StackingProperties)
    compatibilityTags: List[str] = Field(default_factory=lambda: ["general"], description="Compatibility tags for grouping")


class PalletSpec(BaseModel):
    type: str = Field(default="EUR-1200x800", description="Pallet type identifier")
    deckDimensions: DimensionsInput = Field(..., description="Pallet deck dimensions")
    maxHeightMm: float = Field(..., gt=0, description="Maximum pallet height in mm")
    maxGrossWeightKg: float = Field(..., gt=0, description="Maximum total weight including pallet")
    palletWeightKg: float = Field(default=25, description="Weight of empty pallet")
    cogToleranceX: float = Field(default=50, description="COG tolerance in X direction (mm)")
    cogToleranceY: float = Field(default=50, description="COG tolerance in Y direction (mm)")
    minSupportRatio: float = Field(default=0.75, ge=0.5, le=1.0, description="Minimum support ratio (0.75 = 75%)")
    allowOverhangMm: float = Field(default=0, description="Allowed overhang beyond deck edge")


class PlanMode(str, Enum):
    PALLETIZE_ONLY = "PALLETIZE_ONLY"
    FULL = "FULL"


class PlanOptions(BaseModel):
    deterministic: bool = Field(default=False, description="Use deterministic algorithm")
    timeBudgetMs: int = Field(default=2000, ge=100, description="Time budget for optimization")
    acceptPartialSolution: bool = Field(default=True, description="Accept partial solutions if not all items fit")
    verbosity: str = Field(default="INFO", description="Logging verbosity: INFO, DETAILED, DEBUG")


class PlanRequest(BaseModel):
    requestId: str = Field(..., description="Unique request identifier")
    mode: PlanMode = Field(default=PlanMode.PALLETIZE_ONLY)
    order: dict = Field(..., description="Order containing items list")
    pallet: PalletSpec
    rules: Optional[dict] = Field(default=None, description="Additional rules and objectives")
    options: PlanOptions = Field(default_factory=PlanOptions)


# ===== RESPONSE SCHEMAS =====

class Position3D(BaseModel):
    x: float = Field(..., description="X coordinate in mm")
    y: float = Field(..., description="Y coordinate in mm")
    z: float = Field(..., description="Z coordinate (height) in mm")


class CaseOrientation(BaseModel):
    rotatedZ90: bool = Field(default=False, description="Rotated 90° around Z-axis")
    laidFlat: bool = Field(default=False, description="Laid flat on side")


class PlacedCase(BaseModel):
    instanceId: str = Field(..., description="Unique instance identifier")
    sku: str = Field(..., description="Stock keeping unit")
    position: Position3D
    orientation: CaseOrientation
    dimensionsPlaced: DimensionsInput = Field(..., description="Actual dimensions as placed")
    layerNumber: int = Field(..., description="Layer number (0-indexed)")


class COG(BaseModel):
    x: float = Field(..., description="Center of gravity X coordinate")
    y: float = Field(..., description="Center of gravity Y coordinate")
    z: float = Field(..., description="Center of gravity Z coordinate")
    withinTolerance: bool = Field(..., description="Whether COG is within tolerance zone")


class PalletMetrics(BaseModel):
    volumeUtilizationPct: float = Field(..., description="Volume utilization percentage")
    weightUtilizationPct: float = Field(..., description="Weight utilization percentage")
    grossWeightKg: float = Field(..., description="Total weight including pallet")
    heightMm: float = Field(..., description="Total height of pallet")


class PalletPlan(BaseModel):
    palletId: str = Field(..., description="Pallet identifier")
    metrics: PalletMetrics
    centerOfGravity: COG
    cases: List[PlacedCase]
    warnings: List[str] = Field(default_factory=list, description="Warning messages")
    constraintsApplied: List[str] = Field(default_factory=list, description="List of constraints applied")


class Diagnostics(BaseModel):
    timingMs: dict = Field(..., description="Timing breakdown by phase")
    iterations: dict = Field(..., description="Iteration counts")
    algorithmVersion: str = Field(default="mvp-1.0.0", description="Algorithm version")


class PlanResponse(BaseModel):
    planId: str = Field(..., description="Unique plan identifier")
    status: str = Field(..., description="Status: SUCCESS, PARTIAL, INFEASIBLE, ERROR")
    timestamp: str = Field(..., description="ISO timestamp")
    pallets: List[PalletPlan]
    unplacedItems: List[str] = Field(default_factory=list, description="SKUs that couldn't be placed")
    diagnostics: Diagnostics
