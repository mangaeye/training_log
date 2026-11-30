import re
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from build_report import hundred_hour_project_markup, render


class HundredHourProjectTests(unittest.TestCase):
    def test_fill_progress_including_partial_hour(self):
        for seconds, expected in (
            (0, (0, 0, 0)),
            (3600, (100, 0, 0)),
            (5400, (100, 50, 0)),
            (7201, (100, 100, 1 / 36)),
            (360000, (100, 100, 100)),
            (363600, (100, 100, 100)),
        ):
            with self.subTest(seconds=seconds):
                markup = hundred_hour_project_markup(seconds)
                fills = [float(value) for value in re.findall(r"--fill: ([0-9.]+)%", markup)]
                self.assertEqual(len(fills), 100)
                for actual, value in zip(fills[:3], expected):
                    self.assertAlmostEqual(actual, value, places=5)
                if seconds >= 360000:
                    self.assertTrue(all(fill == 100 for fill in fills))

    def test_render_shows_total_only_in_manga_panel(self):
        page = render(
            [], 5400,
            generated_at=datetime(2026, 11, 30, 12, tzinfo=ZoneInfo("Australia/Melbourne")),
            derived_data={},
        )
        manga = page.index('<section class="user-panel" data-account="manga">')
        chips = page.index('<section class="user-panel hidden" data-account="chips">')
        card = page.index('<h3>100 hour project</h3>')
        self.assertLess(manga, card)
        self.assertLess(card, chips)
        self.assertEqual(page.count('<h3>100 hour project</h3>'), 1)
        self.assertIn("1 h 30 m 00 s / 100 h", page[manga:chips])
        self.assertIn("1 h 30 m 00 s of 100 hours completed", page[manga:chips])

    def test_grid_positions_start_bottom_left_and_ascend(self):
        markup = hundred_hour_project_markup(37800)
        positions = [
            (int(row), int(column), float(fill))
            for row, column, fill in re.findall(
                r"grid-row: (\d+); grid-column: (\d+); --fill: ([0-9.]+)%", markup
            )
        ]
        self.assertEqual(len(positions), 100)
        self.assertEqual(positions[0], (10, 1, 100))
        self.assertEqual(positions[9], (10, 10, 100))
        self.assertEqual(positions[10], (9, 1, 50))
        self.assertEqual(positions[99], (1, 10, 0))


if __name__ == "__main__":
    unittest.main()
