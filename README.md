# Marionette

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![PyPI](https://img.shields.io/pypi/v/marionette-tg.svg)](https://pypi.org/project/marionette-tg/)
[![Tests](https://github.com/kpdyer/marionette/actions/workflows/ci.yml/badge.svg)](https://github.com/kpdyer/marionette/actions/workflows/ci.yml)

Marionette forwards TCP streams from a local application to a backend service.
A format is a `.mar` file that tells the client and server how to exchange
data. You can use its small domain-specific language to change the order,
timing and shape of messages without changing the application.

## Install

Use Python 3.10 or later. For the latest CLI features, install the source
in a virtual environment. Skip the first two commands if you're already in a checkout.

```bash
git clone https://github.com/kpdyer/marionette.git
cd marionette
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

For the [published release](https://pypi.org/project/marionette-tg/), run
`python -m pip install marionette-tg` in a virtual environment. Both installs
provide `marionette_client` and `marionette_server`. Check `marionette_client --help`
for available options. Older releases may lack the demo and offline checks.

## Quick start

To send an HTTP request through the proxy, run the demo in one terminal.

```bash
python -m marionette.demo
```

The demo starts the client, server and a test page on `127.0.0.1`. It sends
a request through the proxy, checks the status and response body, then exits.
Look for these last two lines.

```text
HTTP 200 OK
Hello from Marionette!
```

The [`dummy` format](marionette/formats/20150701/dummy.mar) needs TCP port
8082. The OS chooses the other two ports. The demo ignores local config files
and disables automatic updates. To check your own settings, use `--check`.

### Check the setup offline

```bash
marionette_client --list-formats
marionette_server --check --format dummy
marionette_client --check --format dummy
```

Each check loads the format and prints the config path and endpoints.
Compare the client's last three lines with these defaults.

```text
Format: dummy (20150701)
Listen: tcp://127.0.0.1:8079
Server: tcp://127.0.0.1:8082
```

The checks don't open sockets, contact the backend or check for updates.

If you used `--version` to list formats in an older release, switch to
`--list-formats`. The `--version` flag now prints the program version.

### Send a local request

To run each component yourself, use the bundled settings. All three listeners
use `127.0.0.1`. The client and backend use fixed ports in this walkthrough.

```text
curl  →  Marionette client  →  Marionette server  →  HTTP backend
              :8079                 :8082               :8081
           --client_port        set by dummy         --proxy_port
```

Use a separate terminal for each step. Start in the same directory and run
`. .venv/bin/activate` in each terminal. Leave each service running while
you start the next.

In the first terminal, serve a test page from a temporary directory.
Only that directory is available over the loopback connection.

```bash
demo=$(mktemp -d)
printf 'Hello from Marionette!\n' > "$demo/index.html"
python -m http.server 8081 --bind 127.0.0.1 --directory "$demo"
```

In the second terminal, start the server and wait for
`Server listening on 127.0.0.1:8082`.

```bash
marionette_server --format dummy
```

In the third terminal, start the client and wait for
`Client listening on 127.0.0.1:8079`.

```bash
marionette_client --format dummy
```

In the fourth terminal, request the page through the client.

```bash
curl --noproxy '*' --fail --show-error --silent --max-time 10 http://127.0.0.1:8079/
```

Expect `Hello from Marionette!` and a `GET /` entry in the first terminal.
Stop the client, server and HTTP backend with Ctrl+C in their terminals.
In the first terminal, run `rm "$demo/index.html" && rmdir "$demo"` to remove the test page.

## Configure the proxy

Both commands read [`marionette.conf`](marionette/marionette.conf). Use
`--config FILE` to select a complete file. Command-line options override that
file for one run. To try a different client port from a checkout, run

```bash
marionette_client --config marionette/marionette.conf --client_port 9079 --check
```

Without `--config`, Marionette searches the current directory, Python's
`sys.prefix`, `/etc`, then the package directory. At each location it checks
`marionette.conf` first and `marionette/marionette.conf` second. The first file wins.

| Setting | Option | Bundled value | Purpose |
| --- | --- | --- | --- |
| `general.format` | `--format` | `dummy` | Format name on both sides. The client can select `NAME:VERSION`. |
| `client.client_ip` | `--client_ip` | `127.0.0.1` | Address where applications reach the client. |
| `client.client_port` | `--client_port` | `8079` | Client's local TCP port. |
| `server.server_ip` | `--server_ip` | `127.0.0.1` | Server's bind address, or the address the client connects to. |
| `server.proxy_ip` | `--proxy_ip` | `127.0.0.1` | Backend host the server connects to. |
| `server.proxy_port` | `--proxy_port` | `8081` | Backend TCP port. |
| `general.debug` | `--debug` | `false` | Enable Twisted logs. |
| `general.autoupdate` | | `false` | Check for format packages at startup. |
| `general.update_server` | | `52.1.141.212` | Update host. The updater uses plain HTTP. |

## Troubleshooting

### Command not found

Activate the environment where you installed Marionette. Run
`python -m pip show marionette-tg` to check the installation.

### Unknown format or version

Copy a name from `--list-formats` and omit the `.mar` extension. The
[format guide](marionette/formats/README.md) explains how to select a version.

### Port already in use

If the demo reports a conflict on 8082, stop any previous demo server you
started. If you're running the commands separately, use `--check` to compare
the listener and backend ports.

For example, `http_simple_blocking` listens on 8081. If the backend runs on
the same host, move it to another port and pass that port to the server
with `--proxy_port`.

### Request timed out

Try the backend directly at `http://127.0.0.1:8081/`. Check that both sides
use the same format and restart the client after the server is listening.
Add `--debug` for connection logs.

## Explore and contribute

- [Inspect formats and try the examples](examples/README.md).
- [Read and write a versioned format](marionette/formats/README.md).
- [Follow a request through the code](marionette/README.md).
- [Implement a plugin action](marionette/plugins/README.md).

After installing from source, run the tests from the repository root.
The demo test makes a loopback request and checks that all three ports are released.

```bash
python -m pip install pytest
python -m pytest marionette/tests examples/tests --ignore=marionette/tests/test_probe.py --ignore=marionette/tests/test_cli.py
```

## Related projects

- [fteproxy](https://github.com/kpdyer/fteproxy): single-format TCP proxy built on `libfte` 0.4.x.
- [libfte](https://github.com/kpdyer/libfte): format-transforming encryption library (note Marionette currently pins `fte>=0.3.0,<0.4`, so install it in a separate virtual environment from `fte` 0.4.x consumers).
- [bijectioneer](https://github.com/kpdyer/bijectioneer): integer ranking and unranking for regexes and context-free grammars.
- [regex2dfa](https://github.com/kpdyer/regex2dfa): regex-to-minimized-DFA compiler in AT&T FST format.
- [libffx](https://github.com/kpdyer/libffx): NIST SP 800-38G FF1 format-preserving encryption library.

## Papers

- [Protocol Misidentification Made Easy with Format-Transforming Encryption](https://kpdyer.com/publications/ccs2013-fte.pdf)
- [Marionette: A Programmable Network Traffic Obfuscation System](https://kpdyer.com/publications/usenix2015-marionette.pdf)

[MIT license](LICENSE) · [Security policy](SECURITY.md)
