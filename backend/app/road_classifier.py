"""Road classification and segment colouring for route geometry."""

from typing import Dict, Any, List

from app.valhalla_client import ValhallaClient
from app.overlap import haversine_m


ROAD_TYPE_COLOURS = {
    "footpath": "#27ae60",
    "track": "#d35400",
    "cycleway": "#2980b9",
    "sidewalk": "#16a085",
    "residential": "#95a5a6",
    "unclassified": "#9b59b6",
    "minor_road": "#f39c12",
    "major_road": "#c0392b",
    "motorway": "#8e44ad",
    "other": "#34495e",
}

ROAD_TYPE_LABELS = {
    "footpath": "Footpath / Trail",
    "track": "Track",
    "cycleway": "Cycleway",
    "sidewalk": "Sidewalk",
    "residential": "Residential / Quiet",
    "unclassified": "Unclassified road",
    "minor_road": "Minor Road",
    "major_road": "Major Road",
    "motorway": "Motorway",
    "other": "Other",
}


def classify_edge(edge: Dict[str, Any]) -> str:
    """Map a Valhalla edge to a display road type."""
    use = str(edge.get("use", "")).lower()
    road_class = str(edge.get("road_class", "")).lower()

    if use in ("footway", "path", "pedestrian", "steps", "bridleway"):
        return "footpath"
    if use in ("track", "mountain_bike"):
        return "track"
    if use == "cycleway":
        return "cycleway"
    if use == "sidewalk":
        return "sidewalk"
    if road_class == "unclassified":
        return "unclassified"
    if road_class in ("residential", "living_street"):
        return "residential"
    if road_class in ("tertiary", "secondary", "tertiary_link", "secondary_link", "service"):
        return "minor_road"
    if road_class in ("primary", "trunk", "primary_link", "trunk_link"):
        return "major_road"
    if road_class == "motorway":
        return "motorway"
    return "other"


def _segment_distance_km(coords: List[List[float]]) -> float:
    """Calculate distance of a coordinate segment in kilometres."""
    total = 0.0
    for j in range(1, len(coords)):
        total += haversine_m(coords[j - 1][1], coords[j - 1][0], coords[j][1], coords[j][0])
    return total / 1000.0


async def build_segments(
    valhalla: ValhallaClient,
    geometry: List[List[float]],
    costing: str = "pedestrian",
    costing_options: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """Classify route geometry into coloured segments using Valhalla trace_attributes.

    Returns:
        Dict with keys "segments" (list of {road_type, colour, coordinates})
        and "breakdown" (dict of road_type -> {km, pct}).
    """
    if not geometry or len(geometry) < 2:
        return {
            "segments": [{"road_type": "other", "colour": ROAD_TYPE_COLOURS["other"], "coordinates": geometry or []}],
            "breakdown": {},
        }

    shape = [{"lat": pt[1], "lon": pt[0]} for pt in geometry]
    try:
        result = await valhalla.trace_attributes(shape, costing=costing, costing_options=costing_options)
    except Exception:
        return {
            "segments": [{"road_type": "other", "colour": ROAD_TYPE_COLOURS["other"], "coordinates": geometry}],
            "breakdown": {},
        }

    edges = result.get("edges", [])
    matched = result.get("matched_points", [])

    if not edges or not matched:
        return {
            "segments": [{"road_type": "other", "colour": ROAD_TYPE_COLOURS["other"], "coordinates": geometry}],
            "breakdown": {},
        }

    # Build segments by grouping consecutive points with the same edge type
    segments = []
    current_type = None
    current_coords = []

    for i, pt in enumerate(matched):
        # Use the original geometry coordinate (preserves elevation if present)
        orig_coord = geometry[min(i, len(geometry) - 1)]
        edge_idx = pt.get("edge_index", -1)
        if edge_idx < 0 or edge_idx >= len(edges):
            edge_type = "other"
        else:
            edge_type = classify_edge(edges[edge_idx])

        if edge_type != current_type:
            if current_coords:
                segments.append({
                    "road_type": current_type,
                    "colour": ROAD_TYPE_COLOURS.get(current_type, ROAD_TYPE_COLOURS["other"]),
                    "coordinates": current_coords,
                })
            current_type = edge_type
            current_coords = [orig_coord]
        else:
            current_coords.append(orig_coord)

    if current_coords:
        segments.append({
            "road_type": current_type,
            "colour": ROAD_TYPE_COLOURS.get(current_type, ROAD_TYPE_COLOURS["other"]),
            "coordinates": current_coords,
        })

    # Compute distance breakdown
    breakdown = {}
    total_km = 0.0
    for seg in segments:
        km = _segment_distance_km(seg["coordinates"])
        rt = seg["road_type"]
        if rt not in breakdown:
            breakdown[rt] = {"km": 0.0, "pct": 0.0}
        breakdown[rt]["km"] += km
        total_km += km

    for v in breakdown.values():
        v["pct"] = round((v["km"] / total_km * 100), 1) if total_km > 0 else 0.0
        v["km"] = round(v["km"], 2)

    return {"segments": segments, "breakdown": breakdown}
