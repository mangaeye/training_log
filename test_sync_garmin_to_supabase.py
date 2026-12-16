import tempfile
import unittest
from datetime import date, datetime, timezone
from unittest.mock import DEFAULT, MagicMock, call, patch
from zoneinfo import ZoneInfo

import sync_garmin_to_supabase as sync


class SportTypeTests(unittest.TestCase):
    def test_existing_sport_is_updated_without_an_insert(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = (42,)
        self.assertEqual(sync.get_sport_type_id(cursor, "running"), 42)
        cursor.execute.assert_called_once_with(
            "UPDATE sport_types SET category = %s WHERE name = %s RETURNING id",
            ("cardio", "running"),
        )

    def test_new_sport_is_inserted_if_not_found(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [None, (43,)]
        self.assertEqual(sync.get_sport_type_id(cursor, "running"), 43)
        self.assertEqual(cursor.execute.call_count, 2)
        self.assertIn("ON CONFLICT (name) DO UPDATE", cursor.execute.call_args.args[0])


class SyncTimezoneTests(unittest.TestCase):
    def test_melbourne_today_is_synced_and_not_finalized(self):
        instant = datetime(2026, 12, 6, 23, 19, tzinfo=timezone.utc)
        garmin = MagicMock()
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        names = (
            "datetime", "load_env_file", "init_garmin", "get_connection",
            "ensure_schema", "upsert_user", "existing_summary_statuses",
            "upsert_daily_summary", "sync_day_activities",
        )
        with patch.multiple(sync, create=True, **{name: DEFAULT for name in names}) as mocks:
            mocks["datetime"].now.side_effect = lambda tz: instant.astimezone(tz)
            mocks["init_garmin"].side_effect = lambda account: garmin if account == "manga" else None
            mocks["get_connection"].return_value = connection
            mocks["upsert_user"].return_value = "user"
            mocks["existing_summary_statuses"].return_value = {
                date(2026, 12, 6): False, date(2026, 12, 7): False,
            }
            mocks["sync_day_activities"].return_value = 0
            with patch.object(sync.sys, "argv", ["sync_garmin_to_supabase.py", "--days", "2"]):
                sync.main()

        mocks["datetime"].now.assert_called_once_with(ZoneInfo("Australia/Melbourne"))
        mocks["existing_summary_statuses"].assert_called_once_with(
            cursor, "user", date(2026, 12, 6), date(2026, 12, 7)
        )
        summary_calls = mocks["upsert_daily_summary"].call_args_list
        self.assertEqual([entry.args[2] for entry in summary_calls], [date(2026, 12, 6), date(2026, 12, 7)])
        self.assertEqual([entry.kwargs["is_final"] for entry in summary_calls], [True, False])
        self.assertEqual(
            [entry.args[4] for entry in mocks["sync_day_activities"].call_args_list],
            [date(2026, 12, 6), date(2026, 12, 7)],
        )
        connection.commit.assert_called_once_with()

    def test_explicit_end_date_is_preserved(self):
        instant = datetime(2026, 12, 6, 23, 19, tzinfo=timezone.utc)
        with patch.multiple(sync, create=True, datetime=DEFAULT, load_env_file=DEFAULT, sync_range=DEFAULT) as mocks:
            mocks["datetime"].now.side_effect = lambda tz: instant.astimezone(tz)
            with patch.object(sync.sys, "argv", ["sync_garmin_to_supabase.py", "--days", "2", "--end-date", "2026-12-01"]):
                sync.main()
        mocks["sync_range"].assert_has_calls([
            call(date(2026, 11, 30), date(2026, 12, 1),
                 resync=False, save_details=False, today=date(2026, 12, 7))
        ])

    def test_backfill_defaults_to_requested_start_date(self):
        instant = datetime(2026, 12, 6, 23, 19, tzinfo=timezone.utc)
        with patch.multiple(
            sync, datetime=DEFAULT, load_env_file=DEFAULT,
            sync_range=DEFAULT, backfill_missing_details=DEFAULT,
        ) as mocks:
            mocks["datetime"].now.side_effect = lambda tz: instant.astimezone(tz)
            with patch.object(sync.sys, "argv", ["sync_garmin_to_supabase.py", "--backfill-missing-details"]):
                sync.main()
        start, end = date(2026, 9, 23), date(2026, 12, 7)
        mocks["sync_range"].assert_called_once_with(
            start, end, resync=False, save_details=False, today=end
        )
        mocks["backfill_missing_details"].assert_called_once_with(start, end)


class BackfillMissingDetailsTests(unittest.TestCase):
    def test_only_missing_running_details_are_downloaded(self):
        garmin = MagicMock()
        garmin.get_activities_by_date.return_value = [
            {"activityId": 1, "startTimeLocal": "2026-09-23 09:00:00", "activityType": {"typeKey": "running"}},
            {"activityId": 2, "startTimeLocal": "2026-09-24 09:00:00", "activityType": {"typeKey": "running"}},
            {"activityId": 3, "startTimeLocal": "2026-09-24 12:00:00", "activityType": {"typeKey": "walking"}},
        ]
        garmin.get_activity_details.return_value = {"detail": "new"}
        chips = MagicMock()
        chips.get_activities_by_date.return_value = [
            {"activityId": 1, "startTimeLocal": "2026-09-23 09:00:00", "activityType": {"typeKey": "running"}}
        ]
        chips.get_activity_details.return_value = {"detail": "chips"}
        start, end = date(2026, 9, 23), date(2026, 9, 24)
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict("os.environ", {"GARMIN_LOCAL_DATA_DIR": directory}):
                existing = sync.activity_details_path("manga", start, "1")
                existing.parent.mkdir(parents=True)
                existing.write_text("original")
                with patch.object(sync, "init_garmin", side_effect=[garmin, chips]):
                    sync.backfill_missing_details(start, end)
                self.assertEqual(existing.read_text(), "original")
                self.assertTrue(sync.activity_details_path("manga", end, "2").is_file())
                self.assertFalse(sync.activity_details_path("manga", end, "3").exists())
                self.assertTrue(sync.activity_details_path("chips", start, "1").is_file())
        garmin.get_activities_by_date.assert_called_once_with(
            "2026-09-23", "2026-09-24", sortorder="asc"
        )
        garmin.get_activity_details.assert_called_once_with("2")
        chips.get_activity_details.assert_called_once_with("1")

    def test_missing_activity_identity_fails_explicitly(self):
        garmin = MagicMock()
        garmin.get_activities_by_date.return_value = [
            {"activityType": {"typeKey": "running"}, "activityId": 1}
        ]
        with patch.object(sync, "init_garmin", return_value=garmin):
            with self.assertRaisesRegex(ValueError, "missing its ID or local start time"):
                sync.backfill_missing_details(date(2026, 9, 23), date(2026, 9, 24))
        garmin.get_activity_details.assert_not_called()


if __name__ == "__main__":
    unittest.main()
