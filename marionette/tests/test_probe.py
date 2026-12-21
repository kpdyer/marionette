#!/usr/bin/env python3
# coding: utf-8

import sys
import time
import http.client
import unittest
import pytest

sys.path.append('.')

import marionette.conf
from marionette.tests.processes import start_script


class Tests(unittest.TestCase):

    def startservers(self, format):
        server_proxy_ip = marionette.conf.get("server.proxy_ip")

        start_script(self.addCleanup, "./bin/marionette_server", "--proxy_ip", server_proxy_ip,
                     "--proxy_port", "18081", "--format", format)
        time.sleep(5)

    def do_probe(self, request_method, request_uri, expected_response):
        server_listen_ip = marionette.conf.get("server.server_ip")
        conn = http.client.HTTPConnection(
            server_listen_ip, 8080, timeout=30)
        conn.request(request_method, request_uri)
        response = conn.getresponse()
        actual_response = response.read().decode('utf-8')
        conn.close()

        self.assertEqual(actual_response, expected_response)

    @pytest.mark.skip(reason="Integration test requiring external services - excluded from CI")
    def test_active_probing1(self):
        self.startservers("http_active_probing")
        self.do_probe("GET", "/", "Hello, World!")

    @pytest.mark.skip(reason="Integration test requiring external services - excluded from CI")
    def test_active_probing2(self):
        self.startservers("http_active_probing2")
        self.do_probe("GET", "/",         "Hello, World!")
        self.do_probe("GET", "/notfound", "File not found!")
        self.do_probe("ABC", "DEF",       "Bad request!")

if __name__ == '__main__':
    unittest.main()
