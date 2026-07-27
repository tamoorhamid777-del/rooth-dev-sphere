"""FastAPI local web server for the browser-based 3D viewer.

Serves the Three.js viewer and exposes the generated scene as JSON. A live
data-flow WebSocket endpoint streams telemetry particle events to the client.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

STATIC_DIR = Path(__file__).parent / "static"


def build_app(
    scene: Optional[Dict[str, Any]] = None, telemetry_stream: Optional[Any] = None
) -> Any:
    """Construct the FastAPI application.

    Imported lazily so the package works without FastAPI installed until the
    user actually runs ``dev-sphere serve``.
    """
    try:
        from fastapi import FastAPI, WebSocket, WebSocketDisconnect
        from fastapi.responses import HTMLResponse, JSONResponse
        from fastapi.staticfiles import StaticFiles
    except ImportError as exc:  # pragma: no cover - exercised via CLI guard
        raise RuntimeError(
            "FastAPI/uvicorn are required for the web server. "
            "Install with: pip install 'rooth-dev-sphere'"
        ) from exc

    app = FastAPI(title="Rooth Dev-Sphere", version="0.1.0")
    state: Dict[str, Any] = {"scene": scene or {"project": "empty", "nodes": [], "edges": []}}

    @app.get("/", response_class=HTMLResponse)
    def index() -> Any:
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        return HTMLResponse(html)

    @app.get("/api/scene")
    def get_scene() -> Any:
        return JSONResponse(state["scene"])

    @app.get("/api/health")
    def health() -> Any:
        return {"status": "ok", "version": "0.1.0", "nodes": len(state["scene"].get("nodes", []))}

    @app.post("/api/scene")
    async def set_scene(payload: Dict[str, Any]) -> Any:
        state["scene"] = payload
        return {"status": "updated", "nodes": len(payload.get("nodes", []))}

    @app.websocket("/ws/flow")
    async def flow(ws: WebSocket) -> None:  # pragma: no cover - needs live socket
        await ws.accept()
        try:
            if telemetry_stream is None:
                await ws.send_text(json.dumps({"type": "info", "message": "no telemetry source"}))
            else:
                async for event in telemetry_stream:
                    await ws.send_text(json.dumps(event))
        except WebSocketDisconnect:
            return

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    return app


def serve(
    scene: Optional[Dict[str, Any]] = None,
    host: str = "127.0.0.1",
    port: int = 8420,
) -> None:  # pragma: no cover - starts a blocking server
    """Start the uvicorn server (blocking)."""
    try:
        import uvicorn
    except ImportError as exc:
        raise RuntimeError("uvicorn is required to serve. pip install uvicorn") from exc
    app = build_app(scene)
    uvicorn.run(app, host=host, port=port, log_level="info")
