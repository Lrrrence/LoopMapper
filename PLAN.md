# LoopMapper — Build Plan

## Overview
A web application that generates walking loop routes of a configurable length from any point on an OpenStreetMap-based map. The route out and the route back must never share the same path (true loops, not out-and-back).

## Architecture

| Layer | Technology |
|---|---|
| Routing Engine | Valhalla (Docker) |
| Backend | Python 3.14 + FastAPI |
| Frontend | Vanilla JS + Leaflet |
| Containerisation | Docker Compose |

## Project Structure

```
LoopMapper/
├── docker-compose.yml
├── PLAN.md                    # This file
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── __init__.py
│       ├── main.py             # FastAPI app & endpoints
│       ├── models.py           # Pydantic request/response models
│       ├── config.py           # Settings & Valhalla profile presets
│       ├── valhalla_client.py  # Async HTTP client for Valhalla
│       ├── loop_generator.py   # Candidate generation & scoring
│       ├── overlap.py          # Geometric overlap detection
│       └── gpx_exporter.py     # GeoJSON -> GPX converter
├── frontend/
│   ├── index.html
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── app.js              # Entry point & event wiring
│       ├── map.js              # Leaflet map, markers, click handlers
│       └── api.js              # fetch() wrappers for backend
└── valhalla/
    ├── data/                   # OSM .pbf extract
    └── tiles/                  # Built Valhalla tiles (persisted volume)
```

## Algorithm (Option C — Scored Loop Generation)

### Candidate Generation
Given start point S, target distance T, tolerance d:
1. Generate K turnaround candidates M_i at bearing i * (360/K), distance r ~= T/4.
2. Add random jitter (+/-20% distance, +/-15 degrees angle).
3. Also generate polygon candidates with 2 intermediate waypoints for variety.

### Routing
For each candidate M:
- Out leg: Valhalla /route S -> M (pedestrian costing)
- Back legs: Valhalla /route M -> S, requesting alternates (alternates=2)

Valhalla costing:
- use_roads: 0.1 if avoid_roads checked, else 0.5
- track_factor: 0.2 if prefer_trails checked, else 0.5

### Overlap Detection
- Convert out and back legs to shapely LineStrings.
- Buffer each by B metres (default 15m, configurable).
- Compute intersection length.
- overlap_percent = intersected_length / min(out_length, back_length)
- Discard if overlap_percent > overlap_threshold (default 10%, configurable).

### Scoring (0-1 scale, weighted)

| Metric | Weight | Calculation |
|---|---|---|
| Distance accuracy | 0.35 | 1 - min(1, |actual - target| / tolerance) |
| Loop purity | 0.30 | 1 - overlap_percent (0 if > threshold) |
| Terrain quality | 0.20 | Fraction on highway=path/footway/track from trace attributes |
| Shape factor | 0.15 | actual_km / (2 * max_distance_from_S) |

Return top 3 candidates with score breakdown.

### Elevation
- Valhalla returns elevation along route points.
- Backend calculates total ascent / descent per candidate.

### Retry / Fallback
If fewer than N valid candidates found:
1. Increase tolerance by 50%
2. Increase search radius by 25%
3. Relax overlap threshold by 5%
4. Retry (max 2 retries)

## API Endpoints

### POST /generate-loop
Request:
```json
{
  "lat": 51.5074,
  "lon": -0.1278,
  "target_km": 10.0,
  "tolerance_km": 1.5,
  "avoid_roads": true,
  "prefer_trails": true,
  "overlap_threshold": 0.10,
  "overlap_buffer_m": 15
}
```

Response:
```json
{
  "candidates": [
    {
      "id": "uuid",
      "distance_km": 10.2,
      "duration_min": 124,
      "elevation_gain_m": 120,
      "elevation_loss_m": 118,
      "overlap_percent": 0.02,
      "score": 0.94,
      "score_breakdown": { "distance": 0.90, "loop": 0.98, "terrain": 0.95, "shape": 0.92 },
      "geometry": { "type": "LineString", "coordinates": [...] }
    }
  ]
}
```

### POST /export-gpx
Request: geometry + metadata
Response: text/xml GPX file with Content-Disposition attachment

## Frontend Design

- Full-screen Leaflet map (CartoDB Voyager tiles)
- Top-right floating panel:
  - Text input: "Start from postcode or place" (saved for later phase)
  - "Click anywhere on the map to set start"
  - Slider: Target distance (1-50 km)
  - Slider: Tolerance (+/-0.5-5 km)
  - Checkbox: Avoid major roads
  - Checkbox: Prefer trails/paths
  - Slider: Max overlap allowed (%)
  - Button: "Generate Loop"
- Left sidebar (slides out when results arrive):
  - List of 1-3 candidate route cards
  - Each card: distance, duration, elevation +/-, score, overlap %
  - Hover highlights route on map in yellow
  - Click locks selection, reveals Download GPX button
- Map interactions:
  - Click drops green start marker
  - All candidates drawn as semi-transparent polylines
  - Selected route opaque and thick
  - Different colours per candidate (blue, green, purple)

## Docker Compose Services

### valhalla
- Image: ghcr.io/valhalla/valhalla:latest
- Volumes: ./valhalla/data -> /data, ./valhalla/tiles -> /custom_files
- Port: 8002:8002
- First run builds tiles from .pbf (30-60 min, cached)

### backend
- Build: ./backend
- Port: 8000:8000
- Environment: VALHALLA_URL=http://valhalla:8002
- Depends on: valhalla

## Build Phases

| Phase | Task | Deliverable |
|---|---|---|
| 1 | Docker Compose skeleton + Valhalla container setup | docker compose up runs Valhalla |
| 2 | Backend scaffolding (FastAPI, models, Valhalla client) | POST /generate-loop returns dummy route |
| 3 | Core algorithm (candidates, overlap, scoring) | Backend generates real scored loops |
| 4 | GPX exporter | POST /export-gpx works |
| 5 | Frontend scaffolding (Leaflet map, click handler, UI panel) | Map loads, click sets marker, calls backend |
| 6 | Frontend results display (draw routes, sidebar cards, hover/select) | All candidates visible, selectable |
| 7 | Polish (retries, loading states, error messages, responsive layout) | Stable local MVP |

## Data
- UK extract: great-britain-latest.osm.pbf from Geofabrik (~1.5 GB)
- Future: planet file for global coverage (~70 GB)

## Decisions Log
- Valhalla image: official ghcr.io/valhalla/valhalla:latest
- Frontend serving: FastAPI backend also serves static frontend files (simple, one port)
- Postcode lookup: saved for later phase
- Overlap default: 10%
