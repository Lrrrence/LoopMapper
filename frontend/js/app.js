/* Application entry point and event wiring */

let startLat = null;
let startLon = null;
let currentCandidates = [];
let selectedIndex = -1;
let valhallaReady = false;
let routeSegmentCounts = []; // tracks how many leaflet layers each candidate has

// UI refs
const targetInput = document.getElementById("target-distance");
const targetVal = document.getElementById("target-val");
const toleranceInput = document.getElementById("tolerance");
const toleranceVal = document.getElementById("tolerance-val");
const avoidRoadsInput = document.getElementById("avoid-roads");
const preferTrailsInput = document.getElementById("prefer-trails");
const overlapInput = document.getElementById("overlap-threshold");
const overlapVal = document.getElementById("overlap-val");
const numRoutesInput = document.getElementById("num-routes");
const numRoutesVal = document.getElementById("num-routes-val");
const numCandidatesInput = document.getElementById("num-candidates");
const numCandidatesVal = document.getElementById("num-candidates-val");
const maxRetriesInput = document.getElementById("max-retries");
const maxRetriesVal = document.getElementById("max-retries-val");
const waypointRadiusInput = document.getElementById("waypoint-radius");
const waypointRadiusVal = document.getElementById("waypoint-radius-val");
const waypointRadiusKm = document.getElementById("waypoint-radius-km");
const mapLayerInput = document.getElementById("map-layer");
const debugModeInput = document.getElementById("debug-mode");
const generateBtn = document.getElementById("generate-btn");
const loadingDiv = document.getElementById("loading");
const errorDiv = document.getElementById("error-msg");
const sidebar = document.getElementById("sidebar");
const routeList = document.getElementById("route-list");
const debugPanel = document.getElementById("debug-panel");
const debugSummary = document.getElementById("debug-summary");
const debugList = document.getElementById("debug-list");
const debugToggle = document.getElementById("debug-toggle");
const debugHeader = document.getElementById("debug-header");

// Initialise
initMap();
pollValhallaHealth();

// Slider value updates
targetInput.addEventListener("input", () => targetVal.textContent = targetInput.value);
toleranceInput.addEventListener("input", () => toleranceVal.textContent = toleranceInput.value);
overlapInput.addEventListener("input", () => overlapVal.textContent = overlapInput.value);
numRoutesInput.addEventListener("input", () => numRoutesVal.textContent = numRoutesInput.value);
numCandidatesInput.addEventListener("input", () => numCandidatesVal.textContent = numCandidatesInput.value);
maxRetriesInput.addEventListener("input", () => maxRetriesVal.textContent = maxRetriesInput.value);
waypointRadiusInput.addEventListener("input", updateWaypointRadiusLabel);
targetInput.addEventListener("input", updateWaypointRadiusLabel);

// Map layer switcher
mapLayerInput.addEventListener("change", () => setTileLayer(mapLayerInput.value));

// Debug panel toggle
debugToggle.addEventListener("click", () => {
    debugPanel.classList.toggle("collapsed");
    debugToggle.textContent = debugPanel.classList.contains("collapsed") ? "+" : "−";
});
debugHeader.addEventListener("click", () => debugToggle.click());

// Map click -> set start
map.on("click", function (e) {
    startLat = e.latlng.lat;
    startLon = e.latlng.lng;
    setStartMarker(startLat, startLon);
    if (valhallaReady) generateBtn.disabled = false;
    hideError();
});

// Poll Valhalla readiness every 5 seconds
async function pollValhallaHealth() {
    try {
        valhallaReady = await checkHealth();
        if (valhallaReady) {
            loadingDiv.textContent = "";
            loadingDiv.classList.add("hidden");
            if (startLat !== null) generateBtn.disabled = false;
        } else {
            loadingDiv.textContent = "Routing engine is still initialising...";
            loadingDiv.classList.remove("hidden");
            generateBtn.disabled = true;
            setTimeout(pollValhallaHealth, 5000);
        }
    } catch {
        loadingDiv.textContent = "Routing engine is still initialising...";
        loadingDiv.classList.remove("hidden");
        generateBtn.disabled = true;
        setTimeout(pollValhallaHealth, 5000);
    }
}

