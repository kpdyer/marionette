"""Check declared action counts and format comparisons."""

from pathlib import Path
import runpy

import pytest


@pytest.fixture
def main():
    script = Path(__file__).resolve().parents[1] / '08_traffic_shaping.py'
    return runpy.run_path(str(script))['main']


def test_declared_actions(main, capsys):
    assert main(['--format', 'dummy', '--analyze']) == 0
    output = capsys.readouterr().out
    assert 'States: 4' in output
    assert 'Transitions: 4' in output
    assert 'Declared actions: 3' in output
    assert 'Async actions: 2' in output
    assert 'FTE msg_len values: 128' in output


def test_compare_versions_and_formats_without_fte(main, capsys):
    assert main(['-c', 'http_simple_blocking, http_simple_blocking:20150701,dns_request']) == 0
    rows = capsys.readouterr().out.splitlines()
    assert rows[1].split() == ['http_simple_blocking:20150702', '4', '3', '2', '0', '128']
    assert rows[2].startswith('http_simple_blocking:20150701')
    assert rows[3].endswith('N/A')


def test_partial_comparison_reports_errors(main, capsys):
    assert main(['--compare', 'missing,dummy']) == 1
    output = capsys.readouterr()
    assert 'missing' in output.err
    assert 'dummy:20150701' in output.out
