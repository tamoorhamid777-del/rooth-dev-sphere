"""FastAPI local web server for the browser-based 3D viewer.

Serves the Three.js viewer and exposes the generated scene as JSON. A live
data-flow WebSocket endpoint streams telemetry particle events to the client.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

STATIC_DIR = Path(__file__).parent / "static"

# ---------------------------------------------------------------------------
# Optional FastAPI imports — available at module level so Pydantic can resolve
# WebSocket type annotations inside route functions.
# ---------------------------------------------------------------------------
try:
    from fastapi import FastAPI
    from fastapi import WebSocket as _WebSocket
    from fastapi import WebSocketDisconnect as _WebSocketDisconnect
    from fastapi.responses import HTMLResponse, JSONResponse
    from fastapi.staticfiles import StaticFiles

    _FASTAPI_AVAILABLE = True
except ImportError:  # pragma: no cover
    _FASTAPI_AVAILABLE = False
    FastAPI = None  # type: ignore[assignment,misc]
    _WebSocket = None  # type: ignore[assignment]
    _WebSocketDisconnect = None  # type: ignore[assignment]
    HTMLResponse = None  # type: ignore[assignment]
    JSONResponse = None  # type: ignore[assignment]
    StaticFiles = None  # type: ignore[assignment]


def build_app(
    scene: Optional[Dict[str, Any]] = None, telemetry_stream: Optional[Any] = None
) -> Any:
    """Construct the FastAPI application.

    Imported lazily so the package works without FastAPI installed until the
    user actually runs ``dev-sphere serve``.
    """
    if not _FASTAPI_AVAILABLE:  # pragma: no cover
        raise RuntimeError(
            "FastAPI/uvicorn are required for the web server. "
            "Install with: pip install 'rooth-dev-sphere'"
        )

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
    async def flow(ws: _WebSocket) -> None:  # pragma: no cover - needs live socket
        await ws.accept()
        try:
            if telemetry_stream is None:
                await ws.send_text(json.dumps({"type": "info", "message": "no telemetry source"}))
            else:
                async for event in telemetry_stream:
                    await ws.send_text(json.dumps(event))
        except _WebSocketDisconnect:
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
