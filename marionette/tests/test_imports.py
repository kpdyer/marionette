import subprocess
import sys
from pathlib import Path


def test_import_preserves_search_path():
    # A fresh interpreter avoids the package already cached by test collection.
    subprocess.run(
        [sys.executable, "-c", """
import sys
before = sys.path.copy()
import marionette
assert sys.path == before, sys.path
"""],
        cwd=Path(__file__).resolve().parents[2],
        check=True,
    )
