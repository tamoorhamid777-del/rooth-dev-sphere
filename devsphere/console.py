"""Interactive msfconsole-style REPL for Rooth Dev-Sphere.

Built on the stdlib ``cmd`` module so it works everywhere with tab completion
and command history. Kept import-light so ``dev-sphere console`` starts fast.
"""

from __future__ import annotations

import cmd
import json
from pathlib import Path
from typing import List, Optional, cast

from devsphere import __version__
from devsphere.analysis.ripple import RippleAnalyzer
from devsphere.copilot.copilot import Copilot
from devsphere.core.config import load_config
from devsphere.renderer.ast_parser import CodebaseParser, ParseResult
from devsphere.renderer.code_city import CodeCityGenerator

BANNER = r"""
   ____             _   _       ____                  _
  |  _ \ ___   ___ | |_| |__   |  _ \  _____   __    / \   ___ _ __   ___
  | |_) / _ \ / _ \| __| '_ \  | | | |/ _ \ \ / /   / _ \ / __| '_ \ / _ \
  |  _ < (_) | (_) | |_| | | | | |_| |  __/\ V /   / ___ \ (__| |_) |  __/
  |_| \_\___/ \___/ \__|_| |_| |____/ \___| \_/   /_/   \_\___| .__/ \___|
                                                              |_|
        Rooth Dev-Sphere  ·  spatial IDE console  ·  v{ver}
        Type 'help' or '?' for commands.
""".format(ver=__version__)


class DevSphereConsole(cmd.Cmd):
    """The ``roothsphere>`` interactive console."""

    prompt = "roothsphere> "
    intro = BANNER

    def __init__(self, root: str = ".") -> None:
        super().__init__()
        self.root = root
        self.config = load_config(root)
        self.parse_result: Optional[ParseResult] = None
        self.selected: Optional[str] = None

    # -- helpers ------------------------------------------------------------
    def _ensure_parsed(self) -> ParseResult:
        if self.parse_result is None:
            parser = CodebaseParser(ignores=self.config.ignores)
            self.parse_result = parser.parse(self.root)
        return self.parse_result

    def _symbol_names(self) -> List[str]:
        result = self._ensure_parsed()
        names: List[str] = []
        for f in result.files:
            names.extend(s.name for s in f.symbols)
        return names

    # -- commands -----------------------------------------------------------
    def do_parse(self, arg: str) -> None:
        """parse [path] — parse the codebase into an AST."""
        if arg.strip():
            self.root = arg.strip()
            self.parse_result = None
        result = self._ensure_parsed()
        print(
            f"Parsed {len(result.files)} files, {result.total_lines} lines. "
            f"Languages: {result.languages}"
        )

    def do_render(self, arg: str) -> None:
        """render [out.json] — generate the 3D code-city scene."""
        result = self._ensure_parsed()
        scene = CodeCityGenerator().generate(result)
        out = arg.strip() or "scene.json"
        Path(out).write_text(json.dumps(scene.to_dict(), indent=2), encoding="utf-8")
        print(f"Scene written to {out} ({scene.node_count} buildings, {len(scene.edges)} bridges)")

    def do_use(self, arg: str) -> None:
        """use <symbol> — select a symbol to focus on."""
        name = arg.strip()
        if not name:
            print("usage: use <symbol>")
            return
        if name in self._symbol_names():
            self.selected = name
            self.prompt = f"roothsphere ({name})> "
            print(f"Focused on '{name}'")
        else:
            print(f"Symbol '{name}' not found. Try 'show symbols'.")

    def do_back(self, arg: str) -> None:
        """back — clear the current selection."""
        self.selected = None
        self.prompt = "roothsphere> "

    def do_show(self, arg: str) -> None:
        """show <files|symbols|stats> — list codebase entities."""
        result = self._ensure_parsed()
        what = arg.strip().lower()
        if what == "files":
            for f in result.files:
                print(f"  {f.path} ({f.language}, {f.lines} lines)")
        elif what == "symbols":
            for name in sorted(set(self._symbol_names())):
                print(f"  {name}")
        elif what in ("stats", ""):
            print(
                json.dumps(
                    {
                        "files": len(result.files),
                        "lines": result.total_lines,
                        "languages": result.languages,
                    },
                    indent=2,
                )
            )
        else:
            print("usage: show <files|symbols|stats>")

    def complete_show(self, text: str, line: str, begidx: int, endidx: int) -> List[str]:
        return [o for o in ("files", "symbols", "stats") if o.startswith(text)]

    def complete_use(self, text: str, line: str, begidx: int, endidx: int) -> List[str]:
        return [s for s in sorted(set(self._symbol_names())) if s.startswith(text)]

    def do_ripple(self, arg: str) -> None:
        """ripple <target> — blast-radius impact analysis."""
        target = arg.strip() or self.selected
        if not target:
            print("usage: ripple <target>  (or 'use <symbol>' first)")
            return
        result = self._ensure_parsed()
        try:
            report = RippleAnalyzer(result).analyze(target)
        except Exception as exc:  # noqa: BLE001 - surfaced to console user
            print(f"error: {exc}")
            return
        print(f"Blast radius of '{target}': {report.blast_radius} files")
        for dep in report.direct + report.transitive:
            print(f"  depth {report.depth_map.get(dep, '?')}: {dep}")

    def do_ask(self, arg: str) -> None:
        """ask <question> — query the AST-aware co-pilot."""
        if not arg.strip():
            print("usage: ask <question>")
            return
        result = self._ensure_parsed()
        print(Copilot(result).ask(arg.strip()))

    def do_review(self, arg: str) -> None:
        """review — detect architectural smells."""
        result = self._ensure_parsed()
        review = Copilot(result).review()
        print(f"{review['finding_count']} findings")
        findings = cast(List[dict], review["findings"])
        for f in findings:
            print(f"  [{f['severity']}] {f['kind']}: {f['message']}")

    def do_version(self, arg: str) -> None:
        """version — show the version."""
        print(f"Rooth Dev-Sphere v{__version__}")

    def do_exit(self, arg: str) -> bool:
        """exit — leave the console."""
        print("bye.")
        return True

    do_quit = do_exit
    do_EOF = do_exit

    def emptyline(self) -> bool:
        return False

    def default(self, line: str) -> None:
        print(f"Unknown command: {line!r}. Type 'help'.")
