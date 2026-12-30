"""Evaluation benchmark report endpoint."""

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status

from app.config import Settings, get_settings
from app.schemas.eval import EvalReportResponse

router = APIRouter(prefix="/api/v1/evals", tags=["evals"])


@router.get("/latest", response_model=EvalReportResponse)
async def get_latest_eval_report(
    settings: Settings = Depends(get_settings),
) -> EvalReportResponse:
    """Return the latest A/B evaluation benchmark report written by evals.run_ab_eval."""
    path = Path(settings.eval_results_path)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[2] / path
    if not path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No evaluation report found yet. Run `python -m evals.run_ab_eval` first.",
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    return EvalReportResponse.model_validate(data)
