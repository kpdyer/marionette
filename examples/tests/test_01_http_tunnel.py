#!/usr/bin/env python3
"""
Tests for Example 1: Basic HTTP Tunnel

These tests verify that the HTTP tunnel example code is syntactically correct
and that the marionette format it uses is valid.
"""

import runpy
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, '.')


class TestHttpTunnelExample(unittest.TestCase):
    """Test the HTTP tunnel example."""

    def setUp(self):
        self.addCleanup(setattr, sys, 'path', sys.path.copy())
        self.example = runpy.run_path("examples/01_http_tunnel.py")

    def test_backend_port_is_separate(self):
        import marionette.dsl

        models = marionette.dsl.load_all("server", self.example["FORMAT"])
        for model in models:
            self.assertNotEqual(self.example["PROXY_PORT"], model.get_port())

    def test_forwards_binary_data(self):
        from marionette.proxy import ProxyClient, ProxyServerProtocol

        client = ProxyClient()
        client.transport = Mock()
        client.srv_queue = Mock()
        client.clientDataReceived("\x00\xff")
        client.transport.write.assert_called_once_with(b"\x00\xff")

        server = ProxyServerProtocol()
        server.transport = Mock()
        server.cli_queue = Mock()
        server.serverDataReceived("\x00\xff")
        server.transport.write.assert_called_once_with(b"\x00\xff")

    def test_client_class_exists(self):
        """Verify marionette Client class is accessible."""
        import marionette
        self.assertTrue(hasattr(marionette, 'Client'))

    def test_server_class_exists(self):
        """Verify marionette Server class is accessible."""
        import marionette
        self.assertTrue(hasattr(marionette, 'Server'))


if __name__ == '__main__':
    unittest.main()
