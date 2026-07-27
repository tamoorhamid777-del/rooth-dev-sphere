"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from devsphere.renderer.ast_parser import CodebaseParser, ParseResult

SAMPLE_PY = '''\
"""sample module."""
import os
from collections import deque


def top_level():
    return 1


class Widget:
    def render(self):
        return "w"

    def _helper(self):
        return self.render()
'''

SAMPLE_JS = """\
import { thing } from './util';
export function doStuff() { return 1; }
export class Gadget { run() {} }
const arrow = (a) => a + 1;
"""

SAMPLE_UTIL = """\
def used_everywhere():
    return 42
"""


@pytest.fixture()
def sample_project(tmp_path: Path) -> Path:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "widget.py").write_text(SAMPLE_PY, encoding="utf-8")
    (tmp_path / "pkg" / "util.py").write_text(SAMPLE_UTIL, encoding="utf-8")
    (tmp_path / "app.js").write_text(SAMPLE_JS, encoding="utf-8")
    (tmp_path / "README.md").write_text("# ignore me", encoding="utf-8")
    return tmp_path


@pytest.fixture()
def parsed(sample_project: Path) -> ParseResult:
    return CodebaseParser().parse(sample_project)
