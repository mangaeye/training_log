import re
import unittest
from datetime import date, datetime
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

from build_report import fetch_hundred_hour_project_seconds, hundred_hour_project_markup, render


class HundredHourProjectTests(unittest.TestCase):
    def test_project_total_uses_moving_duration(self):
        connection = MagicMock()
        cursor = MagicMock()
        cursor.__enter__.return_value = cursor
        cursor.fetchone.return_value = (5400,)
        connection.cursor.return_value = cursor

        total = fetch_hundred_hour_project_seconds(connection, date(2026, 12, 1))

        query = cursor.execute.call_args.args[0]
        self.assertIn("a.moving_duration_seconds", query)
        self.assertNotIn("elapsed_duration_seconds", query)
        self.assertEqual(total, 5400)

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
                markup = hundred_hour_project_markup(seconds, date(2026, 11, 30))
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
        self.assertNotIn("1 h 30 m 00 s / 100 h", page[manga:chips])
        self.assertIn("1 h 30 m 00 s of 100 hours completed", page[manga:chips])
        self.assertIn("<span>Start: 30 Nov 2026</span><span>Est: 04 Feb 2027</span>", page[manga:chips])

    def test_grid_positions_start_bottom_left_and_ascend(self):
        markup = hundred_hour_project_markup(37800, date(2026, 11, 30))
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

    def test_completion_estimate_uses_inclusive_calendar_days(self):
        markup = hundred_hour_project_markup(10 * 3600, date(2026, 12, 9))
        self.assertIn("Est: 09 Mar 2027", markup)

        markup = hundred_hour_project_markup(3600, date(2026, 11, 30))
        self.assertIn("Est: 09 Mar 2027", markup)

    def test_estimate_before_start_without_time_and_after_goal(self):
        markup = hundred_hour_project_markup(0, date(2026, 11, 29))
        self.assertIn("available after the project starts", markup)
        markup = hundred_hour_project_markup(0, date(2026, 11, 30))
        self.assertIn("not yet available (no time recorded)", markup)
        markup = hundred_hour_project_markup(100 * 3600, date(2026, 11, 30))
        self.assertIn("100-hour goal completed", markup)
        markup = hundred_hour_project_markup(1, date(2026, 12, 10))
        self.assertIn("beyond year 9999", markup)


if __name__ == "__main__":
    unittest.main()
