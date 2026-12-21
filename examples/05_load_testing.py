#!/usr/bin/env python3
"""Measure local format loading time with simulated requests. No network traffic is sent."""

import argparse
from pathlib import Path
import math
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

SIMULATED_BYTES = 1024


class LoadTestResult:
    """Track load times and the data volume assumed by the simulation."""

    def __init__(self):
        self.successful_requests = 0
        self.failed_requests = 0
        self.latencies = []
        self.throughput_bytes = 0
        self.start_time = None
        self.end_time = None

    def add_result(self, success, latency, bytes_transferred):
        if success:
            self.successful_requests += 1
            self.latencies.append(latency)
            self.throughput_bytes += bytes_transferred
        else:
            self.failed_requests += 1

    def get_stats(self):
        duration = 0.0
        if self.start_time is not None and self.end_time is not None:
            duration = self.end_time - self.start_time
        total = self.successful_requests + self.failed_requests
        times = sorted(self.latencies) or [0.0]
        return {
            'total_requests': total,
            'successful_requests': self.successful_requests,
            'failed_requests': self.failed_requests,
            'success_rate': self.successful_requests / total * 100 if total else 0.0,
            'avg_latency': statistics.mean(times),
            'min_latency': times[0],
            'max_latency': times[-1],
            'p95_latency': times[math.ceil(len(times) * 0.95) - 1],
            'throughput_mbps': self.throughput_bytes * 8 / duration / 1_000_000 if duration > 0 else 0.0,
            'duration': duration,
        }


def run_load_test(format_name, num_connections, duration_seconds):
    from marionette import dsl

    name, version, path = dsl.resolve_format(format_name)
    print(f"Offline format loading: {name}:{version}")
    print(f"Simulated clients: {num_connections}   Duration: {duration_seconds} s   No network traffic is sent.", flush=True)

    result = LoadTestResult()
    result.start_time = time.perf_counter()
    deadline = result.start_time + duration_seconds
    lock = threading.Lock()
    stop = threading.Event()

    def worker():
        while True:
            # The DSL uses a shared lexer and parser. Exclude queueing from the load time.
            with lock:
                start = time.perf_counter()
                if start >= deadline or stop.is_set():
                    return
                try:
                    dsl.load('client', name, path)
                except Exception as error:
                    print(f"Cannot load {name}:{version}: {str(error) or type(error).__name__}", file=sys.stderr)
                    result.add_result(False, 0, 0)
                    stop.set()
                    return
                result.add_result(True, time.perf_counter() - start, SIMULATED_BYTES)
            stop.wait(min(0.1, deadline - time.perf_counter()))

    with ThreadPoolExecutor(max_workers=num_connections) as pool:
        try:
            workers = [pool.submit(worker) for _ in range(num_connections)]
            for future in workers:
                future.result()
        finally:
            stop.set()

    result.end_time = time.perf_counter()
    stats = result.get_stats()
    print(f"Loads: {stats['successful_requests']} succeeded, {stats['failed_requests']} failed")
    if stats['successful_requests']:
        print(f"Load time (ms): mean {stats['avg_latency'] * 1000:.2f}, "
              f"p95 {stats['p95_latency'] * 1000:.2f}, "
              f"min {stats['min_latency'] * 1000:.2f}, max {stats['max_latency'] * 1000:.2f}")
        print(f"Simulated throughput ({SIMULATED_BYTES} bytes per load): {stats['throughput_mbps']:.2f} Mbps")
    print(f"Elapsed: {stats['duration']:.2f} seconds")
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--format', '-f', default='dummy', metavar='NAME[:VERSION]',
                        help='installed format to load (default: dummy)')
    parser.add_argument('--connections', '-c', type=int, default=10,
                        help='simulated clients sharing one parser (default: 10)')
    parser.add_argument('--duration', '-d', type=int, default=30,
                        help='test duration in seconds (default: 30)')
    args = parser.parse_args()
    if args.connections < 1 or args.duration < 1:
        parser.error('--connections and --duration must be positive integers')
    try:
        stats = run_load_test(args.format, args.connections, args.duration)
    except KeyboardInterrupt:
        sys.exit(130)
    except ValueError as error:
        parser.error(str(error))
    if stats['failed_requests']:
        sys.exit(1)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
