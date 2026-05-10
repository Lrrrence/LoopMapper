"""Elevation lookup via OpenTopoData API."""

import math
from typing import List, Tuple

import httpx

OPENTOPODATA_URL = "https://api.opentopodata.org/v1/srtm90m"
MAX_LOCATIONS_PER_REQUEST = 100  # OpenTopoData free tier limit


async def fetch_elevations(coords: List[List[float]]) -> List[float]:
    """Query OpenTopoData for elevation at given [lon, lat] coordinates.

    Returns a list of elevation values (metres) in the same order as coords.
    If the API fails, returns a list of zeros.
    """
    if not coords:
        return []

    # Sample at ~50 m intervals to stay within API limits
    sampled = _sample_coords(coords, interval_m=50)
    if not sampled:
        return [0.0] * len(coords)

    # Build index map: which original coordinate each sample came from
    sampled_indices = _build_sample_indices(coords, interval_m=50)
    if not sampled_indices:
        return [0.0] * len(coords)

    # Batch into chunks of MAX_LOCATIONS_PER_REQUEST
    all_results = []
    for chunk_start in range(0, len(sampled), MAX_LOCATIONS_PER_REQUEST):
        chunk = sampled[chunk_start:chunk_start + MAX_LOCATIONS_PER_REQUEST]
        # OpenTopoData expects locations as "lat,lng|lat,lng" string
        loc_str = "|".join([f"{pt[1]},{pt[0]}" for pt in chunk])
        payload = {"locations": loc_str}
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(OPENTOPODATA_URL, json=payload)
                resp.raise_for_status()
                data = resp.json()
                if data.get("status") != "OK":
                    print(f"[elevation] API error: {data.get('error', 'unknown')}")
                    all_results.extend([0.0] * len(chunk))
                    continue
                results = data.get("results", [])
                if len(results) != len(chunk):
                    print(f"[elevation] Mismatch: expected {len(chunk)} results, got {len(results)}")
                for r in results:
                    all_results.append(r.get("elevation", 0.0) if r.get("elevation") is not None else 0.0)
        except Exception as exc:
            print(f"[elevation] API exception: {exc}")
            all_results.extend([0.0] * len(chunk))

    # Map sampled elevations back to original coordinates
    elevations = _map_to_original(all_results, sampled_indices, len(coords))
    return elevations


def _sample_coords(coords: List[List[float]], interval_m: float = 50.0) -> List[List[float]]:
    """Sample coordinates at roughly ``interval_m`` spacing."""
    if not coords:
        return []
    if len(coords) <= 2:
        return coords

    sampled = [coords[0]]
    dist_acc = 0.0
    for i in range(1, len(coords)):
        dist = haversine_m(coords[i - 1][1], coords[i - 1][0], coords[i][1], coords[i][0])
        dist_acc += dist
        if dist_acc >= interval_m:
            sampled.append(coords[i])
            dist_acc = 0.0
    if sampled[-1] != coords[-1]:
        sampled.append(coords[-1])
    return sampled


def _build_sample_indices(coords: List[List[float]], interval_m: float = 50.0) -> List[int]:
    """Return the original indices of sampled coordinates."""
    if not coords:
        return []
    if len(coords) <= 2:
        return list(range(len(coords)))

    indices = [0]
    dist_acc = 0.0
    for i in range(1, len(coords)):
        dist = haversine_m(coords[i - 1][1], coords[i - 1][0], coords[i][1], coords[i][0])
        dist_acc += dist
        if dist_acc >= interval_m:
            indices.append(i)
            dist_acc = 0.0
    if indices[-1] != len(coords) - 1:
        indices.append(len(coords) - 1)
    return indices


def _map_to_original(sampled_ele: List[float], sampled_indices: List[int], target_len: int) -> List[float]:
    """Map sampled elevations back to original coordinate count using linear interpolation."""
    if not sampled_ele or not sampled_indices:
        return [0.0] * target_len
    if len(sampled_ele) == 1:
        return sampled_ele * target_len

    result = [0.0] * target_len
    # Fill known points
    for ele, idx in zip(sampled_ele, sampled_indices):
        if idx < target_len:
            result[idx] = ele

    # Interpolate between known points
    for i in range(target_len):
        if result[i] != 0.0:
            continue
        # Find nearest lower and higher known indices
        lower_idx = None
        higher_idx = None
        for j in range(i - 1, -1, -1):
            if result[j] != 0.0:
                lower_idx = j
                break
        for j in range(i + 1, target_len):
            if result[j] != 0.0:
                higher_idx = j
                break
        if lower_idx is not None and higher_idx is not None:
            frac = (i - lower_idx) / (higher_idx - lower_idx)
            result[i] = round(result[lower_idx] + frac * (result[higher_idx] - result[lower_idx]), 1)
        elif lower_idx is not None:
            result[i] = result[lower_idx]
        elif higher_idx is not None:
            result[i] = result[higher_idx]

    return result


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


def calculate_gain_loss(elevations: List[float]) -> Tuple[float, float]:
    """Calculate total elevation gain and loss from a list of elevations."""
    gain = 0.0
    loss = 0.0
    for i in range(1, len(elevations)):
        delta = elevations[i] - elevations[i - 1]
        if delta > 0:
            gain += delta
        else:
            loss += abs(delta)
    return round(gain, 1), round(loss, 1)
