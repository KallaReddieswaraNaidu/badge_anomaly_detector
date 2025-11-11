import json
import tempfile
import unittest
from datetime import datetime, timezone

from badge_anomaly_detector import (
    parse_ca_json,
    parse_ny_csv,
    find_suspicious_swipes,
    SwipeEvent,
    CA_TZ,
    NY_TZ,
)


class TestParsing(unittest.TestCase):
    def test_parse_ca_json_single_record(self):
        # Create a tiny CA-like JSON file
        data = [
            {
                "badge_id": 41,
                "location": "ca",
                "timestamp_local": json.dumps(
                    {
                        "date_local": "01/02/2023",  # MM/DD/YYYY
                        "seconds_since_day_start_local": 3600,  # 01:00:00
                    }
                ),
            }
        ]

        with tempfile.NamedTemporaryFile("w+", suffix=".json", delete=False) as tmp:
            json.dump(data, tmp)
            tmp.flush()
            events = parse_ca_json(tmp.name)

        self.assertEqual(len(events), 1)
        ev = events[0]
        self.assertEqual(ev.badge_id, 41)
        self.assertEqual(ev.location, "ca")
        self.assertEqual(ev.local_dt.year, 2023)
        self.assertEqual(ev.local_dt.month, 1)
        self.assertEqual(ev.local_dt.day, 2)
        self.assertEqual(ev.local_dt.hour, 1)
        self.assertEqual(ev.local_dt.minute, 0)
        self.assertEqual(ev.local_dt.second, 0)
        # utc_dt should be the UTC conversion of local_dt
        self.assertEqual(ev.utc_dt, ev.local_dt.astimezone(timezone.utc))

    def test_parse_ny_csv_single_record(self):
        csv_content = (
            "badge_id,location,timestamp_local\n"
            "123,ny,2023-01-02 08:02:21\n"
        )

        with tempfile.NamedTemporaryFile("w+", suffix=".csv", delete=False) as tmp:
            tmp.write(csv_content)
            tmp.flush()
            events = parse_ny_csv(tmp.name)

        self.assertEqual(len(events), 1)
        ev = events[0]
        self.assertEqual(ev.badge_id, 123)
        self.assertEqual(ev.location, "ny")
        self.assertEqual(ev.local_dt.year, 2023)
        self.assertEqual(ev.local_dt.month, 1)
        self.assertEqual(ev.local_dt.day, 2)
        self.assertEqual(ev.local_dt.hour, 8)
        self.assertEqual(ev.local_dt.minute, 2)
        self.assertEqual(ev.local_dt.second, 21)
        self.assertEqual(ev.utc_dt, ev.local_dt.astimezone(timezone.utc))


class TestDetectionLogic(unittest.TestCase):
    def test_suspicious_within_threshold(self):
        '''
        Same badge used in CA at 08:00 local and in NY at 13:00 local.
        This is ~2 hours apart in UTC, so with a 6-hour threshold
        it should be flagged as suspicious.
        '''
        prev_local = datetime(2023, 1, 2, 8, 0, 0, tzinfo=CA_TZ)
        curr_local = datetime(2023, 1, 2, 13, 0, 0, tzinfo=NY_TZ)

        prev_event = SwipeEvent(
            badge_id=1,
            location="ca",
            local_dt=prev_local,
            utc_dt=prev_local.astimezone(timezone.utc),
        )
        curr_event = SwipeEvent(
            badge_id=1,
            location="ny",
            local_dt=curr_local,
            utc_dt=curr_local.astimezone(timezone.utc),
        )

        rows = find_suspicious_swipes([prev_event, curr_event], threshold_hours=6.0)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["badge_id"], "1")
        self.assertEqual(row["location"], "ny")
        self.assertIn("Badge 1 used in NY", row["notes"])

    def test_not_suspicious_outside_threshold(self):
        '''
        Same events as above but with a 1-hour threshold,
        so they should NOT be flagged.
        '''
        prev_local = datetime(2023, 1, 2, 8, 0, 0, tzinfo=CA_TZ)
        curr_local = datetime(2023, 1, 2, 13, 0, 0, tzinfo=NY_TZ)

        prev_event = SwipeEvent(
            badge_id=1,
            location="ca",
            local_dt=prev_local,
            utc_dt=prev_local.astimezone(timezone.utc),
        )
        curr_event = SwipeEvent(
            badge_id=1,
            location="ny",
            local_dt=curr_local,
            utc_dt=curr_local.astimezone(timezone.utc),
        )

        rows = find_suspicious_swipes([prev_event, curr_event], threshold_hours=1.0)
        self.assertEqual(len(rows), 0)

    def test_same_location_not_flagged(self):
        '''
        Multiple swipes in the same location should not be considered suspicious.
        '''
        t1 = datetime(2023, 1, 2, 9, 0, 0, tzinfo=CA_TZ)
        t2 = datetime(2023, 1, 2, 10, 0, 0, tzinfo=CA_TZ)

        ev1 = SwipeEvent(
            badge_id=2,
            location="ca",
            local_dt=t1,
            utc_dt=t1.astimezone(timezone.utc),
        )
        ev2 = SwipeEvent(
            badge_id=2,
            location="ca",
            local_dt=t2,
            utc_dt=t2.astimezone(timezone.utc),
        )

        rows = find_suspicious_swipes([ev1, ev2], threshold_hours=6.0)
        self.assertEqual(len(rows), 0)


if __name__ == "__main__":
    unittest.main()
