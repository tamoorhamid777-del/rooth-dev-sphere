# Contributing to Rooth Dev-Sphere

Thanks for your interest in improving Rooth Dev-Sphere!

## Development setup

```bash
git clone https://github.com/tamoorhamid777-del/rooth-dev-sphere.git
cd rooth-dev-sphere
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Before you open a PR

Run the full local gate — CI runs the same checks:

```bash
black --line-length=100 devsphere tests
isort --profile=black devsphere tests
mypy devsphere
bandit -ll -r devsphere
pytest --cov=devsphere --cov-report=term-missing
```

All checks must pass and coverage must stay at or above 90%.

## Writing a new module

Modules live under the relevant pillar package:

- `devsphere/renderer/` — parsing & scene generation
- `devsphere/telemetry/` — collectors & flow
- `devsphere/copilot/` — AI backends & analysis
- `devsphere/analysis/` — impact analysis & reports
- `devsphere/git/` — spatial git workflows

Each new capability should ship with:

1. Type hints throughout (checked by mypy).
2. A dedicated test module in `tests/` with both happy-path and error cases.
3. Docstrings explaining *why*, not just *what*.
4. A CHANGELOG entry under the current unreleased/next version.

## Commit style

Use conventional-commit prefixes: `feat:`, `fix:`, `docs:`, `test:`,
`refactor:`, `chore:`.

## Code of conduct

Be respectful and constructive. This is a security- and productivity-focused
project; assume good faith and help each other ship.
