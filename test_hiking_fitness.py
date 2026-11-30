import html
import json
import re
import unittest
from datetime import timedelta

from build_report import HIKING_FITNESS_START, hiking_fitness_markup


def chart_config(rows, today):
    markup = hiking_fitness_markup(rows, "manga", today)
    match = re.search(r'data-plotly-config="([^"]+)"', markup)
    if match is None:
        raise AssertionError("Hiking chart config is missing")
    return markup, json.loads(html.unescape(match.group(1)))


def row(day, activities):
    return (day, None, None, None, None, None, activities)


def ruck(weight, distance):
    return {"sport": "rucking", "ruck_weight_kg": weight, "distance_meters": distance * 1000}


class HikingProgressionTests(unittest.TestCase):
    def test_compounds_from_latest_ruck_without_changing_best_hike(self):
        start = HIKING_FITNESS_START
        rows = [
            row(start, [ruck(10, 12)]),
            row(start + timedelta(days=1), [ruck(8, 11), ruck(6, 10)]),
            row(start + timedelta(days=8), [ruck(14, 14)]),
        ]
        _, config = chart_config(rows, start + timedelta(days=1))
        weight_lower, weight_upper, distance_lower, distance_upper, weight, distance = config["data"]
        self.assertEqual(weight["y"][0], 10)
        self.assertEqual(distance["y"][0], 12)
        for values, expected in (
            (weight_lower["y"], (6, 6, 6)),
            (weight_upper["y"], (6, 6.9, 7.935)),
            (distance_lower["y"], (10, 10, 10)),
            (distance_upper["y"], (10, 11.5, 13.225)),
        ):
            for actual, value in zip(values, expected):
                self.assertAlmostEqual(actual, value)
        self.assertEqual(distance_lower["yaxis"], "y2")
        self.assertEqual(distance_upper["fill"], "tonexty")
        self.assertEqual(config["layout"]["yaxis"]["range"], [0, 15])
        self.assertEqual(config["layout"]["yaxis2"]["range"], [0, 20])

    def test_missing_weight_only_shows_distance_band(self):
        start = HIKING_FITNESS_START
        _, config = chart_config([row(start, [ruck(None, 10)])], start)
        self.assertEqual([trace["name"] for trace in config["data"] if "name" in trace],
                         ["Distance 0–15% range", "Weight (kg)", "Distance (km)"])

    def test_no_ruck_or_only_future_ruck_has_no_bands(self):
        start = HIKING_FITNESS_START
        for rows in ([], [row(start + timedelta(days=1), [ruck(6, 10)])]):
            markup, config = chart_config(rows, start)
            self.assertEqual(len(config["data"]), 2)
            self.assertIn("Progression ranges appear after a ruck is recorded", markup)


if __name__ == "__main__":
    unittest.main()
