import unittest
from datetime import date, datetime, timezone
from unittest.mock import DEFAULT, MagicMock, call, patch
from zoneinfo import ZoneInfo

import sync_garmin_to_supabase as sync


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


if __name__ == "__main__":
    unittest.main()
