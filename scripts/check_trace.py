"""Validate the pilot's non-secret event stream. No memory images are collected."""
import csv
from pathlib import Path
import sys

FIELDS = ['stage', 'event', 'calls', 'heap_used_bytes', 'peak_rss_kib',
          'gc_count', 'native_sessions', 'elapsed_ns']
EVENTS = ['baseline', 'open', 'batch_midpoint', 'operations_complete',
          'closed', 'gc_requested', 'after_load']


def validate(path, backend, calls):
    with Path(path).open(encoding='utf-8', newline='') as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected trace schema")
        rows = list(reader)
    if len(rows) != 7:
        raise ValueError("Expected seven checkpoints")
    previous = -1
    for i, row in enumerate(rows):
        if None in row or row['stage'] != f'T{i}' or row['event'] != EVENTS[i]:
            raise ValueError("Missing or out-of-order event")
        values = [int(row[k]) for k in FIELDS[2:]]
        if any(v < 0 for v in values) or values[-1] < previous:
            raise ValueError("Invalid counter or timestamp")
        previous = values[-1]
        if int(row['calls']) != [0, 0, calls // 2, calls, calls, calls, calls][i]:
            raise ValueError("Operation count mismatch")
        expected = int(backend == 'HANDLE' and 1 <= i <= 3)
        if int(row['native_sessions']) != expected:
            raise ValueError("Unexpected native session count")
    return rows


if __name__ == '__main__':
    validate(sys.argv[1], sys.argv[2], int(sys.argv[3]))
