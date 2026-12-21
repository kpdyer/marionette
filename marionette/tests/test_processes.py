from contextlib import ExitStack
import subprocess
from unittest.mock import Mock

import pytest

from marionette.tests.processes import start_script


def test_cleanup_after_partial_startup(tmp_path):
    script = tmp_path / "server.py"
    script.write_text("import time\ntime.sleep(30)\n")

    with pytest.raises(RuntimeError):
        with ExitStack() as stack:
            child = start_script(stack.callback, script)
            raise RuntimeError("second server failed to start")

    assert child.returncode is not None


def test_cleanup_kills_and_reaps_slow_child(monkeypatch):
    child = Mock()
    child.wait.side_effect = [subprocess.TimeoutExpired("server", 5), 0]
    monkeypatch.setattr(subprocess, "Popen", Mock(return_value=child))

    with ExitStack() as stack:
        start_script(stack.callback, "server.py")

    child.terminate.assert_called_once()
    child.kill.assert_called_once()
    assert child.wait.call_count == 2
