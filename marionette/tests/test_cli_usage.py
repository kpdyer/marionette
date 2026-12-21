"""Exercise the installed scripts' command paths without opening sockets."""

from pathlib import Path
import runpy
import sys

import pytest
from twisted.internet import reactor
from twisted.internet.error import CannotListenError

from marionette import channel, cli, conf


ROOT = Path(__file__).resolve().parents[2]
DEFAULTS = ROOT / "marionette" / "marionette.conf"


@pytest.fixture
def command(monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "marionette.conf").write_text(DEFAULTS.read_text())
    monkeypatch.setattr(sys, "path", sys.path.copy())

    def unexpected(*args, **kwargs):
        pytest.fail("Unexpected network or reactor activity")

    for method in ("listenTCP", "listenUDP", "connectTCP", "run", "callLater"):
        monkeypatch.setattr(reactor, method, unexpected)

    def run(party, *args, status=0):
        monkeypatch.setattr(conf, "conf_", None)
        script = ROOT / "bin" / f"marionette_{party}"
        monkeypatch.setattr(sys, "argv", [script.name, *args])
        with pytest.raises(SystemExit) as exit_info:
            runpy.run_path(str(script), run_name="__main__")
        result = capsys.readouterr()
        code = exit_info.value.code
        if isinstance(code, str):
            assert status == 1
            return code
        assert code == status, result.err
        return result.err if status else result.out

    return run


@pytest.mark.parametrize("party", ["client", "server"])
def test_discovery_works_with_broken_config(command, party, tmp_path, monkeypatch):
    (tmp_path / "marionette.conf").write_text("broken config")
    monkeypatch.setattr(cli.metadata, "version", lambda package: "1.2.3")
    help_text = command(party, "--help")
    assert "--check" in help_text
    assert "--list-formats" in help_text
    assert command(party, "--version").strip() == f"marionette_{party} 1.2.3"
    formats = command(party, "--list-formats").splitlines()
    assert formats == sorted(formats)
    assert "dummy:20150701" in formats
    assert "http_simple_blocking:20150702" in formats


def test_quick_start(command):
    output = command("client", "--check", "--format", "dummy")
    assert output.splitlines()[1:] == [
        "Format: dummy (20150701)",
        "Listen: tcp://127.0.0.1:8079",
        "Server: tcp://127.0.0.1:8082",
    ]


def test_check_uses_explicit_config_and_overrides(command, tmp_path):
    (tmp_path / "marionette.conf").write_text("broken config")
    config = tmp_path / "custom.conf"
    config.write_text(DEFAULTS.read_text().replace("autoupdate = false", "autoupdate = true")
                      .replace("127.0.0.1", "127.0.0.2"))
    output = command("server", "--config", str(config), "--check", "-pport", "9079")
    assert output.splitlines() == [
        f"Config: {config}",
        "Format: dummy (20150701)",
        "Listen: tcp://127.0.0.2:8082",
        "Backend: tcp://127.0.0.2:9079",
    ]


@pytest.mark.parametrize("party,selection,expected", [
    ("client", "http_simple_blocking", "20150702"),
    ("client", "http_simple_blocking:20150701", "20150701"),
    ("server", "http_simple_blocking:20150701", "20150701, 20150702"),
])
def test_check_format_versions(command, party, selection, expected):
    options = ["--proxy_port", "9081"] if party == "server" else []
    output = command(party, "--check", "-f", selection, *options)
    assert f"Format: http_simple_blocking ({expected})" in output
    assert "tcp://127.0.0.1:8081" in output


@pytest.mark.parametrize("party,args,hint", [
    ("client", ["-cport", "not-a-port"], "--client_port"),
    ("server", ["--proxy_port", "65536"], "between 1 and 65535"),
    ("client", ["--client_port", "0"], "between 1 and 65535"),
    ("client", ["--format", "dumym"], "Did you mean 'dummy'?"),
    ("client", ["--format", "dummy:bad"], "Available versions: 20150701"),
    ("server", ["--format", "missing"], "--list-formats"),
    ("server", ["--config", "missing.conf"], "missing.conf"),
])
def test_argument_errors(command, party, args, hint):
    assert hint in command(party, "--check", *args, status=2)


def test_invalid_config_reports_file_and_setting(command, tmp_path):
    config = tmp_path / "marionette.conf"
    config.write_text(DEFAULTS.read_text().replace("8079", "invalid"))
    error = command("client", "--check", status=2)
    assert config.name in error
    assert "client.client_port" in error
    assert conf.conf_ is None


def test_localhost_alias_conflict(command):
    error = command("server", "--check", "--format", "http_simple_blocking", "--proxy_ip", "localhost", status=1)
    assert "--proxy_port" in error


def test_tcp_conflict_and_different_hosts(command):
    error = command("server", "--check", "--format", "http_simple_blocking", "--server_ip", "0.0.0.0", status=1)
    assert "--proxy_port" in error
    output = command("server", "--check", "--format", "http_simple_blocking",
                     "--server_ip", "0.0.0.0", "--proxy_ip", "192.0.2.10")
    assert "Backend: tcp://192.0.2.10:8081" in output


@pytest.mark.parametrize("party,port", [("client", 8079), ("server", 8082)])
def test_failed_bind_is_reported(command, monkeypatch, party, port):
    def occupied(port, factory, interface):
        raise CannotListenError(interface, port, OSError("address in use"))

    monkeypatch.setattr(reactor, "callLater", lambda *args: None)
    monkeypatch.setattr(reactor, "listenTCP", occupied)
    monkeypatch.setattr(channel, "listening_sockets_", {})
    error = command(party, "--format", "dummy", status=1)
    assert f"Cannot listen on 127.0.0.1:{port}" in error
    assert "address in use" in error


def test_invalid_format_points_to_file_and_line(command, monkeypatch, tmp_path):
    version = tmp_path / "20260101"
    version.mkdir()
    path = version / "broken.mar"
    path.write_text("\nconnection(tcp, 8082):\n  start next NULL 1.0$\n")
    monkeypatch.setattr(cli.dsl, "get_format_dir", lambda: str(tmp_path))
    error = command("client", "--check", "-f", "broken", status=1)
    assert "broken.mar: line 3" in error
    assert "'$'" in error
