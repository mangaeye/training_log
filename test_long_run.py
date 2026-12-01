import unittest
from datetime import date

from build_report import long_run_markup


class LongRunTests(unittest.TestCase):
    def test_progress_starts_on_december_first(self):
        rows = [
            (date(2026, 11, 30), None, None, None, 10000),
            (date(2026, 12, 1), None, None, None, 2000),
        ]
        markup = long_run_markup(rows, date(2026, 12, 1), "manga", {}, {})

        self.assertIn("<dt>Start date</dt><dd>Tue 01 Dec 2026</dd>", markup)
        self.assertIn("<dt>Km completed</dt><dd>2.0 km</dd>", markup)


if __name__ == "__main__":
    unittest.main()
