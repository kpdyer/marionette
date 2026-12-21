# Marionette

Marionette forwards TCP streams from a local application to a backend service.
The client and server follow a programmable traffic pattern defined in a
`.mar` file. The package includes both commands and a collection of formats.

## Install and try it

Use Python 3.10 or later. In a POSIX shell, run

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install marionette-tg
python -m marionette.demo
```

The demo starts a client, a server and a test page on `127.0.0.1`.
It sends one HTTP request through the proxy, verifies the reply, then exits.
The `dummy` format needs TCP port 8082. The OS picks the other two ports.

A successful run ends with

```text
HTTP 200 OK
Hello from Marionette!
```

## Check your own configuration

The demo ignores local configuration. To see which settings the commands
will use, run these offline checks.

```bash
marionette_client --list-formats
marionette_server --check --format dummy
marionette_client --check --format dummy
```

With the bundled defaults, the client listens on 8079, the server listens on
8082 and the server forwards connections to a backend on 8081. Use
`--config FILE` to check a different configuration.

## Learn more

- [Run the client and server separately](https://github.com/kpdyer/marionette#send-a-local-request)
- [Configuration and troubleshooting](https://github.com/kpdyer/marionette#configure-the-proxy)
- [Format syntax and versions](https://github.com/kpdyer/marionette/blob/master/marionette/formats/README.md)
- [Examples from the source checkout](https://github.com/kpdyer/marionette/blob/master/examples/README.md)
- [Research papers](https://github.com/kpdyer/marionette#papers) and [MIT license](https://github.com/kpdyer/marionette/blob/master/LICENSE)