// Generate button
generateBtn.addEventListener("click", async () => {
    if (startLat === null || startLon === null) return;
    hideError();
    showLoading(true);
    clearRoutes();
    clearDebug();
    sidebar.classList.add("hidden");
    routeList.innerHTML = "";
    debugPanel.classList.add("hidden");
    debugList.innerHTML = "";
    currentCandidates = [];
    selectedIndex = -1;
    routeSegmentCounts = [];

    const params = {
        lat: startLat,
        lon: startLon,
        target_km: parseFloat(targetInput.value),
        tolerance_km: parseFloat(toleranceInput.value),
        avoid_roads: avoidRoadsInput.checked,
        prefer_trails: preferTrailsInput.checked,
        overlap_threshold: parseInt(overlapInput.value) / 100,
        overlap_buffer_m: 15,
        max_results: parseInt(numRoutesInput.value),
        num_candidates: parseInt(numCandidatesInput.value),
        max_retries: parseInt(maxRetriesInput.value),
        waypoint_radius_factor: parseFloat(waypointRadiusInput.value),
    };

    try {
        if (debugModeInput.checked) {
            try {
                const diag = await fetchDiagnostics(params);
                renderDiagnostics(diag);
                debugPanel.classList.remove("hidden");
                debugPanel.classList.remove("collapsed");
                debugToggle.textContent = "−";
                diag.candidates.forEach((c, i) => {
                    const distKm = (map.distance([startLat, startLon], [c.waypoint_lat, c.waypoint_lon]) / 1000).toFixed(2);
                    drawWaypoint(c.waypoint_lat, c.waypoint_lon, `WP ${i + 1} · ${distKm} km`);
                });
            } catch (diagErr) {
                console.error("Diagnostics failed:", diagErr);
                showError("Debug mode failed: " + diagErr.message);
            }
        }

        const data = await generateLoop(params);
        currentCandidates = data.candidates || [];
        if (currentCandidates.length === 0) {
            let msg = "No valid loops found. Try increasing tolerance or overlap allowance.";
            if (avoidRoadsInput.checked) {
                msg += " You may also need to uncheck 'Avoid major roads' if the area has limited footpaths.";
            }
            showError(msg);
        } else {
            renderCandidates(currentCandidates);
            sidebar.classList.remove("hidden");
        }
    } catch (err) {
        showError(err.message || "Failed to generate loops.");
    } finally {
        showLoading(false);
    }
});

function renderDiagnostics(diag) {
    debugSummary.textContent = diag.summary;
    debugList.innerHTML = "";
    if (!diag.candidates || diag.candidates.length === 0) {
        debugList.innerHTML = "<div style='color:#999;padding:8px;'>No candidates generated.</div>";
        return;
    }
    diag.candidates.forEach((c, i) => {
        const div = document.createElement("div");
        div.className = "debug-candidate" + (c.rejected ? "" : " accepted");
        const distKm = (map.distance([startLat, startLon], [c.waypoint_lat, c.waypoint_lon]) / 1000).toFixed(2);
        const title = `Candidate ${i + 1}: ${c.waypoint_lat.toFixed(4)}, ${c.waypoint_lon.toFixed(4)} (${distKm} km)`;
        const maxSl = c.max_straight_line_distance_km != null ? `, max straight-line ${c.max_straight_line_distance_km} km` : "";
        const status = c.rejected
            ? `<div class="debug-candidate-reason"><strong>REJECTED:</strong> ${c.rejection_reason || "Unknown reason"}${maxSl}</div>`
            : `<div class="debug-candidate-accepted"><strong>ACCEPTED</strong> — ${c.total_distance_km} km, overlap ${(c.overlap_percent * 100).toFixed(1)}%${maxSl}</div>`;
        const attempts = (c.attempts || []).map(a =>
            `<div style="font-size:0.7rem;color:#666;margin-left:8px;">${a.leg}: ${a.success ? "OK" : "FAIL"} ${a.distance_km ? a.distance_km + "km" : ""} ${a.error || ""}</div>`
        ).join("");
        div.innerHTML = `<div class="debug-candidate-title">${title}</div>${status}${attempts}`;
        debugList.appendChild(div);
    });
}

