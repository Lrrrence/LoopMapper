"""Geometric overlap detection between route legs."""

import math


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in metres between two coordinates."""
    R = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def compute_overlap(out_coords: list, back_coords: list, buffer_m: float = 15.0) -> float:
    """Compute the fraction of the back leg that retraces the out leg.

    For each sampled point along the back leg, check if it is within
    ``buffer_m`` of any point on the out leg. The overlap fraction is the
    proportion of back-leg samples that are "near" the out leg.

    This is more robust than buffered LineString intersection because it
    handles cases where Valhalla returns slightly different polylines for the
    same physical path (e.g., opposite sides of a road).

    Args:
        out_coords: GeoJSON coordinates for the outbound leg.
        back_coords: GeoJSON coordinates for the return leg.
        buffer_m: Distance threshold in metres.

    Returns:
        Overlap fraction (0.0 to 1.0).
    """
    if not out_coords or len(out_coords) < 2 or not back_coords or len(back_coords) < 2:
        return 0.0

    # Build a lookup of out-leg points
    out_points = [(pt[1], pt[0]) for pt in out_coords]

    # Sample the back leg at roughly 20 m intervals (minimum 10 samples)
    back_points = [(pt[1], pt[0]) for pt in back_coords]
    total_back_length_m = 0.0
    for i in range(1, len(back_points)):
        total_back_length_m += haversine_m(*back_points[i - 1], *back_points[i])

    num_samples = max(10, int(total_back_length_m / 20))
    if num_samples <= 1:
        num_samples = len(back_points)

    # Evenly spaced indices along back_coords
    indices = [int(i * (len(back_coords) - 1) / max(1, num_samples - 1)) for i in range(num_samples)]

    overlapping = 0
    for idx in indices:
        blat, blon = back_points[idx]
        # Check distance to every out point; if any is within buffer, count as overlap
        near = False
        for olat, olon in out_points:
            if haversine_m(blat, blon, olat, olon) <= buffer_m:
                near = True
                break
        if near:
            overlapping += 1

    return overlapping / num_samples
