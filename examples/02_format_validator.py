#!/usr/bin/env python3
"""List installed formats or load them offline for both client and server."""

import argparse
from pathlib import Path
import sys


def list_formats():
    from marionette import dsl

    formats = sorted(dsl.list_mar_files('client'))
    print(*formats, sep='\n')
    print(f"\n{len(formats)} installed format versions")


def validate_format(format_name, verbose=False):
    """Load the same file on both sides, including generated actions."""
    from marionette import dsl

    try:
        name, version, path = dsl.resolve_format(format_name)
    except ValueError as error:
        print(error, file=sys.stderr)
        return False

    print(f"Checking {name}:{version}")
    valid = True
    for party in ('client', 'server'):
        try:
            model = dsl.load(party, name, path)
        except Exception as error:
            print(f"{name}:{version} ({party}): {str(error) or type(error).__name__}", file=sys.stderr)
            valid = False
        else:
            if verbose:
                print(f"  {party} states: {', '.join(model.states_)}")

    if valid:
        print("Format validation passed!")
    return valid


def validate_all_formats(verbose=False):
    """Load the latest version of each distinct name."""
    from marionette import dsl

    names = {selection.rsplit(':', 1)[0] for selection in dsl.list_mar_files('client')}
    passed = sum(validate_format(name, verbose) for name in sorted(names))
    print(f"Results: {passed} passed, {len(names) - passed} failed")
    return passed == len(names)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('format', nargs='?', metavar='NAME[:VERSION]', help='check one installed format')
    mode.add_argument('--all', '-a', action='store_true', help='check the latest version of every name')
    parser.add_argument('--verbose', '-v', action='store_true', help='show states for each side')
    args = parser.parse_args()
    if args.all:
        return 0 if validate_all_formats(args.verbose) else 1
    if args.format is not None:
        return 0 if validate_format(args.format, args.verbose) else 1
    list_formats()
    return 0


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.exit(main())