function renderCandidates(candidates) {
    routeList.innerHTML = "";
    routeSegmentCounts = [];

    candidates.forEach((cand, i) => {
        // Draw route: segmented if available, else single colour
        if (cand.segments && cand.segments.length > 0) {
            drawSegmentedRoute(cand.segments, 0.85, 4);
            routeSegmentCounts.push(cand.segments.length);
        } else {
            const colour = COLOURS[i % COLOURS.length];
            drawRoute(cand.geometry, colour, 0.7, 4);
            routeSegmentCounts.push(1);
        }

        const card = document.createElement("div");
        card.className = "route-card";
        card.dataset.index = i;

        const title = `Route ${i + 1}`;
        const straightLine = cand.max_straight_line_distance_km ? ` &middot; max straight-line ${cand.max_straight_line_distance_km} km` : "";
        const stats = `${cand.distance_km} km &middot; ${cand.duration_min} min &middot; &uarr; ${cand.elevation_gain_m} m &middot; &darr; ${cand.elevation_loss_m} m${straightLine}`;
        const overlapText = cand.overlap_percent > 0
            ? `Overlap: ${(cand.overlap_percent * 100).toFixed(1)}%`
            : "No overlap";

        // Surface breakdown
        let breakdownHtml = "";
        if (cand.surface_breakdown && Object.keys(cand.surface_breakdown).length > 0) {
            breakdownHtml = '<div class="route-breakdown">';
            Object.entries(cand.surface_breakdown).sort((a, b) => b[1].pct - a[1].pct).forEach(([type, info]) => {
                const label = getLabelForType(type);
                breakdownHtml += `<div class="breakdown-row"><span class="breakdown-dot" style="background:${getColourForType(type)}"></span><span class="breakdown-label">${label}</span><span class="breakdown-pct">${info.pct}%</span><span class="breakdown-km">${info.km} km</span></div>`;
            });
            breakdownHtml += "</div>";
        }

        // Elevation profile chart
        let chartHtml = "";
        if (cand.elevation_profile && cand.elevation_profile.length > 1) {
            chartHtml = `<div class="elevation-chart-container"><canvas id="elevation-chart-${i}" class="elevation-chart"></canvas></div>`;
        }

        card.innerHTML = `
            <div class="route-header">
                <span class="route-title">${title}</span>
                <span class="route-score">Score: ${cand.score}</span>
            </div>
            <div class="route-stats">${stats}</div>
            <div class="route-overlap">${overlapText}</div>
            ${breakdownHtml}
            ${chartHtml}
        `;

        card.addEventListener("mouseenter", () => highlightRouteSet(i, candidates.length));
        card.addEventListener("mouseleave", () => {
            if (selectedIndex !== i) resetRouteStylesForSet(candidates.length);
            else setSelectedRouteOpacity(selectedIndex, candidates.length);
        });
        card.addEventListener("click", () => selectCandidate(i));
        routeList.appendChild(card);
    });

    fitToRoutes();

    // Render elevation charts after DOM is built
    candidates.forEach((cand, i) => {
        if (cand.elevation_profile && cand.elevation_profile.length > 1) {
            renderElevationChart(`elevation-chart-${i}`, cand.elevation_profile);
        }
    });
}

