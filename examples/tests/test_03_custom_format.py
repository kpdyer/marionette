"""Exercise the custom format example with the real parser and validator."""

from pathlib import Path
import runpy
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "03_custom_format.py"


def test_parse_templates(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--parse"])
    monkeypatch.setattr(sys, "path", sys.path.copy())
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(SCRIPT), run_name="__main__")

    assert result.value.code == 0
    output = capsys.readouterr().out
    assert "Syntax error" not in output
    assert "Request and response: 3 transitions, 2 actions" in output
    assert "3/3 templates passed structural checks." in output


def test_invalid_probabilities_fail_validation(monkeypatch, capsys):
    monkeypatch.setattr(sys, "path", sys.path.copy())
    example = runpy.run_path(str(SCRIPT))
    invalid = example["PROBABILISTIC_FORMAT"].replace("0.7", "0.5")
    assert not example["parse_format"](invalid)
    assert "must sum to 1.0" in capsys.readouterr().err
