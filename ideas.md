Option 1: Lightweight Client-Side (No Backend)
Stack: Vanilla JS / React + Leaflet + Overpass API + Turf.js

How it works:

User clicks a point on the map.
Query the Overpass API for all walkable ways (highway=footway, path, track, etc.) within a bounding box scaled to the desired distance.
Build a local graph in the browser from the OSM ways.
Use a heuristic (e.g., #3 random walk or #1 synthetic waypoints + Turf.js distance checks) to stitch together a loop.
Pros:

Zero hosting cost (can deploy on GitHub Pages / Netlify).
No data to download or maintain.
Very fast to prototype.
Cons:

Overpass API has rate limits and can be slow for large queries.
Building and traversing a graph in the browser is memory-intensive and brittle.
Hard to guarantee a valid loop; you might hit dead ends or fail to find a route.
Configuration ("no roads") requires manual OSM tag filtering rather than a proper routing profile.
Best for: A weekend hack / proof-of-concept.

Option 2: Containerised Routing Engine (Recommended)
Stack: Docker + Valhalla (or OSRM) + Python FastAPI backend + React/Vanilla frontend + Leaflet

How it works:

Self-host a Valhalla instance with a regional OSM extract (e.g., Geofabrik).
User clicks → Frontend sends lat/lon, target distance (e.g., 10km), and preferences (e.g., use_roads=0.1, use_trails=1.0).
Backend runs the Waypoint Heuristic:
Generate 3–5 waypoints in a rough ellipse around the start point (perimeter ≈ 10km).
Call the local Valhalla /route API for Start → WP1 → WP2 → ... → Start.
Check total distance. If it's too short/long, adjust waypoints and retry (2–3 iterations).
Return the polyline to the frontend.
Pros:

Fast and reliable routing. Valhalla handles the graph, turn restrictions, and elevation.
Rich configuration. Valhalla's pedestrian costing model natively supports use_roads, alley_factor, track_factor, etc.
Scales well to longer distances (20km, 30km+).
Decoupled backend means you can swap heuristics easily later.
Cons:

Requires hosting a backend and a Valhalla container (needs ~2–8GB RAM depending on region size).
Initial OSM data download and Valhalla tile building takes time.
Best for: A solid, scalable application that actually works well.
