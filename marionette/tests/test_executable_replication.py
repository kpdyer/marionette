#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import unittest
from unittest.mock import patch

import marionette.executable
import marionette.multiplexer


class TestExecutableReplication(unittest.TestCase):

    def test_replicate_copies_template_without_reloading_dsl(self):
        mux_out = marionette.multiplexer.BufferOutgoing()
        mux_in = marionette.multiplexer.BufferIncoming()
        template = marionette.executable.Executable(
            "client", "http_simple_blocking", "20150701", mux_out, mux_in)

        with patch("marionette.dsl.load_all",
                   side_effect=AssertionError("unexpected dsl.load_all call")):
            first = template.replicate()
            second = template.replicate()

        for replica in (first, second):
            self.assertEqual(replica.party_, template.party_)
            self.assertEqual(replica.format_, template.format_)
            self.assertEqual(replica.format_version_, template.format_version_)
            self.assertEqual(replica.port_, template.port_)
            self.assertIs(replica.multiplexer_outgoing_, mux_out)
            self.assertIs(replica.multiplexer_incoming_, mux_in)
            self.assertEqual(replica.get_port(), template.get_port())
            self.assertEqual(replica.get_transport_protocol(),
                             template.get_transport_protocol())
            self.assertEqual(len(replica.executables_), len(template.executables_))

        t_pioa = template.executables_[0]
        r1 = first.executables_[0]
        r2 = second.executables_[0]

        self.assertEqual(r1.get_local("model_uuid"), t_pioa.get_local("model_uuid"))
        self.assertEqual(r2.get_local("model_uuid"), t_pioa.get_local("model_uuid"))
        self.assertIs(r1.get_global("multiplexer_outgoing"), mux_out)
        self.assertIs(r1.get_global("multiplexer_incoming"), mux_in)
        self.assertIs(r2.get_global("multiplexer_outgoing"), mux_out)
        self.assertIs(r2.get_global("multiplexer_incoming"), mux_in)

        self.assertIsNot(r1.marionette_state_.local_, r2.marionette_state_.local_)
        self.assertIsNot(r1.marionette_state_.local_, t_pioa.marionette_state_.local_)
        self.assertIsNot(r1.rng_, r2.rng_)
        self.assertIsNot(r1.rng_, t_pioa.rng_)
        self.assertIsNotNone(r1.get_local("model_instance_id"))
        self.assertIsNotNone(r2.get_local("model_instance_id"))
        self.assertNotEqual(r1.get_local("model_instance_id"),
                            r2.get_local("model_instance_id"))

        r1.set_local("custom", 123)
        self.assertIsNone(r2.get_local("custom"))
        self.assertIsNone(t_pioa.get_local("custom"))


if __name__ == "__main__":
    unittest.main()
