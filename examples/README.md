# Marionette examples

For a complete local request, run `python -m marionette.demo`. The
[quick start](../README.md#quick-start) also shows how to run each service
separately. The scripts below need a source checkout. Run them from the
repository root with the virtual environment active.

## Inspect a format offline

Start with [`dummy`](../marionette/formats/20150701/dummy.mar). These
commands read local files without opening sockets.

```bash
python examples/02_format_validator.py --verbose dummy
python examples/08_traffic_shaping.py --format dummy
python examples/09_format_comparison.py --format dummy
```

- [Example 02](02_format_validator.py) loads the same version on both sides.
  Look for `Format validation passed!`.
- [Example 08](08_traffic_shaping.py) shows the **three actions in the file**.
- [Example 09](09_format_comparison.py) shows **six actions in the client model**.
  The loader adds a matching receive action for each send.

Use a name from `marionette_client --list-formats`. Omit the version for the
latest one. To compare the declarations in two versions, run

```bash
python examples/08_traffic_shaping.py --compare http_simple_blocking:20150701,http_simple_blocking:20150702
```

[Example 06](06_active_probing_resistance.py) counts error transitions and
conditional actions. Run `python examples/06_active_probing_resistance.py --format dummy`
to see a format with neither.

To load the latest version of every name, run
`python examples/02_format_validator.py --all`. It exits with status 1 if any
check fails. With `fte` 0.3.0, `smb_simple_nonblocking` raises
`LanguageIsEmptySetException`. Example 09 reports skipped models on stderr.

## Read and check a template

[Example 03](03_custom_format.py) prints three templates and a short syntax
guide. Add `--parse` to check their syntax, transitions and probabilities.

```bash
python examples/03_custom_format.py --parse
```

Expect `3/3 templates passed structural checks.` To experiment with your own
copy, [example 10](10_custom_protocol.py) writes a template and checks it by path.

```bash
python examples/10_custom_protocol.py --create-format chat --output-dir my-formats
python examples/10_custom_protocol.py --test-format my-formats/chat_protocol.mar
```

The script preserves existing files. You can also use `--create-format file-transfer`
to write `file_transfer.mar`. These checks don't run plugins or test a connection.
See the [format guide](../marionette/formats/README.md) for installation and version rules.

## Explore timing offline

```bash
python examples/05_load_testing.py --format dummy --connections 2 --duration 1
python examples/simulate dummy 10
```

- [Example 05](05_load_testing.py) measures local format load times. Workers
  take turns using the shared parser. The throughput estimate assumes 1,024
  bytes per load.
- [The simulator](simulate) takes a one-way latency in milliseconds. It prints
  its assumptions on stderr and one CSV row on stdout with the format, total
  simulated milliseconds, upstream Mbps and downstream Mbps.

Neither tool measures network throughput. For actual local downloads, see
[`benchmark`](benchmark). It starts the HTTP helper, server and client, then
checks 100 downloads. It defaults to `dummy` and uses ports 18081 and 18079
in addition to the format's port.

## Try the SOCKS4 example locally

[Example 01](01_http_tunnel.py) uses a SOCKS4 backend on port 9081.
The format uses 8081. Stop any previous demo first. Follow the
[manual walkthrough](../README.md#send-a-local-request) to serve the test page,
changing the HTTP server's port to **9080**. Then run each command below
in its own terminal, in order.

```bash
python examples/01_http_tunnel.py backend
python examples/01_http_tunnel.py server
python examples/01_http_tunnel.py client
curl --noproxy '' --socks4 127.0.0.1:8079 --max-time 10 http://127.0.0.1:9080/
```

Expect `Hello from Marionette!`. Use `--socks4` for this numeric address.
With Twisted 26.10.0, `--socks4a` can fail with an `inet_aton` type error.
Stop the services with Ctrl+C.

## Other scripts and limitations

- [Example 04](04_dns_tunnel.py) sketches UDP handling. Its client never registers the response callback.
- [Example 07](07_multi_format_switching.py) changes the displayed format name, but the client reloads its original format.
- [`httpserver`](httpserver) returns numbered strings. [`socksserver`](socksserver)
  runs a SOCKS4 proxy. Both helpers require `--local_port` and listen on all
  interfaces. Use them only on an isolated test network.
