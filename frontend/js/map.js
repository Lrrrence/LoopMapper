/* Leaflet map, markers, and route layers */

const COLOURS = ["#2980b9", "#27ae60", "#8e44ad", "#e67e22", "#c0392b", "#16a085", "#d35400", "#2c3e50", "#f39c12", "#8e44ad"];

const TILE_LAYERS = {
    osm: {
        url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        subdomains: "abc",
    },
    carto: {
        url: "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: "abcd",
    },
    hot: {
        url: "https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, Tiles style by <a href="https://www.hotosm.org/">Humanitarian OpenStreetMap Team</a> hosted by <a href="https://openstreetmap.fr/">OpenStreetMap France</a>',
        subdomains: "abc",
    },
    cyclosm: {
        url: "https://{s}.tile-cyclosm.openstreetmap.fr/cyclosm/{z}/{x}/{y}.png",
        attribution: '<a href="https://github.com/cyclosm/cyclosm-cartocss-style/releases" title="CyclOSM - Open Bicycle render">CyclOSM</a> | Map data: &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        subdomains: "abc",
    },
    topo: {
        url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
        attribution: 'Tiles &copy; <a href="https://www.esri.com/">Esri</a>',
        subdomains: "",
    },
    topplus: {
        url: "https://sgx.geodatenzentrum.de/wmts_topplus_open/tile/1.0.0/web/default/WEBMERCATOR/{z}/{y}/{x}.png",
        attribution: '&copy; <a href="https://www.bkg.bund.de/">Bundesamt f&uuml;r Kartographie</a>',
        subdomains: "",
    },
};

let map, startMarker, routeLayers = [], debugLayers = [], currentTileLayer = null;

function initMap() {
    map = L.map("map").setView([54.5, -3.5], 6);
    setTileLayer("carto");
    return map;
}

function setTileLayer(key) {
    const cfg = TILE_LAYERS[key];
    if (!cfg) return;
    if (currentTileLayer) {
        map.removeLayer(currentTileLayer);
    }
    currentTileLayer = L.tileLayer(cfg.url, {
        attribution: cfg.attribution,
        subdomains: cfg.subdomains,
        maxZoom: 19,
    }).addTo(map);
}

function setStartMarker(lat, lon) {
    if (startMarker) map.removeLayer(startMarker);
    startMarker = L.marker([lat, lon], {
        icon: L.divIcon({
            className: "start-marker",
            html: "<div style='background:#27ae60;width:16px;height:16px;border-radius:50%;border:3px solid white;box-shadow:0 2px 6px rgba(0,0,0,0.3);'></div>",
            iconSize: [16, 16], iconAnchor: [8, 8],
        }),
    }).addTo(map);
    map.setView([lat, lon], 14);
}

function clearRoutes() {
    routeLayers.forEach(layer => map.removeLayer(layer));
    routeLayers = [];
}

function clearDebug() {
    debugLayers.forEach(layer => map.removeLayer(layer));
    debugLayers = [];
}

function drawRoute(geometry, colour, opacity, weight) {
    const coords = geometry.coordinates.map(c => [c[1], c[0]]);
    const layer = L.polyline(coords, { color: colour, weight, opacity, lineJoin: "round" }).addTo(map);
    routeLayers.push(layer);
    return layer;
}

function drawSegmentedRoute(segments, opacity, weight) {
    const layers = [];
    segments.forEach((seg, i) => {
        const coords = seg.coordinates.map(c => [c[1], c[0]]);
        // Overlap: append the first point of the next segment so lines cross and cover gaps
        if (i < segments.length - 1 && segments[i + 1].coordinates.length > 0) {
            const next = segments[i + 1].coordinates[0];
            coords.push([next[1], next[0]]);
        }
        const layer = L.polyline(coords, {
            color: seg.colour,
            weight: weight,
            opacity: opacity,
            lineJoin: "round",
            lineCap: "butt",
        }).addTo(map);
        layers.push(layer);
        routeLayers.push(layer);
    });
    return layers;
}

function drawWaypoint(lat, lon, label) {
    const marker = L.circleMarker([lat, lon], {
        radius: 6, color: "#e74c3c", fillColor: "#e74c3c", fillOpacity: 0.8,
    }).addTo(map);
    marker.bindTooltip(label, { permanent: false, direction: "top" });
    debugLayers.push(marker);
    return marker;
}

function drawDistanceCircles(lat, lon, targetKm, toleranceKm) {
    const targetCircle = L.circle([lat, lon], {
        radius: targetKm * 1000,
        color: "#3498db", weight: 2, fillColor: "#3498db", fillOpacity: 0.05,
    }).addTo(map);
    debugLayers.push(targetCircle);

    const innerCircle = L.circle([lat, lon], {
        radius: (targetKm - toleranceKm) * 1000,
        color: "#3498db", weight: 1, dashArray: "5, 5", fill: false,
    }).addTo(map);
    debugLayers.push(innerCircle);

    const outerCircle = L.circle([lat, lon], {
        radius: (targetKm + toleranceKm) * 1000,
        color: "#3498db", weight: 1, dashArray: "5, 5", fill: false,
    }).addTo(map);
    debugLayers.push(outerCircle);
}

function highlightRoute(index) {
    routeLayers.forEach((layer, i) => {
        if (i === index) {
            layer.setStyle({ opacity: 1.0, weight: 6 });
            layer.bringToFront();
        } else {
            layer.setStyle({ opacity: 0.15, weight: 3 });
        }
    });
}

function resetRouteStyles() {
    routeLayers.forEach(layer => layer.setStyle({ opacity: 0.7, weight: 4 }));
}

function setSelectedRouteOpacity(selectedIndex, totalRoutes) {
    let layerIdx = 0;
    for (let r = 0; r < totalRoutes; r++) {
        const numSegs = (routeSegmentCounts[r] || 1);
        for (let s = 0; s < numSegs; s++) {
            const layer = routeLayers[layerIdx];
            if (layer) {
                if (r === selectedIndex) {
                    layer.setStyle({ opacity: 1.0, weight: 5 });
                    layer.bringToFront();
                } else {
                    layer.setStyle({ opacity: 0.15, weight: 2 });
                }
            }
            layerIdx++;
        }
    }
}

function fitToRoutes() {
    if (routeLayers.length > 0) {
        const group = new L.featureGroup(routeLayers);
        map.fitBounds(group.getBounds().pad(0.1));
    }
}

function fitToDebug() {
    if (debugLayers.length > 0) {
        const group = new L.featureGroup(debugLayers);
        map.fitBounds(group.getBounds().pad(0.1));
    }
}

