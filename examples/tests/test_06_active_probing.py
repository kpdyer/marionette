"""Check the offline report against the transitions declared in .mar files."""

from pathlib import Path
import runpy

import pytest


@pytest.fixture
def main():
    script = Path(__file__).resolve().parents[1] / '06_active_probing_resistance.py'
    return runpy.run_path(str(script))['main']


def test_no_error_transitions_is_a_valid_result(main, capsys):
    assert main(['--format', 'dummy']) == 0
    output = capsys.readouterr().out
    assert 'Error transitions: 0' in output
    assert 'Conditional actions: 0' in output


def test_counts_declared_actions_once(main, capsys):
    assert main(['-f', 'http_active_probing2:20150701']) == 0
    output = capsys.readouterr().out
    assert 'Error transitions: 1' in output
    assert 'Conditional actions: 3' in output


def test_list_uses_transitions_instead_of_filenames(main, capsys):
    assert main(['--list']) == 0
    output = capsys.readouterr().out
    assert 'nmap/kpdyer.com:20150701' in output
    assert 'active_probing/ftp_pureftpd_10:20150701' not in output


def test_unknown_version(main, capsys):
    assert main(['--format', 'dummy:missing']) == 1
    assert 'dummy:missing' in capsys.readouterr().err
