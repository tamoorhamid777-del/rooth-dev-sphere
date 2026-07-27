"""Report engine — exports analysis payloads to JSON / HTML / PDF."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


class ReportEngine:
    """Renders a payload dict into JSON, HTML, or PDF."""

    def __init__(self, title: str = "Rooth Dev-Sphere Report") -> None:
        self.title = title

    def to_json(self, payload: Dict[str, Any]) -> str:
        return json.dumps(payload, indent=2, sort_keys=False)

    def to_html(self, payload: Dict[str, Any]) -> str:
        rows = self._rows(payload)
        return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{self.title}</title>
<style>
 body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;background:#0b0f18;color:#e6edf7;margin:0;padding:40px}}
 h1{{color:#4ea1ff}} table{{border-collapse:collapse;width:100%;margin-top:20px}}
 td,th{{border:1px solid #22304a;padding:8px 12px;text-align:left;font-size:14px}}
 th{{background:#111a2b;color:#4ea1ff}} tr:nth-child(even){{background:#0e1626}}
 .k{{color:#7fd3ff;font-family:monospace}}
</style></head><body>
<h1>{self.title}</h1>
<table><thead><tr><th>Field</th><th>Value</th></tr></thead>
<tbody>{rows}</tbody></table>
</body></html>"""

    def _rows(self, payload: Dict[str, Any], prefix: str = "") -> str:
        out = []
        for k, v in payload.items():
            key = f"{prefix}{k}"
            if isinstance(v, dict):
                out.append(self._rows(v, prefix=f"{key}."))
            elif isinstance(v, list):
                items = ", ".join(str(x) for x in v[:50])
                out.append(f'<tr><td class="k">{key}</td><td>{items or "—"}</td></tr>')
            else:
                out.append(f'<tr><td class="k">{key}</td><td>{v}</td></tr>')
        return "".join(out)

    def to_pdf(self, payload: Dict[str, Any], path: str | Path) -> Path:
        """Write a PDF (requires reportlab). Falls back to HTML if unavailable."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            from reportlab.lib.pagesizes import LETTER
            from reportlab.pdfgen import canvas
        except ImportError:
            html_path = p.with_suffix(".html")
            html_path.write_text(self.to_html(payload), encoding="utf-8")
            return html_path

        c = canvas.Canvas(str(p), pagesize=LETTER)  # pragma: no cover - needs reportlab
        width, height = LETTER
        y = height - 60
        c.setFont("Helvetica-Bold", 18)
        c.drawString(50, y, self.title)
        y -= 30
        c.setFont("Helvetica", 10)
        for line in self.to_json(payload).splitlines():
            if y < 50:
                c.showPage()
                y = height - 50
                c.setFont("Helvetica", 10)
            c.drawString(50, y, line[:110])
            y -= 14
        c.save()
        return p

    def export(self, payload: Dict[str, Any], fmt: str, path: str | Path) -> Path:
        """Export to the requested format, returning the written path."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        fmt = fmt.lower()
        if fmt == "json":
            p.write_text(self.to_json(payload), encoding="utf-8")
            return p
        if fmt == "html":
            p.write_text(self.to_html(payload), encoding="utf-8")
            return p
        if fmt == "pdf":
            return self.to_pdf(payload, p)
        raise ValueError(f"Unknown report format: {fmt}")
