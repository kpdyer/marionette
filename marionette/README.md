# How Marionette works

Start with the [quick start](../README.md#quick-start) to run the proxy. To trace a request
through the code, follow the [dummy format](formats/20150701/dummy.mar).
A **stream** represents one application connection. Several streams can share
one **channel** between the Marionette client and server.

## Follow a request

The [demo](demo.py) runs both ends of the proxy and an HTTP backend on one
Twisted reactor. It uses the same [TCP handlers](proxy.py) as the two commands.

1. `ProxyClient` accepts a local TCP connection.
   [`Client.start_new_stream()`](client.py) assigns it a stream ID.
   Each call to `MarionetteStream.push()` queues bytes under that ID in
   [`BufferOutgoing`](multiplexer.py).
2. When the format calls for a send, the [FTE plugin](plugins/_fte.py) asks
   `BufferOutgoing.pop()` for a [`Cell`](record_layer.py). The cell carries
   the payload, stream ID and sequence number. The plugin encodes the cell
   and writes it to the [channel](channel.py).
3. The receiving plugin decodes the data. [`BufferIncoming`](multiplexer.py)
   waits for complete cells and delivers them in sequence for each stream.
   [`Server.process_cell()`](server.py) creates a handler for the first normal
   cell on each stream. `ProxyServer` connects to the backend and queues
   incoming data until the connection is ready.
4. Replies take the reverse path. `Client.process_cell()` uses the stream ID
   to return the payload to the original connection. When that connection
   closes, the outgoing buffer drains queued data before sending `END_OF_STREAM`.

See the tests for [partial cells](tests/test_record_layer.py) and
[stream termination](tests/test_multiplexer.py).

## Follow a format

- [`dsl.py`](dsl.py) finds and parses `.mar` files. For one installed file,
  `dsl.resolve_format("dummy")` returns the name, version and path. By default, the client
  picks the latest matching version and the server loads all matching versions.
  `load()` calls the [validator](format_validator.py) before building a state
  machine for each file.
- [`driver.py`](driver.py) schedules work on the Twisted reactor.
  [`Executable`](executable.py) groups the state machines by `model_uuid`
  and runs one per distinct ID on the accepted channel. The ID comes from the
  format text, so editing a file can change its ID even if its version stays the same.
- [`PIOA`](executables/pioa.py) advances through the states. On each transition
  it selects [actions](action.py) for the local side and calls the corresponding
  [plugin](plugins/README.md) with the channel, model state and action arguments.

See the tests for [format validation](tests/test_format_validator.py) and
[client version changes](tests/test_model_swapping.py).

## Configuration and updates

[`cli.py`](cli.py) handles command-line options and startup checks.
[`conf.py`](conf.py) reads `marionette.conf` and caches the settings.
`conf.set()` changes the running process only. The [default configuration](marionette.conf)
disables automatic updates. When enabled, the [updater](updater.py) reads
`manifest.txt` at startup, one package name per line. For each missing package,
it downloads `<name>.tar.gz` over plain HTTP. The updater accepts one directory
name per package and installs regular files and directories into
`formats/<name>/` only after the entire archive has been unpacked. Leave updates
disabled on untrusted networks. The HTTP transport does not authenticate the
update source.
