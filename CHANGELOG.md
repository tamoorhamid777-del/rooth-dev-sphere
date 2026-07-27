# Changelog

All notable changes to Rooth Dev-Sphere are documented here. The format is
based on [Keep a Changelog](https://keepachangelog.com/) and this project
adheres to [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-07-28

Phase 1 — Core Platform MVP. First public release.

### Added

**Pillar A — Spatial Rendering Engine (`devsphere.renderer`)**
- Multi-language AST parser (`CodebaseParser`) with a native Python `ast`
  backend and a regex fallback for JS/TS/Java/Go/Rust/C/C++; tree-sitter is an
  optional extra for full-fidelity parsing.
- `LanguageRegistry` mapping extensions to languages; `detect_language()`.
- `CodeCityGenerator` mapping directories→districts, files→buildings
  (height = LoC, color = language), functions→rooms, imports→bridges, with
  Level-of-Detail node budgeting.
- Browser-based Three.js 3D viewer with WebXR-ready scene, orbit/zoom
  navigation, building picking, language legend, and live stats HUD.

**Pillar B — Telemetry & Observability (`devsphere.telemetry`)**
- Collector abstraction with a deterministic `MockCollector` and an
  `OTLPCollector` for real OpenTelemetry endpoints.
- `DataFlowEngine` turning traces into flow particles, `Breakpoint` spatial
  barriers, and a `PerformanceHeatmap` (avg latency / error rate → color).

**Pillar C — Localized Agentic AI Co-Pilot (`devsphere.copilot`)**
- AST-aware `Copilot` with pluggable backends (`MockBackend`, optional
  `LlamaBackend` via llama-cpp-python).
- Natural-language node queries, code explanation, and autonomous refactor
  detection: circular dependencies, god classes, and dead code.

**Workflows**
- Spatial Git merge resolution (`devsphere.git`): parse conflict markers into
  ours/theirs layers, resolve per-side or per-block, write back to disk.
- Ripple impact analysis (`devsphere.analysis`): transitive downstream
  blast-radius with depth map, plus a JSON/HTML/PDF report engine.

**Developer experience**
- `dev-sphere` CLI: `parse`, `render`, `serve`, `telemetry connect`,
  `analyze ripple`, `git merge-view`, `copilot ask`, `copilot review`,
  `export`, `config`, and an interactive `console`.
- `roothsphere>` msfconsole-style REPL with tab completion and history.
- Per-project `.devsphere.yml` configuration and SQLite metadata store.

**Quality**
- 122 mocked tests, 96% coverage.
- GitHub Actions CI (black/isort/mypy, pytest on 3.10–3.12, bandit).
- Trusted-Publishing (OIDC) release workflow to PyPI.
- Apache-2.0 license, CONTRIBUTING guide, full README.

[0.1.0]: https://github.com/tamoorhamid777-del/rooth-dev-sphere/releases/tag/v0.1.0
