"""Pydantic request and response models."""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

from app.config import DEFAULT_TOLERANCE_KM, DEFAULT_OVERLAP_THRESHOLD, DEFAULT_OVERLAP_BUFFER_M


class GenerateLoopRequest(BaseModel):
    """Request body for generating walking loops."""
    lat: float = Field(..., ge=-90, le=90, description="Start latitude")
    lon: float = Field(..., ge=-180, le=180, description="Start longitude")
    target_km: float = Field(..., gt=0, le=100, description="Target loop distance in kilometres")
    tolerance_km: float = Field(DEFAULT_TOLERANCE_KM, gt=0, le=10, description="Acceptable distance deviation")
    avoid_roads: bool = Field(True, description="Avoid major roads")
    prefer_trails: bool = Field(True, description="Prefer dirt paths and trails")
    overlap_threshold: float = Field(DEFAULT_OVERLAP_THRESHOLD, ge=0, le=1, description="Max allowed overlap fraction")
    overlap_buffer_m: float = Field(DEFAULT_OVERLAP_BUFFER_M, ge=0, le=500, description="Buffer distance in metres for overlap detection")
    max_results: int = Field(3, ge=1, le=10, description="Maximum number of loop candidates to return")
    num_candidates: int = Field(8, ge=4, le=24, description="Number of candidate waypoints to generate per attempt")
    max_retries: int = Field(2, ge=0, le=5, description="Number of retry attempts with relaxed constraints")
    waypoint_radius_factor: float = Field(0.4, ge=0.1, le=0.5, description="Waypoint straight-line distance as a fraction of target distance")


class ScoreBreakdown(BaseModel):
    """Individual score components."""
    distance: float
    loop: float
    terrain: float
    shape: float


class RouteSegment(BaseModel):
    """A coloured segment of a route with a specific road type."""
    road_type: str
    colour: str
    coordinates: List[List[float]]


class SurfaceBreakdown(BaseModel):
    """Distance and percentage for a single road type."""
    km: float
    pct: float


class ElevationPoint(BaseModel):
    """A single point on the elevation profile."""
    distance_km: float
    elevation_m: float


class RouteCandidate(BaseModel):
    """A single generated loop candidate."""
    id: str
    distance_km: float
    duration_min: int
    elevation_gain_m: float
    elevation_loss_m: float
    max_straight_line_distance_km: float = 0.0
    overlap_percent: float
    score: float
    score_breakdown: ScoreBreakdown
    geometry: Dict[str, Any]
    segments: List[RouteSegment] = []
    surface_breakdown: Dict[str, SurfaceBreakdown] = {}
    elevation_profile: List[ElevationPoint] = []


class GenerateLoopResponse(BaseModel):
    """Response containing candidate loops."""
    candidates: List[RouteCandidate]


class ExportGpxRequest(BaseModel):
    """Request body for GPX export."""
    geometry: Dict[str, Any]
    metadata: Optional[Dict[str, Any]] = None
