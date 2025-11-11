# Badge Swipe Anomaly Detector

This project analyzes employee badge swipe data from two offices (CA and NY) and flags **suspicious cross-coast swipes** — cases where the same badge appears in CA and NY within an unrealistically short time window.

It is based on the provided take-home *Data Engineer coding exercise* and the two raw data files:

- `20231130155612-ca.json` — CA office swipes (JSON)
- `20231130155612-ny.csv` — NY office swipes (CSV)
- `badge_anomaly_detector.py` — main analysis script
- `test_badge_anomaly_detector.py` — unit tests for parsing and detection logic

---

## 1. What the solution does

1. **Parses the raw data**
   - **CA JSON**:
     - Each record has `badge_id`, `location`, and a nested JSON string field `timestamp_local`.
     - `timestamp_local` contains:
       - `date_local` in `MM/DD/YYYY` format.
       - `seconds_since_day_start_local` (seconds after local midnight).
     - The script reconstructs the full local datetime from these parts.
   - **NY CSV**:
     - Columns: `badge_id, location, timestamp_local`.
     - `timestamp_local` is a full local datetime in `YYYY-MM-DD HH:MM:SS` format.

2. **Normalizes timestamps to a common timeline**
   - CA swipes are interpreted in `America/Los_Angeles` time.
   - NY swipes are interpreted in `America/New_York` time.
   - Each local datetime is converted to **UTC** and stored along with the original local time.

3. **Detects suspicious badge usage**
   - For each `badge_id`:
     - All events (CA + NY) are combined and sorted by **UTC time**.
     - For each pair of **consecutive** events for that badge:
       - If the locations differ and the time difference is **≤ threshold hours** (default: 6 hours), the **later** swipe is flagged as *suspicious*.
   - Output rows include:
     - `badge_id`
     - `location` (where the suspicious swipe occurred)
     - `local_timestamp` (local time in that office)
     - `notes` (explanation including previous swipe and the time difference)

4. **Outputs results**
   - Either prints suspicious swipes as CSV to **stdout**.
   - Or writes them to a CSV file (if `--output` is provided).

---

## 2. Project structure

You should have these files in one folder:

```text
.
├── 20231130155612-ca.json
├── 20231130155612-ny.csv
├── badge_anomaly_detector.py
├── test_badge_anomaly_detector.py
└── README.md
```

---

## 3. Requirements

- **Python 3.8+**
- For best timezone handling: **Python 3.9+** (for `zoneinfo`).
  - If `zoneinfo` is not available, the script falls back to fixed UTC offsets:
    - CA ≈ UTC-8
    - NY ≈ UTC-5

No third-party packages are required; everything uses the standard library.

---

## 4. How to run the analysis

From the project directory, run:

```bash
python badge_anomaly_detector.py
```

By default, it assumes the input files are named:

- `20231130155612-ca.json`
- `20231130155612-ny.csv`

and prints suspicious swipes as CSV to the console.

### 4.1. With explicit file paths and output file

You can pass flags to control inputs, threshold, and output file:

```bash
python badge_anomaly_detector.py   --ca 20231130155612-ca.json   --ny 20231130155612-ny.csv   --output suspicious_swipes.csv   --hours 6
```

- `--ca` : Path to the CA JSON file.
- `--ny` : Path to the NY CSV file.
- `--output` / `-o` : Where to save the suspicious swipes as CSV.
- `--hours` : Time window (in hours) in which cross-location swipes are considered suspicious (default `6.0`).

If you omit `--output`, results will be printed to the terminal.

---

## 5. How to run the tests

The tests verify both **parsing** and **detection** logic.

From the same directory:

```bash
python -m unittest test_badge_anomaly_detector.py
```

The test suite checks:

1. **CA JSON parsing**
   - Builds a small fake CA JSON file.
   - Verifies that `parse_ca_json` reconstructs the correct local datetime and a proper UTC conversion.

2. **NY CSV parsing**
   - Builds a tiny in-memory CSV file.
   - Verifies that `parse_ny_csv` parses the correct local datetime and UTC value.

3. **Detection logic**
   - **Suspicious within threshold**:
     - Same badge swiped in CA and NY within a couple of hours (in UTC).
     - With a 6-hour threshold, it must be flagged as suspicious.
   - **Not suspicious outside threshold**:
     - Same timestamps but with a much smaller threshold (1 hour), so it should not be flagged.
   - **Same location not suspicious**:
     - Multiple swipes in the same office are never considered cross-coast anomalies.

---

## 6. Design choices and reasoning

- **Timezone-aware `datetime` everywhere**:
  - Local timestamps are always stored with a timezone (`CA_TZ` or `NY_TZ`), then converted to UTC for comparison.
  - This avoids subtle bugs due to naive datetime objects or daylight-saving transitions.

- **Grouping by `badge_id`**:
  - Events are grouped by badge and sorted in time.
  - Only **adjacent** cross-location events are compared, which is efficient and logically correct (you care about consecutive movements).

- **Flagging only the later swipe**:
  - The later swipe is the one that appears impossible given the recent history of the badge.
  - The `notes` field clearly documents the previous swipe and gap in hours.

- **Configurable threshold**:
  - The suspected travel time window can be easily tuned using `--hours` without code changes.

---

