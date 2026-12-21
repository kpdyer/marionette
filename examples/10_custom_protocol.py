#!/usr/bin/env python3
"""Create and check protocol templates offline.

    python examples/10_custom_protocol.py --create-format chat
    python examples/10_custom_protocol.py --test-format chat_protocol.mar
    python examples/10_custom_protocol.py --test-format dummy

Checks cover syntax and transitions. They don't run plugins or open connections.
"""

import argparse
from pathlib import Path
import sys


CHAT_PROTOCOL_FORMAT = '''# One message, an acknowledgement and a disconnect
connection(tcp, 9999):
  start      ready      NULL          1.0
  ready      waiting    send_message  1.0
  waiting    closing    recv_message  1.0
  closing    end        disconnect    1.0

action send_message:
  client fte.send("^MSG:[a-zA-Z0-9 ]+$", 256)

action recv_message:
  server fte.send("^ACK:[a-zA-Z0-9 ]+$", 256)

action disconnect:
  client io.puts("BYE")
'''

FILE_TRANSFER_FORMAT = '''# Each chunk gets a reply before the next decision.
# The pattern describes the checksum field without verifying its value.
connection(tcp, 8888):
  start      ready      NULL           1.0
  ready      waiting    send_chunk     1.0
  waiting    decide     send_checksum  1.0
  decide     waiting    send_chunk     0.8
  decide     end        transfer_done  0.2

action send_chunk:
  client fte.send("^CHUNK:[0-9]+:[a-zA-Z0-9+/=]+$", 1024)

action send_checksum:
  server fte.send("^CHECKSUM:[a-f0-9]+$", 128)

action transfer_done:
  client io.puts("DONE")
'''

TEMPLATES = {
    'chat': ('chat_protocol', CHAT_PROTOCOL_FORMAT),
    'file-transfer': ('file_transfer', FILE_TRANSFER_FORMAT),
}


def create_format_file(format_name, format_content, output_dir='.'):
    """Write a new template without replacing an existing file."""
    path = Path(output_dir) / f"{format_name}.mar"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as output:
        output.write(format_content)
    print(f"Created {path}")
    return path


def test_format(selection):
    """Check a local file or a single version of an installed format."""
    from marionette import dsl
    from marionette.format_validator import FormatValidationError, validate_format

    path = Path(selection)
    try:
        if not (path.exists() or path.is_absolute() or path.suffix == '.mar'):
            _, _, filename = dsl.resolve_format(selection)
            path = Path(filename)
        model = dsl.parse(path.read_text(encoding='utf-8'))
        validate_format(model)
    except OSError as error:
        print(error, file=sys.stderr)
        return False
    except (FormatValidationError, ValueError) as error:
        print(f"{path}: {error}", file=sys.stderr)
        return False

    print(f"{path} passed structural checks "
          f"({len(model.get_transitions())} transitions, {len(model.get_action_blocks())} actions).")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--create-format', '-c', choices=TEMPLATES, help='Write a new .mar template')
    mode.add_argument('--test-format', '-t', metavar='PATH_OR_NAME', help='Check a file or installed NAME[:VERSION]')
    parser.add_argument('--output-dir', '-o', default='.', help='Directory for new templates (default: current directory)')
    args = parser.parse_args()

    if args.create_format:
        try:
            create_format_file(*TEMPLATES[args.create_format], args.output_dir)
        except FileExistsError as error:
            sys.exit(f"{error.filename} already exists. Choose a different --output-dir.")
        except OSError as error:
            sys.exit(str(error))
    elif args.test_format is not None:
        if not test_format(args.test_format):
            sys.exit(1)
    else:
        for name, content in TEMPLATES.values():
            print(f"{name}.mar\n{content}")
        print(__doc__)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
