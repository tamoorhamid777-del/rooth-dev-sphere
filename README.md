# 🌐 Rooth Dev-Sphere

> A spatial IDE platform that redefines software engineering through spatial
> computing — it maps your codebase into a navigable **3D "Code City"**,
> overlays **live telemetry**, and embeds a **local, AST-aware AI co-pilot**.

[![CI](https://github.com/tamoorhamid777-del/rooth-dev-sphere/actions/workflows/ci.yml/badge.svg)](https://github.com/tamoorhamid777-del/rooth-dev-sphere/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/badge/coverage-96%25-brightgreen.svg)](https://github.com/tamoorhamid777-del/rooth-dev-sphere)
[![Tests](https://img.shields.io/badge/tests-122%20passing-brightgreen.svg)](https://github.com/tamoorhamid777-del/rooth-dev-sphere)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-Apache--2.0-green.svg)](LICENSE)

---

## Executive Summary

Traditional IDEs flatten inherently multi-dimensional systems into scrolling
2D text. **Rooth Dev-Sphere** treats a codebase as a *place* you can walk
through. Directories become architectural districts, files become buildings
(height = lines of code, color = language), and imports become luminescent
bridges. On top of that static map, it streams **live runtime telemetry** as
glowing particles and gives you a **local AI co-pilot** that reads the same AST
you're looking at — no code ever leaves your machine.

Targets Apple visionOS and Meta Horizon OS, with a **desktop/web fallback**
that runs in any modern browser (no headset required).

---

## Architecture — Three Engineering Pillars

```
                        ┌───────────────────────────────────────┐
                        │           dev-sphere CLI / REPL         │
                        └───────────────────┬─────────────────────┘
                                            │
       ┌────────────────────────────────────┼────────────────────────────────────┐
       │                                    │                                    │
┌──────▼───────┐                    ┌────────▼────────┐                  ┌────────▼────────┐
│  Pillar A     │                    │   Pillar B       │                  │   Pillar C       │
│  Renderer     │                    │   Telemetry      │                  │   Co-Pilot       │
│               │                    │                  │                  │                  │
│ AST parser    │                    │ OTLP / mock      │                  │ AST-aware LLM    │
│ Code City gen │                    │ collectors       │                  │ (llama / mock)   │
│ Three.js view │                    │ Data-flow engine │                  │ NL queries       │
│ WebXR         │                    │ Breakpoints      │                  │ Refactor detect  │
│ LOD           │                    │ Heatmap          │                  │ Spatial review   │
└──────┬────────┘                    └────────┬─────────┘                  └────────┬─────────┘
       │                                    │                                    │
       └────────────────────────────────────┼────────────────────────────────────┘
                                            │
                                 ┌───────────▼───────────┐
                                 │   core: config · db    │
                                 │   exceptions · logging │
                                 └────────────────────────┘
```

### Pillar A — Spatial Rendering Engine (`devsphere.renderer`)
Parses any codebase into a normalized AST (Python native + regex fallback for
JS/TS/Java/Go/Rust/C/C++, tree-sitter optional), then maps it to a serializable
3D scene:

| AST concept        | Spatial form                        |
|--------------------|-------------------------------------|
| Directory          | District (grid-packed platform)     |
| File               | Building (height = LoC, color = lang)|
| Function / class   | Room within a building              |
| Import / export    | Luminescent bridge between buildings |

### Pillar B — Telemetry & Observability (`devsphere.telemetry`)
Connects to running apps via OpenTelemetry (or a deterministic mock), turning
traces into **flow particles** animated along the bridges, **breakpoint
barriers** that trap payloads, and a **performance heatmap** coloring services
by latency and error rate.

### Pillar C — Localized Agentic AI Co-Pilot (`devsphere.copilot`)
A local LLM (llama.cpp) — or a deterministic mock backend for CI — with
programmatic access to the AST graph. Answers natural-language queries,
explains any node, and autonomously detects **circular dependencies, god
classes, and dead code**.

---

## Installation

```bash
pip install rooth-dev-sphere            # core (works out of the box)

# optional extras
pip install "rooth-dev-sphere[treesitter]"   # full-fidelity multi-language parsing
pip install "rooth-dev-sphere[ai]"           # local llama.cpp co-pilot
pip install "rooth-dev-sphere[telemetry]"    # real OpenTelemetry collectors
pip install "rooth-dev-sphere[pdf]"          # PDF report export
pip install "rooth-dev-sphere[all]"          # everything
```

From source:

```bash
git clone https://github.com/tamoorhamid777-del/rooth-dev-sphere.git
cd rooth-dev-sphere
pip install -e ".[dev]"
```

---

## Quick Start

```bash
# 1. Parse & render your project into a 3D Code City, then open it in a browser
dev-sphere serve /path/to/your/project
#   → open http://127.0.0.1:8420

# 2. Or just generate the scene JSON
dev-sphere render /path/to/your/project --out scene.json

# 3. Ask the AI co-pilot about the codebase
dev-sphere copilot ask "show me all functions that touch the database" --path .

# 4. See the blast radius before you change something
dev-sphere analyze ripple my_function --path . --report html

# 5. Launch the interactive console
dev-sphere console
```

---

## CLI Reference

| Command | Description |
|---------|-------------|
| `dev-sphere parse <path>` | Parse a codebase into an AST summary (`--json`). |
| `dev-sphere render <path>` | Generate the 3D Code City scene (`--out`, `--serve`). |
| `dev-sphere serve <path>` | Start the local web server + browser viewer. |
| `dev-sphere telemetry connect <endpoint>` | Stream traces into the flow engine (`--protocol mock\|otlp`). |
| `dev-sphere analyze ripple <target>` | Downstream blast-radius analysis (`--report json\|html\|pdf`). |
| `dev-sphere git merge-view <file>` | View/resolve merge conflicts as spatial layers (`--resolve ours\|theirs\|both`). |
| `dev-sphere copilot ask "<question>"` | Natural-language query over the AST. |
| `dev-sphere copilot review` | Detect circular deps, god classes, dead code. |
| `dev-sphere export <json\|html\|pdf>` | Export the code-city scene / report. |
| `dev-sphere config [--init]` | Show or scaffold `.devsphere.yml`. |
| `dev-sphere console` | Interactive `roothsphere>` REPL. |

Every list-style command supports `--json` for clean, pipeable output.

### Interactive console

```
roothsphere> parse
Parsed 24 files, 2509 lines. Languages: {'python': 24}
roothsphere> use CodebaseParser
roothsphere (CodebaseParser)> ripple
Blast radius of 'CodebaseParser': 8 files
roothsphere> ask what touches the database
roothsphere> review
```

Tab completion works on `use`, `show`, and command names; history is preserved.

---

## Configuration — `.devsphere.yml`

```yaml
project_name: my-service
languages: [python, javascript, typescript]
ignores: [.git, node_modules, .venv, dist, build]
host: 127.0.0.1
port: 8420
render:
  building_scale: 1.0
  max_lod_nodes: 5000
  color_by: language      # language | heat | complexity
  show_bridges: true
  webxr: false
telemetry:
  endpoint: null
  protocol: mock          # mock | otlp
copilot:
  backend: mock           # mock | llama
  model_path: null        # path to a .gguf model when backend=llama
```

Generate one with `dev-sphere config --init`.

---

## Screenshots / Mockups (described)

- **Code City (macro view):** a dark cityscape where each building is a source
  file; tall blue towers are large Python modules, short yellow ones are small
  JS utilities, and glowing arcs connect files that import one another. A HUD
  in the corner shows project stats and a language legend.
- **IDE mode (micro view):** focusing a building flattens the camera into a
  high-resolution text editor for that file — the same node, two scales.
- **Live flow:** during `telemetry connect`, cyan particles stream from the
  API-gateway building through auth → orders → postgres; error particles glow
  red and pile up at a breakpoint barrier.
- **Ripple:** selecting a function lights up every downstream building in
  amber, visualizing the blast radius before you touch a line.

---

## Commercialization

- **Phase 1 target:** complex legacy systems in **FinTech & Healthcare** —
  reduce new-engineer onboarding time by ~40% via spatial code comprehension.
- **Phase 2 target:** **distributed microservice teams** — debug distributed
  systems visually by watching real requests traverse the graph.
- **Model:** B2B enterprise licensing, with hardware-bundling partnerships
  (Apple Vision Pro, Meta Quest Pro).
- **Hybrid mode:** AR passthrough projecting the Code City onto a physical desk
  rather than requiring full VR immersion.
- **Scale:** incremental (tree-sitter) parsing keeps massive monorepos
  responsive.

## Technical Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| VR ergonomics / motion fatigue | Desktop/web fallback is first-class; AR passthrough hybrid mode. |
| Parsing huge monorepos | LOD node budgeting + incremental tree-sitter parsing. |
| Local LLM hardware cost | Mock backend for CI/light use; quantized GGUF models; optional cloud backend. |
| Telemetry integration variance | OTLP standard + pluggable collector abstraction. |
| 3D rendering perf on weak GPUs | Instanced meshes, LOD, and a 2D minimap fallback. |

---

## Development

```bash
pip install -e ".[dev]"
black --line-length=100 devsphere tests
isort --profile=black devsphere tests
mypy devsphere
bandit -ll -r devsphere
pytest --cov=devsphere --cov-report=term-missing --cov-fail-under=96
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[Apache-2.0](LICENSE) © tamoorhamid777-del