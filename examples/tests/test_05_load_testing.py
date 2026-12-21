"""Exercise the offline format loader and timing simulator."""

from pathlib import Path
import runpy
import sys

import pytest

from marionette import dsl


EXAMPLES = Path(__file__).resolve().parents[1]
LOAD = EXAMPLES / '05_load_testing.py'
SIMULATE = EXAMPLES / 'simulate'


def run_example(monkeypatch, script, *args):
    monkeypatch.setattr(sys, 'path', sys.path.copy())
    monkeypatch.setattr(sys, 'argv', [str(script), *args])
    return runpy.run_path(str(script), run_name='__main__')


def test_load_workers(monkeypatch, capsys):
    run_example(monkeypatch, LOAD, '-f', 'dummy', '-c', '2', '-d', '1')
    output = capsys.readouterr().out
    assert 'dummy:20150701' in output
    assert 'succeeded, 0 failed' in output
    assert 'Load time (ms)' in output
    assert 'Simulated throughput (1024 bytes per load)' in output


def test_load_failure(monkeypatch, capsys):
    def fail(party, name, path):
        raise ValueError('invalid format data')

    monkeypatch.setattr(dsl, 'load', fail)
    with pytest.raises(SystemExit) as result:
        run_example(monkeypatch, LOAD, '--format', 'dummy:20150701')
    assert result.value.code == 1
    output = capsys.readouterr()
    assert 'invalid format data' in output.err
    assert '0 succeeded, 1 failed' in output.out
    assert 'Load time (ms)' not in output.out


def test_simulation_csv(monkeypatch, capsys):
    name = 'http_simple_blocking:20150701'
    run_example(monkeypatch, SIMULATE, name, '10')
    output = capsys.readouterr()
    assert 'Offline estimates' in output.err
    selection, elapsed, upstream, downstream = output.out.strip().split(',')
    assert selection == name
    # Each trial has a 20 ms handshake and two 10.5 ms operations.
    assert float(elapsed) == 5 * 41
    expected_mbps = 5 * 65536 * 8 / 0.205 / 1_000_000
    assert float(upstream) == pytest.approx(expected_mbps)
    assert float(downstream) == pytest.approx(expected_mbps)


@pytest.mark.parametrize('script,args,hint', [
    (LOAD, ['--format', 'dumm'], 'unknown format'),
    (LOAD, ['--connections', '0'], 'positive'),
    (LOAD, ['--duration', '-1'], 'positive'),
    (SIMULATE, ['dummy:missing', '10'], 'unknown version'),
    (SIMULATE, ['dummy', '-1'], 'latency'),
])
def test_invalid_inputs(monkeypatch, capsys, script, args, hint):
    with pytest.raises(SystemExit) as result:
        run_example(monkeypatch, script, *args)
    assert result.value.code == 2
    assert hint in capsys.readouterr().err