function renderElevationChart(canvasId, profile) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    const labels = profile.map(p => p.distance_km.toFixed(1));
    const data = profile.map(p => p.elevation_m);

    new Chart(ctx, {
        type: "line",
        data: {
            labels: labels,
            datasets: [{
                label: "Elevation (m)",
                data: data,
                borderColor: "#27ae60",
                backgroundColor: "rgba(39, 174, 96, 0.1)",
                fill: true,
                pointRadius: 0,
                pointHoverRadius: 4,
                tension: 0.3,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        title: (items) => `Distance: ${items[0].label} km`,
                        label: (item) => `Elevation: ${item.raw} m`,
                    }
                }
            },
            scales: {
                x: {
                    display: true,
                    ticks: { font: { size: 9 }, maxTicksLimit: 6 },
                    grid: { display: false },
                },
                y: {
                    display: true,
                    ticks: { font: { size: 9 } },
                    grid: { color: "rgba(0,0,0,0.05)" },
                }
            },
            interaction: {
                mode: "index",
                intersect: false,
            },
        }
    });
}

function getColourForType(type) {
    const map = {
        footpath: "#27ae60",
        track: "#d35400",
        cycleway: "#2980b9",
        sidewalk: "#16a085",
        residential: "#95a5a6",
        unclassified: "#9b59b6",
        minor_road: "#f39c12",
        major_road: "#c0392b",
        motorway: "#8e44ad",
        other: "#34495e",
    };
    return map[type] || "#34495e";
}

function getLabelForType(type) {
    const map = {
        footpath: "Footpath / trail",
        track: "Track",
        cycleway: "Cycleway",
        sidewalk: "Sidewalk",
        residential: "Residential / quiet",
        unclassified: "Unclassified road",
        minor_road: "Minor road",
        major_road: "Major road",
        motorway: "Motorway",
        other: "Other",
    };
    return map[type] || type.replace(/_/g, " ");
}

function highlightRouteSet(index, totalRoutes) {
    let layerIdx = 0;
    for (let r = 0; r < totalRoutes; r++) {
        const numSegs = (routeSegmentCounts[r] || 1);
        for (let s = 0; s < numSegs; s++) {
            const layer = routeLayers[layerIdx];
            if (layer) {
                if (r === index) {
                    layer.setStyle({ opacity: 1.0, weight: 6 });
                    layer.bringToFront();
                } else {
                    layer.setStyle({ opacity: 0.2, weight: 3 });
                }
            }
            layerIdx++;
        }
    }
}

function resetRouteStylesForSet(totalRoutes) {
    let layerIdx = 0;
    for (let r = 0; r < totalRoutes; r++) {
        const numSegs = (routeSegmentCounts[r] || 1);
        for (let s = 0; s < numSegs; s++) {
            const layer = routeLayers[layerIdx];
            if (layer) layer.setStyle({ opacity: 0.7, weight: 4 });
            layerIdx++;
        }
    }
}

function selectCandidate(index) {
    selectedIndex = index;
    setSelectedRouteOpacity(selectedIndex, currentCandidates.length);
    document.querySelectorAll(".route-card").forEach((card, i) => {
        card.classList.toggle("selected", i === index);
    });

    const existingBtn = document.querySelector(".download-btn");
    if (existingBtn) existingBtn.remove();

    const cand = currentCandidates[index];
    const btn = document.createElement("button");
    btn.className = "download-btn";
    btn.textContent = "Download GPX";
    btn.addEventListener("click", async () => {
        try {
            await exportGpx(cand.geometry, { name: `Loop ${cand.distance_km}km`, distance_km: cand.distance_km });
        } catch (err) {
            showError("GPX export failed: " + err.message);
        }
    });

    routeList.children[index].appendChild(btn);
}

function updateWaypointRadiusLabel() {
    waypointRadiusVal.textContent = waypointRadiusInput.value;
    const targetKm = parseFloat(targetInput.value);
    const factor = parseFloat(waypointRadiusInput.value);
    waypointRadiusKm.textContent = (targetKm * factor).toFixed(1);
}

function showLoading(show) {
    loadingDiv.classList.toggle("hidden", !show);
    generateBtn.disabled = show || startLat === null;
}

function showError(msg) {
    errorDiv.textContent = msg;
    errorDiv.classList.remove("hidden");
}

function hideError() {
    errorDiv.classList.add("hidden");
    errorDiv.textContent = "";
}
