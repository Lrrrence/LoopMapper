/* Backend API wrappers */

const API_BASE = window.location.origin;

async function checkHealth() {
    const resp = await fetch(`${API_BASE}/health`, { method: "GET" });
    return resp.ok;
}

async function generateLoop(params) {
    const resp = await fetch(`${API_BASE}/generate-loop`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(params),
    });
    if (!resp.ok) {
        let err = await resp.text();
        try { const json = JSON.parse(err); err = json.detail || err; } catch {}
        throw new Error(err || `HTTP ${resp.status}`);
    }
    return resp.json();
}

async function fetchDiagnostics(params) {
    const resp = await fetch(`${API_BASE}/diagnostics`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(params),
    });
    if (!resp.ok) {
        let err = await resp.text();
        try { const json = JSON.parse(err); err = json.detail || err; } catch {}
        throw new Error(err || `HTTP ${resp.status}`);
    }
    return resp.json();
}

async function exportGpx(geometry, metadata) {
    const resp = await fetch(`${API_BASE}/export-gpx`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ geometry, metadata }),
    });
    if (!resp.ok) {
        const err = await resp.text();
        throw new Error(err || `HTTP ${resp.status}`);
    }
    const blob = await resp.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${metadata.name.replace(/\s+/g, "-")}.gpx`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
}
