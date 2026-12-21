#!/usr/bin/env python3
"""Inspect error transitions and conditional actions in installed formats offline."""

import argparse
from pathlib import Path
import sys


def inspect_format(selection):
    """Read the declared transitions and actions before the loader adds receivers."""
    from marionette import dsl
    from marionette.format_validator import validate_format

    name, version, path = dsl.resolve_format(selection)
    model = dsl.parse(Path(path).read_text(encoding='utf-8'))
    validate_format(model)
    errors = [t for t in model.get_transitions() if t.is_error_transition()]
    conditional = sum(a.get_regex_match_incoming() is not None for a in model.get_action_blocks())
    return f'{name}:{version}', errors, conditional


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--format', '-f', metavar='NAME[:VERSION]', help='inspect one format')
    mode.add_argument('--list', '-l', action='store_true', help='list versions that declare error transitions')
    args = parser.parse_args(argv)

    from marionette.format_validator import FormatValidationError

    if args.list:
        from marionette import dsl

        selections = sorted(dsl.list_mar_files('client'))
        print('Formats with error transitions')
    elif args.format is not None:
        selections = [args.format]
    else:
        parser.print_help()
        return 0

    status = 0
    for selection in selections:
        try:
            label, errors, conditional = inspect_format(selection)
        except (OSError, ValueError, FormatValidationError) as error:
            print(f'Cannot inspect {selection!r}: {error}', file=sys.stderr)
            status = 1
            continue
        if args.list:
            if errors:
                print(label)
            continue

        print(f'Format: {label}')
        print(f'Error transitions: {len(errors)}')
        for transition in errors:
            print(f'  {transition.get_src()} -> {transition.get_dst()}')
        print(f'Conditional actions: {conditional}')
    return status


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.exit(main())
