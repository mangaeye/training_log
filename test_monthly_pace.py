import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import build_report


def write_detail(root, day, activity_id, duration, interval=1):
    directory = root / "garmin_details" / "manga" / day
    directory.mkdir(parents=True, exist_ok=True)
    descriptors = [
        "directTimestamp", "directHeartRate", "directSpeed",
        "directDoubleCadence", "sumDuration",
    ]
    samples = [
        {"metrics": [second * 1000, 90 if second < 600 else 150, 10 / 3, 160, second]}
        for second in range(0, duration + 1, interval)
    ]
    (directory / f"{activity_id}.json").write_text(json.dumps({
        "metricDescriptors": [{"key": key} for key in descriptors],
        "activityDetailMetrics": samples,
    }))


class MonthlyPaceTests(unittest.TestCase):
    def test_filters_runs_and_warmup_and_groups_months(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_detail(root, "2025-12-31", "old", 1202)
            write_detail(root, "2026-01-03", "short", 1200)
            write_detail(root, "2026-01-04", "jan", 1202, interval=2)
            write_detail(root, "2026-02-01", "feb", 1201)
            write_detail(root, "2026-02-02", "walk", 1201)
            write_detail(root, "2027-01-01", "future", 1201)
            points = build_report.local_annual_pace_points(
                root,
                monthly_activity_types={
                    "short": "running", "jan": "running", "feb": "running",
                    "walk": "walking",
                },
                through_date=date(2026, 12, 31),
            )["manga"]
        self.assertEqual(set(points), {"2026-01", "2026-02"})
        for month in points.values():
            self.assertEqual(len(month), 1)
            self.assertEqual(month[0][0], 151.5)
            self.assertAlmostEqual(month[0][1], 300)

    def test_unclassified_local_activity_fails_explicitly(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_detail(root, "2026-01-01", "unknown", 1201)
            with self.assertRaisesRegex(ValueError, "No activity type found"):
                build_report.local_annual_pace_points(root, monthly_activity_types={})

    def test_heart_rate_is_shifted_by_ten_seconds(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_detail(root, "2026-01-01", "run", 1201)
            detail_file = root / "garmin_details" / "manga" / "2026-01-01" / "run.json"
            details = json.loads(detail_file.read_text())
            for sample in details["activityDetailMetrics"]:
                second = sample["metrics"][4]
                sample["metrics"][1] = 120 if second < 610 else 150
            detail_file.write_text(json.dumps(details))
            points = build_report.local_annual_pace_points(
                root, lag_seconds=10, monthly_activity_types={"run": "running"}
            )["manga"]["2026-01"]
        self.assertEqual([point[0] for point in points], [151.5])

    def test_monthly_chart_is_opt_in_and_only_in_manga_panel(self):
        generated = datetime(2026, 12, 15, tzinfo=ZoneInfo("Australia/Melbourne"))
        published = build_report.render([], 0, generated_at=generated)
        local = build_report.render(
            [], 0, generated_at=generated, monthly_pace_points={"2026-01": [(151.5, 300)]}
        )
        self.assertNotIn("Monthly Pace vs Heart Rate", published)
        manga, chips = local.split('<section class="user-panel hidden" data-account="chips">')
        self.assertIn("Monthly Pace vs Heart Rate", manga)
        self.assertNotIn("Monthly Pace vs Heart Rate", chips)

    def test_monthly_chart_uses_month_labels(self):
        zones = [{"sport": "RUNNING", "maxHeartRateUsed": 200, **{
            f"zone{index}Floor": 90 + index * 10 for index in range(1, 6)
        }}]
        markup = build_report.pace_by_hr_markup(
            [], date(2026, 12, 15), zones, {"2026-01": [(151.5, 300)]},
            series_definitions=[("2026-01", "2026-01", "#000000")],
            series_period="month",
        )
        self.assertIn("2026-01", markup)
        self.assertIn("heart rate by month", markup)

    def test_private_chart_cannot_be_written_to_published_output(self):
        with patch("sys.argv", ["build_report.py", "--local-monthly-pace"]):
            with self.assertRaises(SystemExit) as result:
                build_report.main()
        self.assertEqual(result.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
