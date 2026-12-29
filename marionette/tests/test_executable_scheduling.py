#!/usr/bin/env python
# -*- coding: utf-8 -*-

import unittest
from unittest.mock import MagicMock

from twisted.internet import task

from marionette.executable import Executable
from marionette.executables.pioa import EVENT_LOOP_FREQUENCY_S, PIOA


def _make_executable(pioas):
    exe = Executable.__new__(Executable)
    exe.party_ = "client"
    exe.format_ = "dummy"
    exe.format_version_ = None
    exe.multiplexer_outgoing_ = None
    exe.multiplexer_incoming_ = None
    exe.executables_ = list(pioas)
    return exe


class TestExecutableScheduling(unittest.TestCase):

    def test_single_scheduler_execution_count(self):
        clock = task.Clock()
        clock.callFromThread = MagicMock(side_effect=AssertionError("unexpected callFromThread"))

        pioa = PIOA("client", "client")
        pioa.channel_ = MagicMock()
        transitions = []
        pioa.transition = lambda: transitions.append(clock.seconds())
        exe = _make_executable([pioa])

        # Calling execute twice must not create a second timer chain.
        exe.execute(clock)
        exe.execute(clock)
        self.assertEqual(len(clock.getDelayedCalls()), 1)

        clock.advance(0)
        for _ in range(250):
            clock.advance(EVENT_LOOP_FREQUENCY_S)
            self.assertEqual(len(clock.getDelayedCalls()), 1)

        self.assertEqual(len(transitions), 251)
        clock.callFromThread.assert_not_called()

    def test_direct_execute_guards_duplicate_timer(self):
        clock = task.Clock()
        pioa = PIOA("client", "client")
        pioa.channel_ = MagicMock()
        calls = []
        pioa.transition = lambda: calls.append(clock.seconds())

        pioa.execute(clock)
        pioa.execute(clock)

        self.assertEqual(len(calls), 1)
        self.assertEqual(len(clock.getDelayedCalls()), 1)

    def test_stop_cancels_pending_timer_and_handles_none_channel(self):
        clock = task.Clock()
        pioa = PIOA("client", "client")
        pioa.channel_ = None
        calls = []
        pioa.transition = lambda: calls.append(1)

        exe = _make_executable([pioa])
        exe.execute(clock)
        self.assertEqual(len(clock.getDelayedCalls()), 1)

        pioa.stop()
        self.assertEqual(len(clock.getDelayedCalls()), 0)

        clock.advance(0.05)
        self.assertEqual(calls, [])

        # Direct execute after stop with channel_ = None must not fail.
        pioa.execute(clock)
        self.assertEqual(len(clock.getDelayedCalls()), 0)

    def test_completion_callback_stops_siblings(self):
        clock = task.Clock()
        first = PIOA("client", "client")
        second = PIOA("client", "client")
        first.channel_ = MagicMock()
        second.channel_ = MagicMock()

        def finish_first():
            first.current_state_ = "dead"
            first.success_ = True

        first.transition = finish_first
        second.transition = lambda: None
        exe = _make_executable([first, second])

        exe.execute(clock)
        self.assertEqual(len(clock.getDelayedCalls()), 2)

        clock.advance(0)
        self.assertFalse(first.isRunning())
        self.assertFalse(second.isRunning())
        self.assertEqual(len(clock.getDelayedCalls()), 0)
        first.channel_.close.assert_called_once()
        second.channel_.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
