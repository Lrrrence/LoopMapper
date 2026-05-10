"""Async HTTP client for communicating with Valhalla."""

import httpx
from typing import List, Dict, Any, Optional

from app.config import VALHALLA_URL


class ValhallaClient:
    """Client for the local Valhalla routing service."""

    def __init__(self, base_url: str = VALHALLA_URL) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = httpx.AsyncClient(timeout=30.0)

    async def route(
        self,
        waypoints: List[List[float]],
        costing: str = "pedestrian",
        costing_options: Optional[Dict[str, Any]] = None,
        alternates: int = 0,
    ) -> List[Dict[str, Any]]:
        """Request route(s) between waypoints.

        Returns a list of route dicts. When alternates > 0, multiple routes
        may be returned for the same waypoints.
        """
        locations = [{"lat": wp[0], "lon": wp[1]} for wp in waypoints]
        payload: Dict[str, Any] = {
            "locations": locations,
            "costing": costing,
            "alternates": alternates,
            "directions_options": {"units": "kilometers"},
        }
        if costing_options:
            payload["costing_options"] = costing_options

        resp = await self.client.post(f"{self.base_url}/route", json=payload)
        resp.raise_for_status()
        data = resp.json()

        routes = []
        trip = data.get("trip", {})
        # Primary route
        if "legs" in trip and trip.get("status") == 0:
            routes.append(trip)
        # Alternate routes
        for alt in data.get("alternates", []):
            alt_trip = alt.get("trip", {})
            if alt_trip.get("status") == 0:
                routes.append(alt_trip)
        return routes

    async def trace_attributes(
        self,
        shape: List[Dict[str, float]],
        costing: str = "pedestrian",
        costing_options: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Map-match a shape and return edge attributes (surface, road class, elevation)."""
        payload: Dict[str, Any] = {
            "shape": shape,
            "costing": costing,
            "shape_match": "map_snap",
            "trace_options": {"search_radius": 50},
        }
        if costing_options:
            payload["costing_options"] = costing_options
        resp = await self.client.post(f"{self.base_url}/trace_attributes", json=payload)
        resp.raise_for_status()
        return resp.json()

    async def health(self) -> bool:
        """Check if Valhalla is reachable by requesting a trivial route."""
        try:
            resp = await self.client.get(f"{self.base_url}/status")
            return resp.status_code == 200
        except Exception:
            return False

    async def close(self) -> None:
        await self.client.aclose()
