"""Check the version and generated actions reported for loaded models."""

from pathlib import Path
import runpy
import sys

import pytest

from marionette import dsl


@pytest.fixture
def report(monkeypatch):
    monkeypatch.setattr(sys, "path", sys.path.copy())
    script = Path(__file__).resolve().parents[1] / "09_format_comparison.py"
    return runpy.run_path(str(script))


def test_details(report, capsys):
    assert report["show_format_details"]("dummy")
    output = capsys.readouterr().out
    assert "dummy:20150701" in output
    assert "Actions: 6 (including generated actions)" in output


def test_version_selection(report):
    info = report["get_format_info"]("http_simple_blocking:20150701")
    assert info["name"] == "http_simple_blocking"
    assert info["client_version"] == "20150701"
    assert "start" in info["states"]


def test_failed_selection(report, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["09_format_comparison.py", "--format", "dummy:missing"])
    assert report["main"]() == 1
    assert "unknown version" in capsys.readouterr().err


def test_comparison_shows_skipped_formats(report, monkeypatch, capsys):
    monkeypatch.setattr(dsl, "list_mar_files", lambda party: ["dummy:20150701", "missing:20150701"])
    report["compare_all_formats"]()
    output = capsys.readouterr()
    assert "Skipped missing" in output.err
    assert "Loaded 1 of 2" in output.out
