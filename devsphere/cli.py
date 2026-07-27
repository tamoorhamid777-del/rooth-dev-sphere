"""``dev-sphere`` command-line interface."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, List, Optional, cast

import click

from devsphere import __version__
from devsphere.analysis.report import ReportEngine
from devsphere.analysis.ripple import RippleAnalyzer
from devsphere.copilot.backend import make_backend
from devsphere.copilot.copilot import Copilot
from devsphere.core.config import CONFIG_FILENAME, Config, load_config
from devsphere.core.exceptions import DevSphereError
from devsphere.git.merge import resolve_conflicts
from devsphere.renderer.ast_parser import CodebaseParser
from devsphere.renderer.code_city import CodeCityGenerator
from devsphere.telemetry.collector import make_collector
from devsphere.telemetry.flow import DataFlowEngine

try:  # rich is a hard dependency but stay defensive
    from rich.console import Console

    _console: Optional[Any] = Console()
except Exception:  # pragma: no cover
    _console = None


def _echo(msg: str) -> None:
    if _console:
        _console.print(msg)
    else:  # pragma: no cover
        click.echo(msg)


def _out(data: object, as_json: bool) -> None:
    """Emit either pure JSON (stdout only) or a human string."""
    if as_json:
        click.echo(json.dumps(data, indent=2))
    else:
        _echo(str(data))


def _parse(path: str, cfg: Config) -> object:
    parser = CodebaseParser(ignores=cfg.ignores, languages=None)
    return parser.parse(path)


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, prog_name="dev-sphere")
def main() -> None:
    """Rooth Dev-Sphere — a spatial IDE that maps your codebase into 3D."""


# ---------------------------------------------------------------------------
# parse
# ---------------------------------------------------------------------------
@main.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("--json", "as_json", is_flag=True, help="Emit raw JSON.")
def parse(path: str, as_json: bool) -> None:
    """Parse a codebase into an AST summary."""
    cfg = load_config(path)
    try:
        result = _parse(path, cfg)
    except DevSphereError as exc:
        raise click.ClickException(str(exc))
    data = result.to_dict()  # type: ignore[attr-defined]
    if as_json:
        _out(data, True)
        return
    summary = {k: data[k] for k in ("root", "total_files", "total_lines", "languages")}
    _echo(f"[bold]Parsed[/bold] {summary['total_files']} files, {summary['total_lines']} lines")
    _echo(f"Languages: {summary['languages']}")


# ---------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------
@main.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("--out", "out_path", default="scene.json", help="Where to write the scene JSON.")
@click.option("--json", "as_json", is_flag=True, help="Print scene stats as JSON.")
@click.option("--serve/--no-serve", default=False, help="Launch the web viewer after rendering.")
def render(path: str, out_path: str, as_json: bool, serve: bool) -> None:
    """Generate a 3D Code City scene from a codebase."""
    cfg = load_config(path)
    try:
        result = _parse(path, cfg)
    except DevSphereError as exc:
        raise click.ClickException(str(exc))
    gen = CodeCityGenerator(
        building_scale=cfg.render.building_scale,
        max_lod_nodes=cfg.render.max_lod_nodes,
        color_by=cfg.render.color_by,
        show_bridges=cfg.render.show_bridges,
    )
    scene = gen.generate(result)  # type: ignore[arg-type]
    Path(out_path).write_text(json.dumps(scene.to_dict(), indent=2), encoding="utf-8")
    if as_json:
        _out(scene.stats, True)
    else:
        _echo(f"[green]Scene written[/green] -> {out_path} ({scene.node_count} buildings)")
    if serve:  # pragma: no cover - starts a blocking server
        from devsphere.web.server import serve as serve_app

        serve_app(scene.to_dict(), host=cfg.host, port=cfg.port)


# ---------------------------------------------------------------------------
# serve
# ---------------------------------------------------------------------------
@main.command()
@click.argument("path", type=click.Path(exists=True), default=".")
@click.option("--host", default=None)
@click.option("--port", default=None, type=int)
def serve(path: str, host: Optional[str], port: Optional[int]) -> None:  # pragma: no cover
    """Start the local web server hosting the 3D viewer."""
    cfg = load_config(path)
    result = _parse(path, cfg)
    scene = CodeCityGenerator().generate(result).to_dict()  # type: ignore[arg-type]
    from devsphere.web.server import serve as serve_app

    serve_app(scene, host=host or cfg.host, port=port or cfg.port)


# ---------------------------------------------------------------------------
# telemetry
# ---------------------------------------------------------------------------
@main.group()
def telemetry() -> None:
    """Telemetry & observability commands."""


@telemetry.command("connect")
@click.argument("endpoint", default="mock://local")
@click.option("--protocol", default="mock", help="mock | otlp")
@click.option("--limit", default=5, help="Traces to collect.")
@click.option("--json", "as_json", is_flag=True)
def telemetry_connect(endpoint: str, protocol: str, limit: int, as_json: bool) -> None:
    """Connect to a running app and stream traces into the flow engine."""
    try:
        collector = make_collector(protocol, endpoint)
        traces = collector.collect(limit=limit)
        engine = DataFlowEngine()
        snapshot = engine.process(traces)
    except DevSphereError as exc:
        raise click.ClickException(str(exc))
    if as_json:
        _out(snapshot, True)
    else:
        particles = cast(List[dict], snapshot["particles"])
        heatmap = cast(List[dict], snapshot["heatmap"])
        _echo(
            f"[green]Collected[/green] {snapshot['trace_count']} traces, "
            f"{len(particles)} particles"
        )
        for row in heatmap:
            _echo(f"  {row['service']}: {row['avg_ms']}ms avg, err {row['error_rate']}")


# ---------------------------------------------------------------------------
# analyze
# ---------------------------------------------------------------------------
@main.group()
def analyze() -> None:
    """Impact-analysis commands."""


@analyze.command("ripple")
@click.argument("target")
@click.option("--path", default=".", type=click.Path(exists=True))
@click.option("--json", "as_json", is_flag=True)
@click.option("--report", "report_fmt", default=None, help="Also export: json|html|pdf")
@click.option("--out", "out_path", default="exports/ripple", help="Report output path (no ext).")
def analyze_ripple(
    target: str, path: str, as_json: bool, report_fmt: Optional[str], out_path: str
) -> None:
    """Trace the blast radius of a function/class/file."""
    cfg = load_config(path)
    try:
        result = _parse(path, cfg)
        analyzer = RippleAnalyzer(result)  # type: ignore[arg-type]
        report = analyzer.analyze(target)
    except DevSphereError as exc:
        raise click.ClickException(str(exc))
    data = report.to_dict()
    if report_fmt:
        engine = ReportEngine(title=f"Ripple: {target}")
        written = engine.export(data, report_fmt, f"{out_path}.{report_fmt}")
        data["report_path"] = str(written)
    if as_json:
        _out(data, True)
    else:
        _echo(f"[bold]Blast radius[/bold] of '{target}': {report.blast_radius} files")
        for dep in report.direct + report.transitive:
            _echo(f"  depth {report.depth_map.get(dep, '?')}: {dep}")


# ---------------------------------------------------------------------------
# git
# ---------------------------------------------------------------------------
@main.group()
def git() -> None:
    """Spatial Git workflows."""


@git.command("merge-view")
@click.argument("file", type=click.Path(exists=True))
@click.option("--resolve", "side", default=None, type=click.Choice(["ours", "theirs", "both"]))
@click.option("--write", is_flag=True, help="Write the resolution back to the file.")
@click.option("--json", "as_json", is_flag=True)
def git_merge_view(file: str, side: Optional[str], write: bool, as_json: bool) -> None:
    """Show / resolve merge conflicts as spatial layers."""
    from devsphere.git.merge import parse_conflicts

    text = Path(file).read_text(encoding="utf-8")
    mcf = parse_conflicts(text, path=file)
    if side:
        try:
            resolved = resolve_conflicts(file, side=side, write=write)  # type: ignore[arg-type]
        except DevSphereError as exc:
            raise click.ClickException(str(exc))
        if as_json:
            _out({"path": file, "resolved_side": side, "written": write}, True)
        else:
            _echo(
                f"[green]Resolved[/green] {len(mcf.blocks)} conflict(s) choosing '{side}'"
                + (" (written)" if write else "")
            )
        return
    if as_json:
        _out(mcf.layers(), True)
    else:
        _echo(f"[bold]{len(mcf.blocks)}[/bold] conflict block(s) in {file}")


# ---------------------------------------------------------------------------
# copilot
# ---------------------------------------------------------------------------
@main.group()
def copilot() -> None:
    """AI co-pilot commands."""


@copilot.command("ask")
@click.argument("question")
@click.option("--path", default=".", type=click.Path(exists=True))
@click.option("--json", "as_json", is_flag=True)
def copilot_ask(question: str, path: str, as_json: bool) -> None:
    """Ask the AST-aware co-pilot about the codebase."""
    cfg = load_config(path)
    result = _parse(path, cfg)
    backend = make_backend(cfg.copilot.backend, cfg.copilot.model_path)
    cp = Copilot(result, backend=backend)  # type: ignore[arg-type]
    answer = cp.ask(question)
    if as_json:
        _out({"question": question, "answer": answer, "backend": backend.name}, True)
    else:
        _echo(answer)


@copilot.command("review")
@click.option("--path", default=".", type=click.Path(exists=True))
@click.option("--json", "as_json", is_flag=True)
def copilot_review(path: str, as_json: bool) -> None:
    """Detect architectural smells (circular deps, god classes, dead code)."""
    cfg = load_config(path)
    result = _parse(path, cfg)
    cp = Copilot(result)  # type: ignore[arg-type]
    review = cp.review()
    if as_json:
        _out(review, True)
    else:
        sev = cast(dict, review["by_severity"])
        _echo(
            f"[bold]{review['finding_count']}[/bold] findings "
            f"(high={sev['high']}, "
            f"medium={sev['medium']}, low={sev['low']})"
        )
        for f in cast(List[dict], review["findings"]):
            _echo(f"  [{f['severity']}] {f['kind']}: {f['message']}")


# ---------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------
@main.command()
@click.argument("fmt", type=click.Choice(["json", "html", "pdf"]))
@click.option("--path", default=".", type=click.Path(exists=True))
@click.option("--out", "out_path", default="exports/codecity")
def export(fmt: str, path: str, out_path: str) -> None:
    """Export the code-city scene as json/html/pdf."""
    cfg = load_config(path)
    result = _parse(path, cfg)
    scene = CodeCityGenerator().generate(result).to_dict()  # type: ignore[arg-type]
    engine = ReportEngine(title="Rooth Dev-Sphere — Code City")
    written = engine.export(scene, fmt, f"{out_path}.{fmt}")
    _echo(f"[green]Exported[/green] -> {written}")


# ---------------------------------------------------------------------------
# config
# ---------------------------------------------------------------------------
@main.command()
@click.option("--init", "do_init", is_flag=True, help="Write a default .devsphere.yml.")
@click.option("--path", default=".", type=click.Path())
def config(do_init: bool, path: str) -> None:
    """Show or initialize project configuration."""
    if do_init:
        target = Path(path) / CONFIG_FILENAME
        target.write_text(
            Config(project_name=Path(path).resolve().name).to_yaml(), encoding="utf-8"
        )
        _echo(f"[green]Wrote[/green] {target}")
        return
    cfg = load_config(path)
    _echo(cfg.to_yaml())


# ---------------------------------------------------------------------------
# console
# ---------------------------------------------------------------------------
@main.command()
@click.option("--path", default=".", type=click.Path(exists=True))
def console(path: str) -> None:  # pragma: no cover - interactive
    """Launch the interactive msfconsole-style REPL."""
    from devsphere.console import DevSphereConsole

    DevSphereConsole(root=path).cmdloop()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
