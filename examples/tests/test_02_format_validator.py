"""Check how the validator selects format versions and reports failures."""

from pathlib import Path
import runpy
import sys

import pytest

from marionette import dsl


SCRIPT = Path(__file__).resolve().parents[1] / "02_format_validator.py"


@pytest.fixture
def validator(monkeypatch):
    monkeypatch.setattr(sys, "path", sys.path.copy())
    return runpy.run_path(str(SCRIPT))


def test_list_versions(validator, capsys):
    validator["list_formats"]()
    output = capsys.readouterr().out.splitlines()
    assert "dummy:20150701" in output
    assert "http_simple_blocking:20150702" in output


@pytest.mark.parametrize("selection, expected", [
    ("http_simple_blocking", "20150702"),
    ("http_simple_blocking:20150701", "20150701"),
    ("ta/amzn_conn", "20150701"),
])
def test_validate_both_sides(validator, capsys, selection, expected):
    assert validator["validate_format"](selection, verbose=True)
    output = capsys.readouterr().out
    assert f"Checking {selection.split(':')[0]}:{expected}" in output
    assert "client states:" in output
    assert "server states:" in output


def test_missing_version(validator, capsys):
    assert not validator["validate_format"]("dummy:missing")
    assert "Available versions: 20150701" in capsys.readouterr().err


def test_all_fails_if_server_cannot_load(validator, monkeypatch, capsys):
    def fail_on_server(party, name, path):
        if party == "server":
            raise ValueError("invalid format")

    monkeypatch.setattr(dsl, "list_mar_files", lambda party: ["dummy:20150701"])
    monkeypatch.setattr(dsl, "load", fail_on_server)
    assert not validator["validate_all_formats"]()
    result = capsys.readouterr()
    assert "(server): invalid format" in result.err
    assert "0 passed, 1 failed" in result.out
