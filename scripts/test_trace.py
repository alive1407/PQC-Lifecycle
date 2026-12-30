import csv
import tempfile
import unittest
from pathlib import Path
from check_trace import EVENTS, FIELDS, validate


class TraceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'dummy.csv'
        self.rows = [[f'T{i}', e, n, 42, 42, 0, int(1 <= i <= 3), i]
                     for i, (e, n) in enumerate(zip(EVENTS, [0, 0, 50, 100, 100, 100, 100]))]

    def save(self):
        with self.path.open('w', newline='') as f:
            csv.writer(f).writerows([FIELDS, *self.rows])

    def test_positive_and_empty_registry(self):
        self.save()
        validate(self.path, 'HANDLE', 100)
        with self.assertRaises(ValueError):
            validate(self.path, 'BYTES', 100)
        for row in self.rows:
            row[6] = 0
        self.save()
        validate(self.path, 'BYTES', 100)

    def test_missing(self):
        self.rows.pop(2)
        self.save()
        with self.assertRaises(ValueError):
            validate(self.path, 'HANDLE', 100)

    def test_open_after_close(self):
        self.rows[4][6] = 1
        self.save()
        with self.assertRaises(ValueError):
            validate(self.path, 'HANDLE', 100)


if __name__ == '__main__':
    unittest.main()
