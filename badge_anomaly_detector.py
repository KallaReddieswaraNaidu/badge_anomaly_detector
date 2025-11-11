#!/usr/bin/env python3


import argparse
import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, List, Dict, Optional



try:

    from zoneinfo import ZoneInfo

    CA_TZ = ZoneInfo("America/Los_Angeles")
    NY_TZ = ZoneInfo("America/New_York")
except Exception:
    CA_TZ = timezone(timedelta(hours=-8))
    NY_TZ = timezone(timedelta(hours=-5))


@dataclass
class SwipeEvent:
    badge_id: int
    location: str
    local_dt: datetime
    utc_dt: datetime





def parse_ca_json(path) -> List[SwipeEvent]:

    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        records = json.load(f)

    events: List[SwipeEvent] = []
    for rec in records:
        badge_id = int(rec["badge_id"])
        location = rec["location"].lower()

        ts = json.loads(rec["timestamp_local"])
        date_str = ts["date_local"]
        seconds_since_midnight = int(ts["seconds_since_day_start_local"])

        date = datetime.strptime(date_str, "%m/%d/%Y").date()

        naive_local = datetime.combine(date, datetime.min.time()) + timedelta(
            seconds=seconds_since_midnight
        )
        local_dt = naive_local.replace(tzinfo=CA_TZ)
        utc_dt = local_dt.astimezone(timezone.utc)

        events.append(SwipeEvent(badge_id, location, local_dt, utc_dt))

    return events


def parse_ny_csv(path) -> List[SwipeEvent]:
    path = Path(path)
    events: List[SwipeEvent] = []

    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            badge_id = int(row["badge_id"])
            location = row["location"].lower()
            ts_str = row["timestamp_local"]

            naive_local = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
            local_dt = naive_local.replace(tzinfo=NY_TZ)
            utc_dt = local_dt.astimezone(timezone.utc)

            events.append(SwipeEvent(badge_id, location, local_dt, utc_dt))

    return events





def find_suspicious_swipes(
    events: Iterable[SwipeEvent],
    threshold_hours: float,
) -> List[Dict[str, str]]:
    threshold = timedelta(hours=threshold_hours)


    by_badge: Dict[int, List[SwipeEvent]] = defaultdict(list)
    for ev in events:
        by_badge[ev.badge_id].append(ev)

    suspicious_rows: List[Dict[str, str]] = []

    for badge_id, badge_events in by_badge.items():

        badge_events.sort(key=lambda e: e.utc_dt)


        for prev, curr in zip(badge_events, badge_events[1:]):

            if prev.location == curr.location:
                continue

            delta = curr.utc_dt - prev.utc_dt
            if timedelta(0) <= delta <= threshold:
                hours = delta.total_seconds() / 3600.0

                note = (
                    f"Badge {badge_id} used in {curr.location.upper()} "
                    f"{hours:.2f} hours after use in {prev.location.upper()} "
                    f"(prev_local={prev.local_dt.isoformat()}, "
                    f"curr_local={curr.local_dt.isoformat()})"
                )

                suspicious_rows.append(
                    {
                        "badge_id": str(badge_id),
                        "location": curr.location,
                        "local_timestamp": curr.local_dt.strftime(
                            "%Y-%m-%d %H:%M:%S"
                        ),
                        "notes": note,
                    }
                )


    suspicious_rows.sort(
        key=lambda r: (int(r["badge_id"]), r["local_timestamp"])
    )

    return suspicious_rows





def write_csv(rows: List[Dict[str, str]], path: Optional[Path]) -> None:
    fieldnames = ["badge_id", "location", "local_timestamp", "notes"]

    import sys

    if path is None:
        writer = csv.DictWriter(sys.stdout, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    else:
        path = Path(path)
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)





def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Detect suspicious CA/NY badge swipes."
    )
    parser.add_argument(
        "--ca",
        type=Path,
        required=False,
        default=Path("20231130155612-ca.json"),
        help="Path to CA JSON badge data file.",
    )
    parser.add_argument(
        "--ny",
        type=Path,
        required=False,
        default=Path("20231130155612-ny.csv"),
        help="Path to NY CSV badge data file.",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        required=False,
        default=None,
        help=(
            "Optional path to write suspicious swipes as CSV. "
            "If omitted, prints to stdout."
        ),
    )
    parser.add_argument(
        "--hours",
        type=float,
        required=False,
        default=6.0,
        help=(
            "Time window (in hours) within which cross-location swipes "
            "are considered suspicious. Default: 6.0"
        ),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()


    ca_events = parse_ca_json(args.ca)
    ny_events = parse_ny_csv(args.ny)
    all_events = ca_events + ny_events


    suspicious_rows = find_suspicious_swipes(
        all_events, threshold_hours=args.hours
    )


    write_csv(suspicious_rows, args.output)


if __name__ == "__main__":
    main()
