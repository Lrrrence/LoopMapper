/* Leaflet map, markers, and route layers */

const COLOURS = ["#2980b9", "#27ae60", "#8e44ad", "#e67e22", "#c0392b", "#16a085", "#d35400", "#2c3e50", "#f39c12", "#8e44ad"];
const OUT_COLOUR = "#e67e22";
const BACK_COLOUR = "#9b59b6";

let map, startMarker, routeLayers = [], debugLayers = [];

function initMap() {
    map = L.map("map").setView([54.5, -3.5], 6);
    L.tileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: "abcd",
        maxZoom: 19,
    }).addTo(map);
    return map;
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

function drawRoute(geometry, colour, opacity = 0.6, weight = 4) {
    const coords = geometry.coordinates.map(c => [c[1], c[0]]);
    const layer = L.polyline(coords, { color: colour, weight, opacity, lineJoin: "round" }).addTo(map);
    routeLayers.push(layer);
    return layer;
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

function drawLeg(geometry, colour, opacity = 0.4, weight = 3) {
    const coords = geometry.coordinates.map(c => [c[1], c[0]]);
    const layer = L.polyline(coords, { color: colour, weight, opacity, lineJoin: "round", dashArray: "4, 6" }).addTo(map);
    debugLayers.push(layer);
    return layer;
}

function highlightRoute(index) {
    routeLayers.forEach((layer, i) => {
        if (i === index) {
            layer.setStyle({ opacity: 1.0, weight: 6 });
            layer.bringToFront();
        } else {
            layer.setStyle({ opacity: 0.3, weight: 3 });
        }
    });
}

function resetRouteStyles() {
    routeLayers.forEach(layer => layer.setStyle({ opacity: 0.6, weight: 4 }));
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
