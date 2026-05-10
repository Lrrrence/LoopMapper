"""Debug/diagnostic loop generation with full visibility."""

import math
import uuid
import random
from typing import List, Tuple, Dict, Any

from app.valhalla_client import ValhallaClient
from app.overlap import compute_overlap
from app.polyline import decode_polyline6
from app.config import (
    DEFAULT_NUM_CANDIDATES,
    DEFAULT_ALTERNATES,
    CANDIDATE_JITTER_DISTANCE_FACTOR,
    CANDIDATE_JITTER_ANGLE_DEG,
    CANDIDATE_RADIUS_FACTOR,
    MAX_RETRIES,
    RETRY_TOLERANCE_MULTIPLIER,
    RETRY_RADIUS_MULTIPLIER,
    RETRY_OVERLAP_RELAXATION,
    build_valhalla_costing,
)
from app.models import GenerateLoopRequest, RouteCandidate, ScoreBreakdown
from app.diagnostics import LoopDiagnostics, CandidateDiagnostic, RouteAttempt


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres."""
    R = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def point_at_distance_bearing(lat: float, lon: float, dist_m: float, bearing_deg: float) -> Tuple[float, float]:
    """Compute destination point given start, distance, and bearing."""
    R = 6_371_000.0
    phi1 = math.radians(lat)
    lambda1 = math.radians(lon)
    theta = math.radians(bearing_deg)
    delta = dist_m / R
    phi2 = math.asin(math.sin(phi1) * math.cos(delta) + math.cos(phi1) * math.sin(delta) * math.cos(theta))
    lambda2 = lambda1 + math.atan2(math.sin(theta) * math.sin(delta) * math.cos(phi1), math.cos(delta) - math.sin(phi1) * math.sin(phi2))
    return math.degrees(phi2), math.degrees(lambda2)


def generate_candidates(
    lat: float, lon: float, target_km: float,
    num_candidates: int = DEFAULT_NUM_CANDIDATES, radius_factor: float = None,
) -> List[Tuple[float, float]]:
    """Generate turnaround point candidates around the start location."""
    base_radius_m = target_km * 1000 * (radius_factor if radius_factor is not None else CANDIDATE_RADIUS_FACTOR)
    candidates = []
    angle_step = 360.0 / num_candidates
    for i in range(num_candidates):
        base_angle = i * angle_step
        angle = base_angle + random.uniform(-CANDIDATE_JITTER_ANGLE_DEG, CANDIDATE_JITTER_ANGLE_DEG)
        radius = base_radius_m * random.uniform(1 - CANDIDATE_JITTER_DISTANCE_FACTOR, 1 + CANDIDATE_JITTER_DISTANCE_FACTOR)
        clat, clon = point_at_distance_bearing(lat, lon, radius, angle)
        candidates.append((clat, clon))
    return candidates


def extract_geometry(route: Dict[str, Any]) -> List[List[float]]:
    """Extract GeoJSON coordinates from a Valhalla route response."""
    leg = route.get("legs", [{}])[0]
    shape = leg.get("shape", [])
    if not shape:
        return []
    if isinstance(shape, str):
        return decode_polyline6(shape)
    if isinstance(shape, list) and len(shape) > 0:
        if isinstance(shape[0], dict):
            return [[pt["lon"], pt["lat"]] for pt in shape]
        if isinstance(shape[0], list):
            return shape
    return []


def calculate_elevation(geometry: List[List[float]]) -> Tuple[float, float]:
    """Calculate total elevation gain and loss from 3D coordinates."""
    gain, loss = 0.0, 0.0
    for i in range(1, len(geometry)):
        prev, curr = geometry[i - 1], geometry[i]
        if len(prev) >= 3 and len(curr) >= 3:
            delta = curr[2] - prev[2]
            if delta > 0:
                gain += delta
            else:
                loss += abs(delta)
    return gain, loss


def max_distance_from_start(start_lat: float, start_lon: float, geometry: List[List[float]]) -> float:
    """Find the maximum straight-line distance from start to any point on the route."""
    max_dist = 0.0
    for pt in geometry:
        if len(pt) >= 2:
            d = haversine_m(start_lat, start_lon, pt[1], pt[0])
            if d > max_dist:
                max_dist = d
    return max_dist


def score_candidate(
    actual_km: float, target_km: float, tolerance_km: float,
    overlap_percent: float, max_dist_m: float, actual_km_for_shape: float, prefer_trails: bool,
) -> Tuple[float, ScoreBreakdown]:
    """Score a candidate route on multiple dimensions."""
    dist_error = abs(actual_km - target_km) / tolerance_km if tolerance_km > 0 else 0.0
    distance_score = max(0.0, 1.0 - min(1.0, dist_error))
    loop_score = max(0.0, 1.0 - overlap_percent)
    terrain_score = 0.8 if prefer_trails else 0.5
    shape_factor = actual_km_for_shape * 1000 / (2 * max_dist_m) if max_dist_m > 0 else 0.0
    shape_score = min(1.0, shape_factor)
    total = (
        0.35 * distance_score
        + 0.30 * loop_score
        + 0.20 * terrain_score
        + 0.15 * shape_score
    )
    return round(total, 3), ScoreBreakdown(
        distance=round(distance_score, 3),
        loop=round(loop_score, 3),
        terrain=round(terrain_score, 3),
        shape=round(shape_score, 3),
    )


async def generate_loops_with_diagnostics(
    request: GenerateLoopRequest, valhalla: ValhallaClient,
) -> Tuple[List[RouteCandidate], LoopDiagnostics]:
    """Generate loops and return both candidates and full diagnostics."""
    candidates: List[RouteCandidate] = []
    diag_candidates: List[CandidateDiagnostic] = []
    costing_options = build_valhalla_costing(request.prefer_trails, request.avoid_roads)

    tolerance = request.tolerance_km
    overlap_thresh = request.overlap_threshold
    radius_factor = None

    for attempt in range(MAX_RETRIES + 1):
        turnaround_points = generate_candidates(
            request.lat, request.lon, request.target_km,
            num_candidates=DEFAULT_NUM_CANDIDATES, radius_factor=radius_factor,
        )

        for idx, (tlat, tlon) in enumerate(turnaround_points):
            diag_attempts: List[RouteAttempt] = []
            cand_diag = CandidateDiagnostic(
                candidate_index=idx,
                waypoint_lat=tlat,
                waypoint_lon=tlon,
                attempts=diag_attempts,
                rejected=True,
                rejection_reason="",
            )

            # Out leg
            out_routes = await valhalla.route(
                waypoints=[[request.lat, request.lon], [tlat, tlon]],
                costing=costing_options["costing"],
                costing_options=costing_options.get("costing_options"),
            )
            if not out_routes:
                diag_attempts.append(RouteAttempt(
                    waypoint_lat=tlat, waypoint_lon=tlon, leg="out",
                    success=False, error="Valhalla returned no routes",
                ))
                cand_diag.rejection_reason = "Out leg: no route found"
                diag_candidates.append(cand_diag)
                continue

            out_route = out_routes[0]
            out_geometry = extract_geometry(out_route)
            out_summary = out_route.get("summary", {})
            diag_attempts.append(RouteAttempt(
                waypoint_lat=tlat, waypoint_lon=tlon, leg="out",
                success=len(out_geometry) > 0,
                distance_km=round(out_summary.get("length", 0.0), 2),
                time_sec=out_summary.get("time", 0),
                num_shape_points=len(out_geometry),
                error="" if out_geometry else "Empty geometry",
            ))

            if not out_geometry:
                cand_diag.rejection_reason = "Out leg: empty geometry"
                diag_candidates.append(cand_diag)
                continue

            # Back legs
            back_routes = await valhalla.route(
                waypoints=[[tlat, tlon], [request.lat, request.lon]],
                costing=costing_options["costing"],
                costing_options=costing_options.get("costing_options"),
                alternates=DEFAULT_ALTERNATES,
            )

            back_accepted = False
            for back_route in back_routes:
                back_geometry = extract_geometry(back_route)
                back_summary = back_route.get("summary", {})
                diag_attempts.append(RouteAttempt(
                    waypoint_lat=tlat, waypoint_lon=tlon, leg="back",
                    success=len(back_geometry) > 0,
                    distance_km=round(back_summary.get("length", 0.0), 2),
                    time_sec=back_summary.get("time", 0),
                    num_shape_points=len(back_geometry),
                    error="" if back_geometry else "Empty geometry",
                ))

                if not back_geometry:
                    continue

                loop_geometry = out_geometry + back_geometry[1:]
                overlap = compute_overlap(out_geometry, back_geometry, request.overlap_buffer_m)

                out_dist = out_summary.get("length", 0.0)
                back_dist = back_summary.get("length", 0.0)
                total_dist = out_dist + back_dist

                if overlap > overlap_thresh:
                    if not back_accepted:
                        cand_diag.rejection_reason = f"Overlap {overlap:.1%} exceeds threshold {overlap_thresh:.1%}"
                    continue

                back_accepted = True
                cand_diag.rejected = False
                cand_diag.rejection_reason = ""
                cand_diag.out_distance_km = round(out_dist, 2)
                cand_diag.back_distance_km = round(back_dist, 2)
                cand_diag.total_distance_km = round(total_dist, 2)
                cand_diag.overlap_percent = round(overlap, 3)

                total_time_min = int((out_summary.get("time", 0) + back_summary.get("time", 0)) / 60)
                elev_gain, elev_loss = calculate_elevation(loop_geometry)
                max_dist = max_distance_from_start(request.lat, request.lon, loop_geometry)

                score, breakdown = score_candidate(
                    actual_km=total_dist, target_km=request.target_km,
                    tolerance_km=tolerance, overlap_percent=overlap,
                    max_dist_m=max_dist, actual_km_for_shape=total_dist,
                    prefer_trails=request.prefer_trails,
                )

                candidates.append(RouteCandidate(
                    id=str(uuid.uuid4()),
                    distance_km=round(total_dist, 2),
                    duration_min=total_time_min,
                    elevation_gain_m=round(elev_gain, 1),
                    elevation_loss_m=round(elev_loss, 1),
                    overlap_percent=round(overlap, 3),
                    score=score,
                    score_breakdown=breakdown,
                    geometry={"type": "LineString", "coordinates": loop_geometry},
                ))

            if not back_accepted and not cand_diag.rejection_reason:
                cand_diag.rejection_reason = "Back leg: no valid routes"

            diag_candidates.append(cand_diag)

        candidates.sort(key=lambda c: c.score, reverse=True)
        if len(candidates) >= 1:
            break

        # Relax for retry
        tolerance *= RETRY_TOLERANCE_MULTIPLIER
        overlap_thresh = min(1.0, overlap_thresh + RETRY_OVERLAP_RELAXATION)
        radius_factor = (radius_factor or CANDIDATE_RADIUS_FACTOR) * RETRY_RADIUS_MULTIPLIER

    summary = f"Generated {len(diag_candidates)} candidates, found {len(candidates)} valid loops after {attempt + 1} attempt(s)."
    diagnostics = LoopDiagnostics(
        start_lat=request.lat,
        start_lon=request.lon,
        target_km=request.target_km,
        tolerance_km=request.tolerance_km,
        overlap_threshold=request.overlap_threshold,
        candidates=diag_candidates,
        summary=summary,
    )
    return candidates[:request.max_results], diagnostics


async def generate_loops(
    request: GenerateLoopRequest, valhalla: ValhallaClient,
) -> List[RouteCandidate]:
    """Generate, score, and return the best walking loop candidates."""
    candidates, _ = await generate_loops_with_diagnostics(request, valhalla)
    return candidates
