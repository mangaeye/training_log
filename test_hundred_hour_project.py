import re
import unittest
from datetime import date, datetime
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

from build_report import fetch_hundred_hour_project_progress, hundred_hour_project_markup, render


class HundredHourProjectTests(unittest.TestCase):
    def test_project_total_uses_moving_duration(self):
        connection = MagicMock()
        cursor = MagicMock()
        cursor.__enter__.return_value = cursor
        cursor.fetchall.return_value = [(date(2026, 11, 30), 3600), (date(2026, 12, 1), 1800)]
        connection.cursor.return_value = cursor

        total, recent, sessions = fetch_hundred_hour_project_progress(connection, date(2026, 12, 7))

        query, parameters = cursor.execute.call_args.args
        self.assertIn("a.moving_duration_seconds", query)
        self.assertNotIn("elapsed_duration_seconds", query)
        self.assertIn("ORDER BY a.start_time", query)
        self.assertEqual(parameters, (
            "manga", "other", "100 hour project", date(2026, 11, 30), date(2026, 12, 7),
        ))
        self.assertEqual(total, 5400)
        self.assertEqual(recent, 1800)
        self.assertEqual(sessions, [(date(2026, 11, 30), 3600), (date(2026, 12, 1), 1800)])

    def test_weekly_session_bars_order_and_proportions(self):
        sessions = [
            (date(2026, 11, 30), 3600),
            (date(2026, 12, 1), 1800),
            (date(2026, 12, 14), 900),
        ]
        markup = hundred_hour_project_markup(6300, date(2026, 12, 14), 900, sessions)
        current = markup.index("<strong>Current Week</strong>")
        previous = markup.index("<strong>Week 50</strong>")
        first = markup.index("<strong>Week 49</strong>")
        self.assertLess(current, previous)
        self.assertLess(previous, first)
        self.assertIn("No sessions recorded this week", markup[previous:first])
        self.assertIn(">1 hr 30 mins</small>", markup[first:])
        self.assertIn("width: 66.6667%", markup[first:])
        self.assertIn("width: 33.3333%", markup[first:])
        self.assertIn("background: #1b6c68", markup[first:])
        self.assertIn("background: #d2691e", markup[first:])
        self.assertIn("30 Nov 2026: 1 hr", markup[first:])
        self.assertIn("01 Dec 2026: 30 mins", markup[first:])
        self.assertIn(">15 mins</small>", markup[current:previous])

    def test_weekly_bars_begin_with_project_start_week(self):
        markup = hundred_hour_project_markup(0, date(2026, 12, 5))
        self.assertEqual(markup.count('class="recent-intensity-week"'), 1)
        self.assertIn("<strong>Current Week</strong>", markup)
        self.assertIn("No sessions yet this week", markup)
        self.assertNotIn("Weekly sessions", hundred_hour_project_markup(0, date(2026, 11, 29)))

    def test_weekly_bars_ignore_zero_and_out_of_range_sessions(self):
        sessions = [
            (date(2026, 11, 29), 3600),
            (date(2026, 11, 30), 0),
            (date(2026, 12, 1), 61),
            (date(2026, 12, 6), 3600),
        ]
        markup = hundred_hour_project_markup(61, date(2026, 12, 5), 61, sessions)
        self.assertIn("01 Dec 2026: 1 min", markup)
        self.assertIn(">1 min</small>", markup)
        self.assertEqual(markup.count('class="zone-segment"'), 1)
        self.assertNotIn("29 Nov 2026", markup)
        self.assertNotIn("06 Dec 2026", markup)

    def test_weekly_times_round_to_nearest_minute(self):
        sessions = [(date(2026, 12, 1), 3590), (date(2026, 12, 2), 90)]
        markup = hundred_hour_project_markup(3680, date(2026, 12, 5), 3680, sessions)
        self.assertIn("01 Dec 2026: 1 hr", markup)
        self.assertIn("02 Dec 2026: 2 mins", markup)
        self.assertIn(">1 hr 1 min</small>", markup)

    def test_recent_completed_square_count(self):
        cases = (
            (0, 0, 0),
            (5400, 1800, 0),
            (9000, 5400, 1),
            (14400, 10800, 3),
            (360000, 3600, 1),
            (363600, 3600, 0),
        )
        for total, recent, count in cases:
            with self.subTest(total=total, recent=recent):
                markup = hundred_hour_project_markup(total, date(2026, 12, 7), recent)
                self.assertIn(
                    f"{count} square{'s' if count != 1 else ''} completed.",
                    markup,
                )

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

    def test_partial_square_tooltip_shows_accrued_and_remaining_time(self):
        for seconds, square_index, expected in (
            (1800, 0, "30 min 00 sec accrued; 30 min 00 sec needed to fill"),
            (5401, 1, "30 min 01 sec accrued; 29 min 59 sec needed to fill"),
            (359999, 99, "59 min 59 sec accrued; 0 min 01 sec needed to fill"),
        ):
            with self.subTest(seconds=seconds):
                markup = hundred_hour_project_markup(seconds, date(2026, 11, 30))
                squares = re.findall(r'<span class="hundred-hour-square"[^>]*>', markup)
                self.assertEqual(len(squares), 100)
                self.assertIn(f'title="{expected}"', squares[square_index])
                self.assertEqual(sum("title=" in square for square in squares), 1)

        for seconds in (0, 3600, 360000, 363600):
            with self.subTest(seconds=seconds):
                markup = hundred_hour_project_markup(seconds, date(2026, 11, 30))
                squares = re.findall(r'<span class="hundred-hour-square"[^>]*>', markup)
                self.assertFalse(any("title=" in square for square in squares))

    def test_render_shows_total_only_in_manga_panel(self):
        page = render(
            [], 5400,
            generated_at=datetime(2026, 11, 30, 12, tzinfo=ZoneInfo("Australia/Melbourne")),
            derived_data={},
            project_recent_seconds=5400,
            project_sessions=[(date(2026, 11, 30), 3600), (date(2026, 11, 30), 1800)],
        )
        manga = page.index('<section class="user-panel" data-account="manga">')
        chips = page.index('<section class="user-panel hidden" data-account="chips">')
        card = page.index('<h3>100 hour project</h3>')
        self.assertLess(manga, card)
        self.assertLess(card, chips)
        self.assertEqual(page.count('<h3>100 hour project</h3>'), 1)
        self.assertNotIn("1 h 30 m 00 s / 100 h", page[manga:chips])
        self.assertIn("1 h 30 m 00 s of 100 hours completed", page[manga:chips])
        self.assertIn("Last 7 days: 1 h 30 m 00 s added. 1 square completed", page[manga:chips])
        self.assertIn("width: 66.6667%", page[manga:chips])
        self.assertIn("width: 33.3333%", page[manga:chips])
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
