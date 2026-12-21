#!/usr/bin/env python3
"""Compare the states, transitions and actions declared in .mar files offline."""

import argparse
from pathlib import Path
import sys


class TrafficAnalyzer:
    """Summarize the source file before the loader generates additional actions."""

    def __init__(self, selection):
        from marionette import dsl
        from marionette.format_validator import validate_format

        name, version, path = dsl.resolve_format(selection)
        self.label = f'{name}:{version}'
        model = dsl.parse(Path(path).read_text(encoding='utf-8'))
        validate_format(model)
        self.transitions = model.get_transitions()
        self.states = sorted({state for t in self.transitions for state in (t.get_src(), t.get_dst())})
        self.actions = model.get_action_blocks()
        self.async_count = sum(a.get_method() in ('send_async', 'recv_async') for a in self.actions)
        lengths = (str(a.get_args()[1]) for a in self.actions if a.get_module() == 'fte' and len(a.get_args()) >= 2)
        self.lengths = ', '.join(dict.fromkeys(lengths)) or 'N/A'

    def print_report(self):
        print(f'Format: {self.label}')
        print(f'States: {len(self.states)} ({", ".join(self.states)})')
        print(f'Transitions: {len(self.transitions)}')
        print(f'Declared actions: {len(self.actions)}')
        for action in self.actions:
            print(f'  {action.get_name()}: {action.get_party()} {action.get_module()}.{action.get_method()}')
        print(f'Async actions: {self.async_count}')
        print(f'FTE msg_len values: {self.lengths}')


def compare_formats(reports):
    width = max(len(report.label) for report in reports)
    print(f'{"Format":<{width}}  States  Transitions  Actions  Async  FTE msg_len')
    for report in reports:
        print(f'{report.label:<{width}}  {len(report.states):6}  {len(report.transitions):11}  '
              f'{len(report.actions):7}  {report.async_count:5}  {report.lengths}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--format', '-f', metavar='NAME[:VERSION]', help='inspect one format')
    mode.add_argument('--compare', '-c', metavar='NAMES', help='compare comma-separated formats')
    parser.add_argument('--analyze', '-a', action='store_true', help='include details for each compared format')
    args = parser.parse_args(argv)

    from marionette.format_validator import FormatValidationError

    if args.compare is not None:
        selections = [item.strip() for item in args.compare.split(',')]
        if not all(selections):
            parser.error('--compare requires a comma-separated list of format names')
    elif args.format is not None:
        selections = [args.format]
    else:
        parser.print_help()
        return 0

    reports = []
    for selection in selections:
        try:
            reports.append(TrafficAnalyzer(selection))
        except (OSError, ValueError, FormatValidationError) as error:
            print(f'Cannot inspect {selection!r}: {error}', file=sys.stderr)

    if args.compare and reports:
        compare_formats(reports)
    if not args.compare or args.analyze:
        for report in reports:
            report.print_report()
    return 0 if len(reports) == len(selections) else 1


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.exit(main())
