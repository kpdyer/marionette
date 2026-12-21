"""Manage child processes started by the integration tests and benchmark."""

import subprocess
import sys


def start_script(add_cleanup, script, *args):
    child = subprocess.Popen([sys.executable, script, *args])
    add_cleanup(_stop, child)
    return child


def _stop(child):
    child.terminate()
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()
