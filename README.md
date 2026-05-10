# LoopMapper

Generate walking loop routes of a configurable length from any point on an OpenStreetMap-based map. The route out and the route back never share the same path.

## Quick Start

### 1. Download OSM Data

Download the UK extract from Geofabrik and place it in `valhalla/data/`:

```bash
# Linux / macOS
curl -L -o valhalla/data/great-britain-latest.osm.pbf https://download.geofabrik.de/europe/great-britain-latest.osm.pbf

# Windows (PowerShell)
Invoke-WebRequest -Uri "https://download.geofabrik.de/europe/great-britain-latest.osm.pbf" -OutFile "valhalla/data/great-britain-latest.osm.pbf"
```

The file is approximately 1.5 GB.

### 2. Start the Services

```bash
docker compose up --build
```

On the **first run**, Valhalla will convert the OSM data into routing tiles. This takes **30–60 minutes** depending on your hardware, but it is a one-off operation. The tiles are cached in `valhalla/tiles/` so subsequent starts are instant.

### 3. Open the App

Once both services are running, open your browser at:

```
http://localhost:8000
```

## How to Use

1. **Set your start point** by clicking anywhere on the map.
2. Adjust the controls in the top-right panel:
   - **Target distance**: how long you want the loop to be (1–50 km).
   - **Tolerance**: how far off the target distance is acceptable.
   - **Avoid major roads**: keeps routing away from busy roads.
   - **Prefer trails & paths**: biases routing toward footpaths and tracks.
   - **Max overlap**: how much of the outbound and return paths are allowed to share (default 10%).
3. Click **Generate Loop**.
4. Up to three candidate routes appear in the left sidebar.
   - Hover a card to highlight that route on the map.
   - Click a card to select it and reveal the **Download GPX** button.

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
├── PLAN.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── models.py
│       ├── config.py
│       ├── valhalla_client.py
│       ├── loop_generator.py
│       ├── overlap.py
│       └── gpx_exporter.py
├── frontend/
│   ├── index.html
│   ├── css/style.css
│   └── js/
│       ├── app.js
│       ├── map.js
│       └── api.js
└── valhalla/
    ├── data/           # OSM .pbf extract
    ├── tiles/          # Built Valhalla tiles (cached)
    └── valhalla.json   # Valhalla configuration
```

## Troubleshooting

### Valhalla tile build fails or hangs
- Ensure Docker has at least **6 GB of RAM** allocated (WSL2 settings on Windows).
- Check that the `.osm.pbf` file is not corrupted by verifying its size.

### No routes found
- Try increasing the **tolerance** or **max overlap** sliders.
- In very rural areas with sparse paths, there may not be enough walkable ways to form a loop.

### Backend cannot connect to Valhalla
- Ensure the `valhalla` container has finished starting before the backend sends requests.
- The backend will auto-retry on startup; check logs with `docker compose logs -f backend`.

## Future Improvements

- Postcode / place name search for setting the start point.
- Real terrain-quality scoring via Valhalla `trace_attributes`.
- Elevation profiles and hill-avoidance options.
- Global coverage via regional tile sharding.
