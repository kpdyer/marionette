"""Send one HTTP request through a local Marionette client and server."""

import argparse
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path

from twisted.internet import task, threads
from twisted.internet.error import CannotListenError
from twisted.web.server import Site
from twisted.web.static import Data

from . import Client, Server, channel, conf
from .proxy import ProxyServer, client_factory


HOST = "127.0.0.1"
BODY = b"Hello from Marionette!\n"
TIMEOUT = 10


def _fetch(port):
    with closing(HTTPConnection(HOST, port, timeout=TIMEOUT)) as connection:
        connection.request("GET", "/")
        response = connection.getresponse()
        return response.status, response.read(len(BODY) + 1)


async def _round_trip(reactor):
    # Ignore local configuration and never contact an update server.
    conf.parse_conf(Path(__file__).with_name("marionette.conf"))
    conf.set("general.autoupdate", False)
    conf.set("server.server_ip", HOST)
    conf.set("server.proxy_ip", HOST)

    server = Server("dummy")
    server.factory = ProxyServer
    port = server.executable.get_port()
    channel.start_listener("tcp", port, raise_on_error=True)

    page = Data(BODY, "text/plain")
    page.isLeaf = True
    backend = reactor.listenTCP(0, Site(page), interface=HOST)
    backend_port = backend.getHost().port
    conf.set("server.proxy_port", backend_port)

    client = Client("dummy", None)
    listener = reactor.listenTCP(0, client_factory(client), interface=HOST)
    client_port = listener.getHost().port
    print(f"Local demo ({client.get_format()}) on {HOST}")
    print(f"Client :{client_port} -> server :{port} -> HTTP backend :{backend_port}", flush=True)

    server.execute(reactor)
    client.execute(reactor)
    status, body = await threads.deferToThread(_fetch, client_port)
    if status != 200 or body != BODY:
        raise ValueError(f"Unexpected response from the backend (HTTP {status}).")
    print(f"HTTP {status} OK")
    print(body.decode("ascii"), end="")


async def _run(reactor):
    try:
        await _round_trip(reactor)
    except CannotListenError as error:
        raise SystemExit(f"Demo cannot listen on {HOST}:{error.port}: {error.socketError}")
    except TimeoutError:
        raise SystemExit(f"Demo timed out after {TIMEOUT} seconds waiting for the HTTP response.")
    except Exception as error:
        raise SystemExit(f"Demo failed: {str(error) or type(error).__name__}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     epilog="Uses the dummy format on loopback and exits after the request.")
    parser.parse_args()
    task.react(_run)


if __name__ == "__main__":
    main()
