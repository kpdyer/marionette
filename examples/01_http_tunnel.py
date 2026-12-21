#!/usr/bin/env python3
"""
Example 1: Basic HTTP Tunnel

This example demonstrates how to create a basic HTTP tunnel using marionette.
The tunnel disguises traffic as HTTP requests/responses.

Usage:
    # Run each command in a separate terminal.
    python examples/01_http_tunnel.py backend
    python examples/01_http_tunnel.py server
    python examples/01_http_tunnel.py client

    # With the quick start's test page on port 9080:
    curl --noproxy '' --socks4 127.0.0.1:8079 --max-time 10 http://127.0.0.1:9080/
"""

import sys
import argparse

# Add parent directory to path for imports
sys.path.insert(0, '.')

from twisted.internet import reactor
from twisted.protocols import socks
from twisted.python import log

import marionette
import marionette.conf
from marionette.proxy import ProxyServer, client_factory


# Configuration
FORMAT = 'http_simple_blocking'
CLIENT_IP = '127.0.0.1'
CLIENT_PORT = 8079
SERVER_IP = '127.0.0.1'
PROXY_IP = '127.0.0.1'
PROXY_PORT = 9081  # http_simple_blocking listens on 8081


def run_client(debug=False):
    """Run the marionette client."""
    if debug:
        log.startLogging(sys.stdout)

    print("Starting Marionette client...")
    print(f"  Format: {FORMAT}")
    print(f"  Listen: {CLIENT_IP}:{CLIENT_PORT}")
    print(f"  Server: {SERVER_IP}")
    print(f"\nUse the SOCKS4 proxy at {CLIENT_IP}:{CLIENT_PORT}")

    marionette.conf.set('server.server_ip', SERVER_IP)
    marionette.conf.set('client.client_ip', CLIENT_IP)
    marionette.conf.set('client.client_port', CLIENT_PORT)

    client = marionette.Client(FORMAT, None)

    reactor.listenTCP(CLIENT_PORT, client_factory(client), interface=CLIENT_IP)
    reactor.callFromThread(client.execute, reactor)
    reactor.run()


def run_server(debug=False):
    """Run the marionette server."""
    if debug:
        log.startLogging(sys.stdout)

    print("Starting Marionette server...")
    print(f"  Format: {FORMAT}")
    print(f"  Listen: {SERVER_IP}")
    print(f"  Proxy to: {PROXY_IP}:{PROXY_PORT}")
    print(f"\nMake sure a SOCKS server is running on {PROXY_IP}:{PROXY_PORT}")

    marionette.conf.set('server.server_ip', SERVER_IP)
    marionette.conf.set('server.proxy_ip', PROXY_IP)
    marionette.conf.set('server.proxy_port', PROXY_PORT)

    server = marionette.Server(FORMAT)
    server.factory = ProxyServer

    reactor.callFromThread(server.execute, reactor)
    reactor.run()


def run_socks_backend(debug=False):
    """Run a simple SOCKS4 server as the backend."""
    if debug:
        log.startLogging(sys.stdout)

    print(f"Starting SOCKS4 backend server on {PROXY_IP}:{PROXY_PORT}...")

    reactor.listenTCP(PROXY_PORT, socks.SOCKSv4Factory(None), interface=PROXY_IP)
    reactor.run()


def main():
    parser = argparse.ArgumentParser(description='HTTP Tunnel Example')
    parser.add_argument('mode', choices=['client', 'server', 'backend'],
                        help='Run as client, server, or backend SOCKS server')
    parser.add_argument('--debug', '-d', action='store_true',
                        help='Enable debug output')
    args = parser.parse_args()

    if args.mode == 'client':
        run_client(args.debug)
    elif args.mode == 'server':
        run_server(args.debug)
    elif args.mode == 'backend':
        run_socks_backend(args.debug)


if __name__ == '__main__':
    main()
