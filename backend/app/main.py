"""FastAPI application entrypoint."""

import os
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from fastapi.middleware.cors import CORSMiddleware

from app.models import GenerateLoopRequest, GenerateLoopResponse, ExportGpxRequest
from app.loop_generator import generate_loops, generate_loops_with_diagnostics
from app.diagnostics import LoopDiagnostics
from app.gpx_exporter import export_gpx
from app.valhalla_client import ValhallaClient

app = FastAPI(title="LoopMapper", version="0.1.0")

# CORS for local dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend static files
frontend_dir = Path(os.environ.get("FRONTEND_DIR", Path(__file__).resolve().parent.parent.parent / "frontend"))
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")


@app.get("/")
async def root() -> FileResponse:
    """Serve the main frontend page."""
    index_path = frontend_dir / "index.html"
    return FileResponse(str(index_path))


@app.get("/health")
async def health() -> dict:
    """Check backend and Valhalla readiness."""
    valhalla = ValhallaClient()
    try:
        ready = await valhalla.health()
    finally:
        await valhalla.close()
    if not ready:
        raise HTTPException(status_code=503, detail="Routing engine is still initialising.")
    return {"status": "ok", "valhalla": "ready"}


@app.post("/generate-loop", response_model=GenerateLoopResponse)
async def generate_loop_endpoint(request: GenerateLoopRequest) -> GenerateLoopResponse:
    """Generate walking loop candidates from a start point."""
    valhalla = ValhallaClient()
    try:
        candidates = await generate_loops(request, valhalla)
        return GenerateLoopResponse(candidates=candidates)
    except httpx.ConnectError as exc:
        raise HTTPException(
            status_code=503,
            detail="Routing engine is not ready yet. If this is the first run, Valhalla may still be building tiles — please wait a few minutes and try again.",
        ) from exc
    finally:
        await valhalla.close()


@app.post("/diagnostics")
async def diagnostics_endpoint(request: GenerateLoopRequest) -> LoopDiagnostics:
    """Generate loops and return full diagnostic data for debugging."""
    valhalla = ValhallaClient()
    try:
        _, diagnostics = await generate_loops_with_diagnostics(request, valhalla)
        return diagnostics
    except httpx.ConnectError as exc:
        raise HTTPException(
            status_code=503,
            detail="Routing engine is not ready yet. Please wait and try again.",
        ) from exc
    finally:
        await valhalla.close()


@app.post("/export-gpx")
async def export_gpx_endpoint(request: ExportGpxRequest) -> Response:
    """Export a selected route as a GPX file."""
    meta = request.metadata or {}
    gpx_xml = export_gpx(request.geometry, meta)
    filename = meta.get("name", "loopmapper-route").replace(" ", "-") + ".gpx"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return Response(content=gpx_xml, media_type="application/gpx+xml", headers=headers)
