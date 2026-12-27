# Marionette formats

A format is a state machine shared by the client and server. Its `connection`
line sets the transport and port the two processes use to communicate. The application
and backend use separate [TCP ports](../../README.md#configure-the-proxy).

## Find and check a format

```bash
marionette_client --list-formats
marionette_client --check --format http_simple_blocking:20150701
marionette_server --check --format http_simple_blocking --proxy_port 9081
```

Each line in the list has the form `NAME:VERSION`. The name comes from the
path below a version directory, without `.mar`. For example,
[`20150701/dummy.mar`](20150701/dummy.mar) appears as `dummy:20150701`.
A nested name keeps its directory, as in `ta/amzn_sess`.

- The client selects the latest installed version by default. Add `:VERSION`
  to select a specific version at startup.
- The server loads all installed versions of the name, even if `--format`
  or a shared config includes a version. They must use the same transport and port.
- The checks above use different ports for the format (8081) and backend
  (9081). A check loads the format locally. Only a [round trip](../../README.md#send-a-local-request)
  tests the connection.

## Read a format

The [`dummy` format](20150701/dummy.mar) starts with these transitions.

```text
connection(tcp, 8082):
  start      handshake  NULL               1.0
  handshake  upstream   upstream_handshake 1.0
  upstream   downstream upstream_async     1.0
  downstream upstream   downstream_async   1.0
```

Each row gives the current state, next state, action block and probability, in that order.
The first row moves to `handshake` without running an action (`NULL`).
The next runs the block below. The last two rows repeat indefinitely.

```text
action upstream_handshake:
  client fte.send("^.*$", 128)
```

The first word in an action identifies the party. The remaining expression
calls a plugin. The loader adds the corresponding receive action on the other
side for `fte.send`, `fte.send_async`, `tg.send` and `io.puts`.

A block can contain several actions. The runtime tries them in order and
stops at the first success. An optional `if regex_match_incoming(pattern)`
condition limits an action to matching input.

| Action | What it does |
| --- | --- |
| [`fte.send(regex, msg_len)`](../plugins/_fte.py) | Encode and send a cell using format-transforming encryption. |
| [`fte.send_async(regex, msg_len)`](../plugins/_fte.py) | Send when data is available and let the model advance. |
| [`tg.send(grammar_name)`](../plugins/_tg.py) | Generate a message from a template grammar. |
| [`io.puts(text)`](../plugins/_io.py) | Write a literal string. |
| [`model.sleep(distribution)`](../plugins/_model.py) | Sample a delay from a distribution and pause execution. |
| [`model.spawn(format_name, count)`](../plugins/_model.py) | Run child models and wait for them to finish. |

For a finite exchange, see [`http_simple_blocking`](20150702/http_simple_blocking.mar).
For a new action, see the [plugin guide](../plugins/README.md).

## Write and validate a format

1. In an editable checkout, create `marionette/formats/VERSION/NAME.mar`.
   Use a sortable version directory such as `20150702`.
2. Start at `start`. Use identifiers such as `request` and `response` for
   states. The parser reserves `client` and `server` for action parties.
   Use distinct destinations for branches from the same state. Transitions
   to the same destination overwrite each other at runtime.
3. Give each ordinary transition a probability between 0 and 1. Make the
   outgoing probabilities for a state total 1. An `error` transition handles
   failures separately. If you include `end`, it must be reachable from `start`.
4. Run `--check --format NAME` on both commands. To check template syntax
   and transitions without loading a model, see [example 03](../../examples/README.md#read-and-check-a-template).

Use the same file contents on both sides. Marionette derives the model ID
from the format text. In particular, update
[`20150701/http_probabilistic_blocking.mar`](20150701/http_probabilistic_blocking.mar)
on both sides. The probability fix changed its ID without changing the version.
