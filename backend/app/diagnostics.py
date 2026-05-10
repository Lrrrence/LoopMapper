"""Diagnostics / debug helpers for loop generation."""

from typing import List, Dict, Any
from pydantic import BaseModel, Field

from app.models import GenerateLoopRequest


class RouteAttempt(BaseModel):
    """Details of a single routing attempt."""
    waypoint_lat: float
    waypoint_lon: float
    leg: str = Field(..., description="'out' or 'back'")
    success: bool
    distance_km: float = 0.0
    time_sec: float = 0.0
    num_shape_points: int = 0
    error: str = ""


class CandidateDiagnostic(BaseModel):
    """Diagnostics for a single candidate loop."""
    candidate_index: int
    waypoint_lat: float
    waypoint_lon: float
    out_distance_km: float = 0.0
    back_distance_km: float = 0.0
    total_distance_km: float = 0.0
    max_straight_line_distance_km: float = 0.0
    overlap_percent: float = 0.0
    rejected: bool
    rejection_reason: str = ""
    attempts: List[RouteAttempt]


class LoopDiagnostics(BaseModel):
    """Full diagnostic output for a loop generation request."""
    start_lat: float
    start_lon: float
    target_km: float
    tolerance_km: float
    overlap_threshold: float
    candidates: List[CandidateDiagnostic]
    summary: str = ""
