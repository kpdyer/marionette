"""Shared options and startup diagnostics for the two proxy commands."""

import argparse
from importlib import metadata
from ipaddress import ip_address
from pathlib import Path
import sys

from twisted.internet import reactor
from twisted.internet.error import CannotListenError
from twisted.python import log

from . import Client, Server, channel, conf, dsl
from .executable import Executable
from .proxy import ProxyServer, client_factory


def _version():
    try:
        return metadata.version('marionette-tg')
    except metadata.PackageNotFoundError:
        return 'source checkout'


def _parser(party):
    client = party == 'client'
    parser = argparse.ArgumentParser(
        description=('Accept local TCP connections and send them to a Marionette server.'
                     if client else
                     "Listen on the format's port and forward streams to a TCP backend."),
        epilog='Run python -m marionette.demo for a local HTTP round trip.',
    )
    parser.add_argument('--version', action='version', version=f'%(prog)s {_version()}')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--list-formats', action='store_true',
                       help='list installed formats as NAME:VERSION and exit')
    modes.add_argument('--check', action='store_true',
                       help='load the format and show settings without opening sockets')
    parser.add_argument('--config', metavar='FILE', help='use this file instead of searching for marionette.conf')
    parser.add_argument('--format', '-f', metavar='NAME[:VERSION]' if client else 'NAME',
                        help='use the latest version unless specified' if client else
                        'load all installed versions of this format')
    parser.add_argument('--server_ip', '-sip', metavar='IP',
                        help='Marionette server to connect to' if client else 'local address to listen on')
    if client:
        parser.add_argument('--client_ip', '-cip', metavar='IP', help='local address for applications to connect to')
        parser.add_argument('--client_port', '-cport', metavar='PORT', type=int, help='local TCP port for applications')
    else:
        parser.add_argument('--proxy_ip', '-pip', metavar='HOST', help='backend to forward connections to')
        parser.add_argument('--proxy_port', '-pport', metavar='PORT', type=int, help='TCP port of the backend')
    parser.add_argument('--debug', '-d', action='store_true', default=None, help='enable debug logging')
    return parser


def configure(party):
    parser = _parser(party)
    args = parser.parse_args()
    args.party = party
    if args.list_formats:
        print(*sorted(dsl.list_mar_files(party)), sep='\n')
        parser.exit()

    try:
        if args.config is not None:
            conf.parse_conf(args.config)
        for key in ('general.format', 'general.debug', 'server.server_ip', 'client.client_ip',
                    'client.client_port', 'server.proxy_ip', 'server.proxy_port'):
            value = getattr(args, key.split('.')[1], None)
            if value is not None:
                conf.set(key, value)

        port_key = 'client.client_port' if party == 'client' else 'server.proxy_port'
        if not 1 <= conf.get(port_key) <= 65535:
            parser.error(f"{port_key} must be between 1 and 65535")
        args.format, args.version, versions = dsl.format_versions(conf.get('general.format'))
    except ValueError as error:
        parser.error(str(error))

    args.versions = versions if party == 'server' else [args.version or versions[-1]]
    return args


def _load(args):
    """Use the regular format loader without starting updates or timers for --check."""
    try:
        if args.check:
            version = args.version if args.party == 'client' else None
            model = Executable(args.party, args.format, version, None, None)
            proxy = None
        else:
            proxy = Client(args.format, args.version) if args.party == 'client' else Server(args.format)
            model = proxy.executable
        return proxy, model.get_transport_protocol(), model.get_port()
    except Exception as error:
        if conf.get('general.debug'):
            raise
        sys.exit(f"Cannot load format '{args.format}': {str(error) or type(error).__name__}")


def _same_host(listener, target):
    # Keep checks offline, including the common IPv4 loopback alias.
    if listener.lower().rstrip('.') == 'localhost':
        listener = '127.0.0.1'
    if target.lower().rstrip('.') == 'localhost':
        target = '127.0.0.1'
    if listener == target:
        return True
    try:
        local, remote = ip_address(listener), ip_address(target)
    except ValueError:
        return False
    return local == remote or (local.is_unspecified and remote.is_loopback and local.version == remote.version)


def _address(host, port):
    return f'[{host}]:{port}' if ':' in host else f'{host}:{port}'


def run(args):
    if not args.check and conf.get("general.debug"):
        log.startLogging(sys.stdout)

    proxy, transport, port = _load(args)
    if not port or not 1 <= port <= 65535:
        sys.exit(f"Format '{args.format}' needs a fixed port to run on its own. See --list-formats.")

    client = args.party == 'client'
    server_ip = conf.get('server.server_ip')
    if client:
        host, listen_port = conf.get('client.client_ip'), conf.get('client.client_port')
        target, target_port = server_ip, port
        listen_protocol, target_protocol = 'tcp', transport
    else:
        host, listen_port = server_ip, port
        target, target_port = conf.get('server.proxy_ip'), conf.get('server.proxy_port')
        listen_protocol, target_protocol = transport, 'tcp'

    if not host.strip() or not target.strip():
        sys.exit("The listener and destination addresses cannot be empty.")
    if transport == 'tcp' and listen_port == target_port and _same_host(host, target):
        option = '--client_port' if client else '--proxy_port'
        sys.exit(f"The listener and destination overlap on port {port}. Choose a different {option}.")

    listener = _address(host, listen_port)
    versions = ', '.join(args.versions)
    if args.check:
        print(f"Config: {Path(args.config or conf.find_conf_file()).resolve()}")
        print(f"Format: {args.format} ({versions})")
        print(f"Listen: {listen_protocol}://{listener}")
        print(f"{'Server' if client else 'Backend'}: {target_protocol}://{_address(target, target_port)}")
        sys.exit(0)

    try:
        if client:
            reactor.listenTCP(listen_port, client_factory(proxy), interface=host)
        else:
            proxy.factory = ProxyServer
            channel.start_listener(transport, listen_port, raise_on_error=True)
    except CannotListenError as error:
        sys.exit(f"Cannot listen on {listener}: {error.socketError}")

    print(f"{args.party.title()} listening on {listener} ({args.format}, {versions})",
          file=sys.stderr, flush=True)
    reactor.callWhenRunning(proxy.execute, reactor)
    reactor.run()
