#!/usr/bin/env python3
"""Tests for pm_analyzer."""

import unittest
from datetime import date

from pm_analyzer import (
    MaintenanceRecord,
    analyze,
    format_report,
    load_records,
)

TODAY = date(2026, 12, 3)


def make_record(equipment_id="P-101", last="2026-11-03", interval=30):
    return MaintenanceRecord(
        equipment_id=equipment_id,
        equipment_name="Test Pump",
        task="Inspect seals",
        last_service_date=date.fromisoformat(last),
        interval_days=interval,
    )


class TestStatus(unittest.TestCase):
    def test_overdue(self):
        # Last serviced Nov 3, 30-day interval -> due Dec 3, so due today.
        # One day earlier makes it overdue.
        record = make_record(last="2026-11-02")
        self.assertEqual(record.status(TODAY, 7), "OVERDUE")
        self.assertEqual(record.days_until_due(TODAY), -1)

    def test_due_soon(self):
        record = make_record(last="2026-11-10")  # due Dec 10
        self.assertEqual(record.status(TODAY, 7), "DUE SOON")
        self.assertEqual(record.days_until_due(TODAY), 7)

    def test_ok(self):
        record = make_record(last="2026-11-20")  # due Dec 20
        self.assertEqual(record.status(TODAY, 7), "OK")

    def test_due_today_counts_as_due_soon(self):
        record = make_record(last="2026-11-03")  # due Dec 3
        self.assertEqual(record.status(TODAY, 7), "DUE SOON")


class TestAnalyze(unittest.TestCase):
    def test_buckets_and_overdue_order(self):
        records = [
            make_record("A", last="2026-11-20"),  # OK
            make_record("B", last="2026-10-01"),  # overdue by 32 days
            make_record("C", last="2026-11-01"),  # overdue by 2 days
            make_record("D", last="2026-11-10"),  # due soon
        ]
        buckets = analyze(records, TODAY, 7)
        self.assertEqual(len(buckets["OVERDUE"]), 2)
        self.assertEqual(len(buckets["DUE SOON"]), 1)
        self.assertEqual(len(buckets["OK"]), 1)
        # Most overdue first.
        self.assertEqual(buckets["OVERDUE"][0].equipment_id, "B")
        self.assertEqual(buckets["OVERDUE"][1].equipment_id, "C")

    def test_report_mentions_counts(self):
        buckets = analyze([make_record(last="2026-11-02")], TODAY, 7)
        report = format_report(buckets, TODAY, 7)
        self.assertIn("Overdue: 1", report)
        self.assertIn("P-101", report)


class TestLoadRecords(unittest.TestCase):
    def test_sample_file_loads(self):
        records, warnings = load_records("sample_logs.csv")
        self.assertEqual(len(records), 11)
        self.assertEqual(warnings, [])

    def test_bad_rows_are_skipped(self):
        import csv
        import tempfile
        import os

        with tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, newline=""
        ) as handle:
            writer = csv.writer(handle)
            writer.writerow([
                "equipment_id", "equipment_name", "task",
                "last_service_date", "interval_days",
            ])
            writer.writerow(["X-1", "Good", "Check", "2026-11-01", "30"])
            writer.writerow(["X-2", "Bad date", "Check", "not-a-date", "30"])
            writer.writerow(["X-3", "Bad interval", "Check", "2026-11-01", "abc"])
            writer.writerow(["X-4", "Zero interval", "Check", "2026-11-01", "0"])
            path = handle.name
        try:
            records, warnings = load_records(path)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].equipment_id, "X-1")
            self.assertEqual(len(warnings), 3)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
