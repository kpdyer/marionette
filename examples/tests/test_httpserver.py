import runpy
import sys
from pathlib import Path


def test_httpserver_response(monkeypatch):
    script = Path(__file__).resolve().parents[1] / "httpserver"
    monkeypatch.setattr(sys, "argv", [str(script), "--local_port", "0"])
    monkeypatch.setattr(sys, "path", sys.path.copy())
    resource = runpy.run_path(str(script))["GetResource"]()

    body = resource.render_GET(None)
    assert isinstance(body, bytes)
    assert body.startswith(b"_0_1_2_3")
    assert body.endswith(b"_262142_262143")
    assert body.count(b"_") == 2**18
