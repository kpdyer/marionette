#!/usr/bin/env python3
"""Display example formats or check their structure without running them."""

import argparse
from pathlib import Path
import sys

EXAMPLE_FORMAT = '''
# One request followed by one response
connection(tcp, 9000):
  start      request    NULL        1.0
  request    response   send_msg    1.0
  response   end        recv_msg    1.0

action send_msg:
  client fte.send("^[a-zA-Z0-9]{1,128}$", 128)

action recv_msg:
  server fte.send("^[a-zA-Z0-9]{1,128}$", 128)
'''

# More complex format with probabilistic transitions
PROBABILISTIC_FORMAT = '''
# Probabilistic HTTP Format
# Randomly chooses between different response types

connection(tcp, 8080):
  start      request    NULL         1.0
  request    response   http_get     1.0
  response   ok         http_ok      0.7
  response   missing    http_error   0.3
  ok         end        NULL         1.0
  missing    end        NULL         1.0

action http_get:
  client fte.send("^GET /[a-zA-Z0-9/]* HTTP/1\\.1\\r\\n\\r\\n$", 256)

action http_ok:
  server fte.send("^HTTP/1\\.1 200 OK\\r\\n\\r\\n[a-zA-Z0-9]*$", 512)

action http_error:
  server fte.send("^HTTP/1\\.1 404 Not Found\\r\\n\\r\\n$", 64)
'''

# Format with error handling
ERROR_HANDLING_FORMAT = '''
# HTTP with Active Probing Resistance
# Uses error transitions to handle non-marionette connections

connection(tcp, 8080):
  start       upstream       NULL          1.0
  upstream    downstream     http_request  1.0
  upstream    downstream_err NULL          error
  downstream  end            http_response 1.0
  downstream_err end         http_decoy    1.0

action http_request:
  client fte.send("^GET /[a-zA-Z0-9]* HTTP/1\\.1\\r\\n\\r\\n$", 256)

action http_response:
  server fte.send("^HTTP/1\\.1 200 OK\\r\\n\\r\\n[a-zA-Z0-9]*$", 512)

action http_decoy:
  server io.puts("HTTP/1.1 200 OK\\r\\n\\r\\nHello World!") if regex_match_incoming("^GET / HTTP/1\\.(0|1).*")
  server io.puts("HTTP/1.1 404 Not Found\\r\\n\\r\\n") if regex_match_incoming("^.*")
'''


TEMPLATES = (
    ("Request and response", EXAMPLE_FORMAT),
    ("Probabilistic HTTP", PROBABILISTIC_FORMAT),
    ("Error handling", ERROR_HANDLING_FORMAT),
)


def show_formats():
    """Display example format templates."""
    for index, (name, text) in enumerate(TEMPLATES, 1):
        print(f"{index}. {name}")
        print(text)

    print("""Reading a format
  connection(protocol, port) sets the transport and port.
  Each transition lists the source state, destination state, action block
  and probability (or error). NULL skips the action. Begin at start.
  Reserve client and server for the parties in an action block.

Run with --parse to check the structure of these templates offline.""")


def parse_format(format_string, name="custom"):
    """Parse the DSL and check its transitions without loading plugins."""
    from marionette.dsl import parse
    from marionette.format_validator import validate_format

    try:
        model = parse(format_string)
        validate_format(model)
    except Exception as error:
        print(f"{name}: {str(error) or type(error).__name__}", file=sys.stderr)
        return False

    print(f"{name}: {len(model.get_transitions())} transitions, "
          f"{len(model.get_action_blocks())} actions")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parse', '-p', action='store_true',
                        help='Check syntax and transitions without running the formats')
    args = parser.parse_args()

    if args.parse:
        passed = sum(parse_format(text, name) for name, text in TEMPLATES)
        print(f"{passed}/{len(TEMPLATES)} templates passed structural checks.")
        sys.exit(0 if passed == len(TEMPLATES) else 1)

    show_formats()


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
