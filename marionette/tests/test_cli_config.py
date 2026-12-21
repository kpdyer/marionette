import runpy
import sys
from pathlib import Path

import pytest

import marionette.conf


@pytest.mark.parametrize("program", ["marionette_client", "marionette_server"])
@pytest.mark.parametrize("args, name, version", [
    ([], "http_simple_blocking", "20150701"),
    (["--format", "dummy"], "dummy", None),
    (["--format", "http_simple_blocking:20150702"], "http_simple_blocking", "20150702"),
])
def test_cli_format(monkeypatch, program, args, name, version):
    monkeypatch.setattr(marionette.conf, "conf_", {
        "general.format": "http_simple_blocking:20150701",
        "client.client_ip": "127.0.0.1",
        "client.client_port": 8079,
        "server.server_ip": "127.0.0.1",
        "server.proxy_ip": "127.0.0.1",
        "server.proxy_port": 8081,
    }, raising=False)
    monkeypatch.setattr(sys, "argv", [program, *args])
    monkeypatch.setattr(sys, "path", sys.path.copy())
    script = Path(__file__).resolve().parents[2] / "bin" / program
    config = runpy.run_path(str(script))
    assert config["FORMAT"] == name
    assert config["FORMAT_VERSION"] == version
