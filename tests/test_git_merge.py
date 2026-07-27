"""Tests for spatial git merge resolution."""

from __future__ import annotations

import pytest

from devsphere.core.exceptions import GitConflictError
from devsphere.git.merge import parse_conflicts, resolve_conflicts

CONFLICT = """\
line before
<<<<<<< HEAD
ours line 1
ours line 2
=======
theirs line 1
>>>>>>> feature-branch
line after
"""

NO_CONFLICT = "just\nnormal\ncode\n"


def test_parse_conflict_blocks():
    mcf = parse_conflicts(CONFLICT, path="f.py")
    assert mcf.has_conflicts
    assert len(mcf.blocks) == 1
    b = mcf.blocks[0]
    assert b.ours == ["ours line 1", "ours line 2"]
    assert b.theirs == ["theirs line 1"]
    assert b.ours_label == "HEAD"
    assert b.theirs_label == "feature-branch"


def test_resolve_ours():
    mcf = parse_conflicts(CONFLICT)
    out = mcf.render("ours")
    assert "ours line 1" in out
    assert "theirs line 1" not in out
    assert "line before" in out and "line after" in out


def test_resolve_theirs():
    mcf = parse_conflicts(CONFLICT)
    out = mcf.render("theirs")
    assert "theirs line 1" in out
    assert "ours line 1" not in out


def test_resolve_both():
    mcf = parse_conflicts(CONFLICT)
    out = mcf.render("both")
    assert "ours line 1" in out and "theirs line 1" in out


def test_invalid_side():
    mcf = parse_conflicts(CONFLICT)
    with pytest.raises(GitConflictError):
        mcf.blocks[0].resolve("neither")  # type: ignore[arg-type]


def test_no_conflict():
    mcf = parse_conflicts(NO_CONFLICT)
    assert not mcf.has_conflicts
    assert mcf.render("ours").strip() == NO_CONFLICT.strip()


def test_layers_payload():
    mcf = parse_conflicts(CONFLICT)
    layers = mcf.layers()
    assert layers["conflict_count"] == 1
    assert len(layers["blocks"]) == 1


def test_malformed_missing_mid():
    bad = "<<<<<<< HEAD\nours\n>>>>>>> x\n"
    with pytest.raises(GitConflictError):
        parse_conflicts(bad)


def test_malformed_missing_end():
    bad = "<<<<<<< HEAD\nours\n=======\ntheirs\n"
    with pytest.raises(GitConflictError):
        parse_conflicts(bad)


def test_resolve_conflicts_write(tmp_path):
    f = tmp_path / "conf.py"
    f.write_text(CONFLICT, encoding="utf-8")
    out = resolve_conflicts(f, side="theirs", write=True)
    assert "theirs line 1" in out
    assert "<<<<<<<" not in f.read_text(encoding="utf-8")


def test_resolve_conflicts_per_block(tmp_path):
    f = tmp_path / "conf.py"
    f.write_text(CONFLICT, encoding="utf-8")
    out = resolve_conflicts(f, choices={0: "ours"})
    assert "ours line 1" in out


def test_resolve_conflicts_missing_file(tmp_path):
    with pytest.raises(GitConflictError):
        resolve_conflicts(tmp_path / "nope.py")


def test_resolve_conflicts_clean_file(tmp_path):
    f = tmp_path / "clean.py"
    f.write_text(NO_CONFLICT, encoding="utf-8")
    assert resolve_conflicts(f) == NO_CONFLICT


def test_multiple_conflicts():
    text = CONFLICT + CONFLICT
    mcf = parse_conflicts(text)
    assert len(mcf.blocks) == 2
    assert mcf.blocks[1].index == 1
