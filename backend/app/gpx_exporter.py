"""GeoJSON to GPX exporter."""

from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom.minidom import parseString
from typing import Dict, Any, Optional
from datetime import datetime, timezone


def export_gpx(geometry: Dict[str, Any], metadata: Optional[Dict[str, Any]] = None) -> str:
    """Convert a GeoJSON LineString to a GPX 1.1 document.

    Args:
        geometry: GeoJSON geometry dict with type "LineString" and coordinates.
        metadata: Optional dict with keys like "name", "distance_km", etc.

    Returns:
        GPX XML string.
    """
    coords = geometry.get("coordinates", [])
    meta = metadata or {}
    name = meta.get("name", "LoopMapper Route")
    desc = meta.get("description", f"Generated loop route — {meta.get('distance_km', '?')} km")

    gpx = Element("gpx", {
        "version": "1.1",
        "creator": "LoopMapper",
        "xmlns": "http://www.topografix.com/GPX/1/1",
        "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
        "xsi:schemaLocation": "http://www.topografix.com/GPX/1/1 http://www.topografix.com/GPX/1/1/gpx.xsd",
    })

    trk = SubElement(gpx, "trk")
    SubElement(trk, "name").text = name
    SubElement(trk, "desc").text = desc
    SubElement(trk, "type").text = "walking"

    trkseg = SubElement(trk, "trkseg")
    for lon, lat, *rest in coords:
        trkpt = SubElement(trkseg, "trkpt", {"lat": str(lat), "lon": str(lon)})
        if rest:
            ele = rest[0]
            SubElement(trkpt, "ele").text = str(ele)
        SubElement(trkpt, "time").text = datetime.now(timezone.utc).isoformat()

    rough_string = tostring(gpx, encoding="unicode")
    reparsed = parseString(rough_string)
    return reparsed.toprettyxml(indent="  ")
