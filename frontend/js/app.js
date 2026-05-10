/* Application entry point and event wiring */

let startLat = null;
let startLon = null;
let currentCandidates = [];
let selectedIndex = -1;
let valhallaReady = false;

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
const debugModeInput = document.getElementById("debug-mode");
const generateBtn = document.getElementById("generate-btn");
const loadingDiv = document.getElementById("loading");
const errorDiv = document.getElementById("error-msg");
const sidebar = document.getElementById("sidebar");
const routeList = document.getElementById("route-list");
const debugPanel = document.getElementById("debug-panel");
const debugSummary = document.getElementById("debug-summary");
const debugList = document.getElementById("debug-list");

// Initialise
initMap();
pollValhallaHealth();

// Slider value updates
targetInput.addEventListener("input", () => targetVal.textContent = targetInput.value);
toleranceInput.addEventListener("input", () => toleranceVal.textContent = toleranceInput.value);
overlapInput.addEventListener("input", () => overlapVal.textContent = overlapInput.value);
numRoutesInput.addEventListener("input", () => numRoutesVal.textContent = numRoutesInput.value);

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
    };

    try {
        // If debug mode is on, fetch diagnostics first
        if (debugModeInput.checked) {
            try {
                const diag = await fetchDiagnostics(params);
                renderDiagnostics(diag);
                debugPanel.classList.remove("hidden");
                drawDistanceCircles(startLat, startLon, params.target_km, params.tolerance_km);
                diag.candidates.forEach((c, i) => {
                    drawWaypoint(c.waypoint_lat, c.waypoint_lon, `WP ${i + 1}`);
                });
            } catch (diagErr) {
                console.error("Diagnostics failed:", diagErr);
                showError("Debug mode failed: " + diagErr.message);
            }
        }

        const data = await generateLoop(params);
        currentCandidates = data.candidates || [];
        if (currentCandidates.length === 0) {
            showError("No valid loops found. Try increasing tolerance or overlap allowance.");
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
        const title = `Candidate ${i + 1}: ${c.waypoint_lat.toFixed(4)}, ${c.waypoint_lon.toFixed(4)}`;
        const status = c.rejected
            ? `<div class="debug-candidate-reason">${c.rejection_reason || "Unknown reason"}</div>`
            : `<div class="debug-candidate-accepted">Accepted! ${c.total_distance_km} km, overlap ${(c.overlap_percent * 100).toFixed(1)}%</div>`;
        const attempts = (c.attempts || []).map(a =>
            `<div style="font-size:0.7rem;color:#666;margin-left:8px;">${a.leg}: ${a.success ? "OK" : "FAIL"} ${a.distance_km ? a.distance_km + "km" : ""} ${a.error || ""}</div>`
        ).join("");
        div.innerHTML = `<div class="debug-candidate-title">${title}</div>${status}${attempts}`;
        debugList.appendChild(div);
    });
}

function renderCandidates(candidates) {
    routeList.innerHTML = "";
    candidates.forEach((cand, i) => {
        const colour = COLOURS[i % COLOURS.length];
        drawRoute(cand.geometry, colour, 0.6, 4);

        const card = document.createElement("div");
        card.className = "route-card";
        card.dataset.index = i;

        const title = `Route ${i + 1}`;
        const stats = `${cand.distance_km} km &middot; ${cand.duration_min} min<br>&uarr; ${cand.elevation_gain_m} m &middot; &darr; ${cand.elevation_loss_m} m`;
        const overlapText = cand.overlap_percent > 0
            ? `Overlap: ${(cand.overlap_percent * 100).toFixed(1)}%`
            : "No overlap";

        card.innerHTML = `
            <div class="route-header">
                <span class="route-title">${title}</span>
                <span class="route-score">Score: ${cand.score}</span>
            </div>
            <div class="route-stats">${stats}</div>
            <div class="route-overlap">${overlapText}</div>
        `;

        card.addEventListener("mouseenter", () => highlightRoute(i));
        card.addEventListener("mouseleave", () => {
            if (selectedIndex !== i) resetRouteStyles();
            else highlightRoute(selectedIndex);
        });
        card.addEventListener("click", () => selectCandidate(i));
        routeList.appendChild(card);
    });

    fitToRoutes();
}

function selectCandidate(index) {
    selectedIndex = index;
    highlightRoute(index);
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
