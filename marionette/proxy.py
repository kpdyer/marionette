"""Bridge application and backend TCP connections to Marionette streams."""

from twisted.internet import defer, protocol, reactor
from twisted.python import log

from . import conf


def _as_bytes(chunk):
    # The record layer uses Latin-1 strings to preserve arbitrary bytes.
    return chunk.encode("latin-1") if isinstance(chunk, str) else chunk


class ProxyClient(protocol.Protocol):
    def connectionMade(self):
        log.msg("ProxyClient.connectionMade")
        self.srv_queue = defer.DeferredQueue()
        self.srv_queue.get().addCallback(self.clientDataReceived)
        self.client_stream_ = self.factory.marionette_client.start_new_stream(self.srv_queue)

    def clientDataReceived(self, chunk):
        log.msg(f"ProxyClient: writing {len(chunk)} bytes to original client")
        self.transport.write(_as_bytes(chunk))
        self.srv_queue.get().addCallback(self.clientDataReceived)

    def dataReceived(self, chunk):
        log.msg(f"ProxyClient: {len(chunk)} bytes received")
        self.client_stream_.push(chunk)

    def connectionLost(self, why):
        log.msg(f"ProxyClient.connectionLost: {why}")
        self.client_stream_.terminate()


def client_factory(client):
    factory = protocol.Factory.forProtocol(ProxyClient)
    factory.marionette_client = client
    return factory


class ProxyServerProtocol(protocol.Protocol):
    def connectionMade(self):
        log.msg("ProxyServerProtocol: connected to backend")
        self.cli_queue = self.factory.cli_queue
        self.cli_queue.get().addCallback(self.serverDataReceived)

    def serverDataReceived(self, chunk):
        if chunk is False:
            self.cli_queue = None
            self.transport.loseConnection()
        elif self.cli_queue:
            log.msg(f"ProxyServerProtocol: writing {len(chunk)} bytes to backend")
            self.transport.write(_as_bytes(chunk))
            self.cli_queue.get().addCallback(self.serverDataReceived)
        else:
            self.factory.cli_queue.put(chunk)

    def dataReceived(self, chunk):
        log.msg(f"ProxyServerProtocol: {len(chunk)} bytes received from backend")
        self.factory.srv_queue.put(chunk)

    def connectionLost(self, why):
        log.msg(f"ProxyServerProtocol.connectionLost: {why}")
        self.cli_queue = None


class ProxyServerFactory(protocol.ClientFactory):
    protocol = ProxyServerProtocol

    def __init__(self, srv_queue, cli_queue):
        self.srv_queue = srv_queue
        self.cli_queue = cli_queue


class ProxyServer:
    """Open one backend TCP connection for each incoming stream."""

    def connectionMade(self, marionette_stream):
        log.msg("ProxyServer.connectionMade")
        self.cli_queue = defer.DeferredQueue()
        self.srv_queue = defer.DeferredQueue()
        self.marionette_stream = marionette_stream
        self.srv_queue.get().addCallback(self.clientDataReceived)
        self.connector = reactor.connectTCP(
            conf.get("server.proxy_ip"), conf.get("server.proxy_port"),
            ProxyServerFactory(self.srv_queue, self.cli_queue),
        )

    def clientDataReceived(self, chunk):
        log.msg(f"ProxyServer: pushing {len(chunk)} bytes to Marionette stream")
        self.marionette_stream.push(chunk)
        self.srv_queue.get().addCallback(self.clientDataReceived)

    def dataReceived(self, chunk):
        log.msg(f"ProxyServer.dataReceived: {len(chunk)} bytes")
        self.cli_queue.put(chunk)

    def connectionLost(self):
        log.msg("ProxyServer.connectionLost")
        self.cli_queue.put(False)
        self.connector.disconnect()
