"""Run the demo in its own process, as a user would from any directory."""

import os
from pathlib import Path
import re
import socket
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]


def run_demo(directory, *args):
    return subprocess.run(
        [sys.executable, "-m", "marionette.demo", *args],
        cwd=directory, env={**os.environ, "PYTHONPATH": str(ROOT)},
        timeout=20, capture_output=True, text=True,
    )


def test_demo_help(tmp_path):
    result = run_demo(tmp_path, "--help")
    assert result.returncode == 0
    assert "loopback" in result.stdout


def test_local_round_trip_and_cleanup(tmp_path):
    # A working directory's configuration must not affect the demo.
    config = tmp_path / "marionette.conf"
    config.write_text("not a valid configuration")
    with socket.socket() as occupied:
        occupied.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            occupied.bind(("127.0.0.1", 8082))
        except OSError as error:
            pytest.skip(f"The dummy format needs local TCP port 8082: {error}")
        occupied.listen()
        conflict = run_demo(tmp_path)
        assert conflict.returncode == 1
        assert "cannot listen on 127.0.0.1:8082" in conflict.stderr
        assert "Traceback" not in conflict.stderr
        assert "HTTP 200" not in conflict.stdout

    result = run_demo(tmp_path)
    assert result.returncode == 0, result.stderr
    assert "dummy:20150701" in result.stdout
    assert "HTTP 200 OK\nHello from Marionette!" in result.stdout
    assert config.read_text() == "not a valid configuration"

    ports = re.search(r"Client :(\d+) -> server :(8082) -> HTTP backend :(\d+)", result.stdout)
    assert ports and len(set(ports.groups())) == 3
    for port in ports.groups():
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", int(port)))
            listener.listen()
