"""
FastAPI server for Palletization MVP
Phase 1: Basic scaffolding
"""
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from datetime import datetime
import uuid

from .schemas import PlanRequest, PlanResponse

app = FastAPI(
    title="Palletization MVP",
    version="1.0.0",
    description="3D palletization optimization service"
)


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "mvp-1.0.0",
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


@app.post("/api/v1/plan", response_model=PlanResponse)
async def plan(request: PlanRequest):
    """
    Main palletization planning endpoint
    """
    try:
        # Import here to avoid circular dependencies
        from ..solver.palletizer import Palletizer
        from ..utils.converters import request_to_cases, result_to_response

        # Convert request to cases
        cases = request_to_cases(request)

        if not cases:
            raise HTTPException(
                status_code=400,
                detail="No items in order"
            )

        # Create palletizer
        pallet_spec = {
            'deckDimensions': {
                'length': request.pallet.deckDimensions.length,
                'width': request.pallet.deckDimensions.width
            },
            'maxHeightMm': request.pallet.maxHeightMm,
            'maxGrossWeightKg': request.pallet.maxGrossWeightKg,
            'palletWeightKg': request.pallet.palletWeightKg,
            'cogToleranceX': request.pallet.cogToleranceX,
            'cogToleranceY': request.pallet.cogToleranceY,
            'minSupportRatio': request.pallet.minSupportRatio,
            'allowOverhangMm': request.pallet.allowOverhangMm
        }

        options = {
            'deterministic': request.options.deterministic,
            'timeBudgetMs': request.options.timeBudgetMs,
            'acceptPartialSolution': request.options.acceptPartialSolution
        }

        palletizer = Palletizer(pallet_spec, options)

        # Run palletization
        result = palletizer.palletize(cases)

        # Convert result to response
        response = result_to_response(result, request.requestId)

        return response

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "service": "Palletization MVP",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "plan": "/api/v1/plan"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
