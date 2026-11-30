import argparse
import json
from datetime import date, datetime
from pathlib import Path

from build_report import (
    ACCOUNT_NAMES,
    LOCAL_YEARS,
    local_annual_pace_points,
    local_annual_summary,
)

ROOT = Path(__file__).resolve().parent


def json_ready(value):
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser(
        description="Export derived annual Garmin metrics without publishing raw data."
    )
    parser.add_argument(
        "--data-root",
        type=Path,
        default=ROOT / "local_data",
        help="Directory containing private garmin_details data.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "site" / "report_data.json",
        help="Public derived-data JSON output path.",
    )
    args = parser.parse_args()

    current_year = str(date.today().year)
    bucket_sizes = {("chips", current_year): 1}
    annual_points = local_annual_pace_points(
        args.data_root,
        bucket_sizes=bucket_sizes,
    )
    lagged_points = local_annual_pace_points(
        args.data_root,
        lag_seconds=10,
        bucket_sizes=bucket_sizes,
    )
    annual_summary = local_annual_summary(args.data_root)
    payload = {
        "version": 1,
        "generated_at": datetime.now().astimezone().isoformat(),
        "years": [year for _, year, _ in LOCAL_YEARS],
        "accounts": {
            account: {
                "annual_pace_points": annual_points.get(account, {}),
                "annual_lagged_pace_points": lagged_points.get(account, {}),
                "annual_summary": annual_summary.get(account, {}),
            }
            for account in ACCOUNT_NAMES
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(json_ready(payload), ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
