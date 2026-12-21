"""Exercise template creation and offline checks with real format files."""

from pathlib import Path
import runpy
import sys

import pytest

from marionette import dsl


SCRIPT = Path(__file__).resolve().parents[1] / "10_custom_protocol.py"


@pytest.fixture
def run_example(monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", sys.path.copy())

    def run(*args):
        monkeypatch.setattr(sys, "argv", [str(SCRIPT), *args])
        runpy.run_path(str(SCRIPT), run_name="__main__")
        return capsys.readouterr().out

    return run


@pytest.mark.parametrize("template, filename, transitions", [
    ("chat", "chat_protocol.mar", 4),
    ("file-transfer", "file_transfer.mar", 5),
])
def test_create_and_check_template(run_example, tmp_path, template, filename, transitions):
    target = tmp_path / "my formats" / filename
    run_example("--create-format", template, "--output-dir", str(target.parent))
    output = run_example("--test-format", str(target))
    assert f"passed structural checks ({transitions} transitions, 3 actions)" in output
    for party in ("client", "server"):
        dsl.load(party, target.stem, target)


def test_existing_template_is_preserved(run_example, tmp_path):
    path = tmp_path / "chat_protocol.mar"
    path.write_text("my edits")
    with pytest.raises(SystemExit, match="already exists"):
        run_example("-c", "chat")
    assert path.read_text() == "my edits"


@pytest.mark.parametrize("selection, version", [
    ("http_simple_blocking", "20150702"),
    ("http_simple_blocking:20150701", "20150701"),
])
def test_installed_format(run_example, selection, version):
    output = run_example("-t", selection)
    assert version in output
    assert "passed structural checks" in output


@pytest.mark.parametrize("selection, message", [
    ("missing.mar", "missing.mar"),
    ("dummy:missing", "unknown version"),
    ("dummy", "must sum to 1.0"),
])
def test_invalid_input_fails(run_example, tmp_path, capsys, selection, message):
    # An existing file takes precedence over an installed name.
    (tmp_path / "dummy").write_text(
        "connection(tcp, 9000):\n  start ready NULL 0.2\n  ready end done 1.0\n"
        "action done:\n  client io.puts('BYE')\n"
    )
    with pytest.raises(SystemExit) as exc:
        run_example("-t", selection)
    assert exc.value.code == 1
    assert message in capsys.readouterr().err
