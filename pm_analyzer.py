#!/usr/bin/env python3
"""pm-analyzer: flag overdue preventive maintenance from equipment logs.

Reads a CSV of maintenance records and reports which tasks are overdue,
due soon, or on schedule.

CSV columns (header row required):
    equipment_id, equipment_name, task, last_service_date, interval_days
    - last_service_date uses ISO format: YYYY-MM-DD
    - interval_days is the number of days between services
    - an optional "notes" column is ignored by the analyzer

Usage:
    python pm_analyzer.py sample_logs.csv
    python pm_analyzer.py logs.csv --due-within 14
    python pm_analyzer.py logs.csv --output report.txt
    python pm_analyzer.py logs.csv --export overdue.csv
"""

import argparse
import csv
import sys
from dataclasses import dataclass
from datetime import date, timedelta

DEFAULT_DUE_WITHIN_DAYS = 7
REQUIRED_COLUMNS = {
    "equipment_id",
    "equipment_name",
    "task",
    "last_service_date",
    "interval_days",
}


@dataclass
class MaintenanceRecord:
    """One preventive-maintenance task for one piece of equipment."""

    equipment_id: str
    equipment_name: str
    task: str
    last_service_date: date
    interval_days: int

    @property
    def next_due_date(self) -> date:
        return self.last_service_date + timedelta(days=self.interval_days)

    def days_until_due(self, today: date) -> int:
        """Negative when overdue, 0 when due today."""
        return (self.next_due_date - today).days

    def status(self, today: date, due_within_days: int) -> str:
        """OVERDUE, DUE SOON, or OK."""
        days = self.days_until_due(today)
        if days < 0:
            return "OVERDUE"
        if days <= due_within_days:
            return "DUE SOON"
        return "OK"


def load_records(path: str) -> tuple[list[MaintenanceRecord], list[str]]:
    """Read maintenance records from a CSV file.

    Returns (records, warnings). Bad rows are skipped with a warning
    instead of aborting the whole run.
    """
    records: list[MaintenanceRecord] = []
    warnings: list[str] = []

    try:
        handle = open(path, newline="", encoding="utf-8")
    except OSError as exc:
        raise SystemExit(f"Error: cannot open {path}: {exc}") from exc

    with handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(
                f"Error: {path} is missing required column(s): "
                + ", ".join(sorted(missing))
            )

        for line_no, row in enumerate(reader, start=2):
            try:
                last_service = date.fromisoformat(
                    row["last_service_date"].strip()
                )
                interval = int(row["interval_days"])
            except (ValueError, AttributeError):
                warnings.append(
                    f"line {line_no}: skipped row for "
                    f"{row.get('equipment_id', '?')} (bad date or interval)"
                )
                continue
            if interval <= 0:
                warnings.append(
                    f"line {line_no}: skipped row for "
                    f"{row.get('equipment_id', '?')} (interval must be > 0)"
                )
                continue
            records.append(
                MaintenanceRecord(
                    equipment_id=row["equipment_id"].strip(),
                    equipment_name=row["equipment_name"].strip(),
                    task=row["task"].strip(),
                    last_service_date=last_service,
                    interval_days=interval,
                )
            )

    return records, warnings


def analyze(records: list[MaintenanceRecord], today: date,
            due_within_days: int) -> dict[str, list[MaintenanceRecord]]:
    """Bucket records by status. OVERDUE is sorted most-overdue first."""
    buckets: dict[str, list[MaintenanceRecord]] = {
        "OVERDUE": [],
        "DUE SOON": [],
        "OK": [],
    }
    for record in records:
        buckets[record.status(today, due_within_days)].append(record)
    buckets["OVERDUE"].sort(key=lambda r: r.days_until_due(today))
    buckets["DUE SOON"].sort(key=lambda r: r.days_until_due(today))
    return buckets


def format_report(buckets: dict[str, list[MaintenanceRecord]],
                  today: date, due_within_days: int) -> str:
    """Render the full text report."""
    total = sum(len(rows) for rows in buckets.values())
    overdue = buckets["OVERDUE"]
    due_soon = buckets["DUE SOON"]
    ok = buckets["OK"]

    lines = [
        f"Preventive Maintenance Report — {today.isoformat()}",
        f"Tasks checked: {total}  |  Overdue: {len(overdue)}  |  "
        f"Due soon (within {due_within_days} days): {len(due_soon)}  |  "
        f"OK: {len(ok)}",
        "",
    ]

    lines.append("OVERDUE — action needed")
    if overdue:
        for record in overdue:
            days = -record.days_until_due(today)
            lines.append(
                f"  [{record.equipment_id}] {record.equipment_name} — "
                f"{record.task} (due {record.next_due_date.isoformat()}, "
                f"{days} day(s) overdue)"
            )
    else:
        lines.append("  None. Nice work.")
    lines.append("")

    lines.append(f"DUE SOON — within {due_within_days} days")
    if due_soon:
        for record in due_soon:
            days = record.days_until_due(today)
            when = "today" if days == 0 else f"in {days} day(s)"
            lines.append(
                f"  [{record.equipment_id}] {record.equipment_name} — "
                f"{record.task} (due {record.next_due_date.isoformat()}, {when})"
            )
    else:
        lines.append("  None.")
    lines.append("")
    lines.append(f"OK: {len(ok)} task(s) on schedule.")
    return "\n".join(lines)


def export_overdue(buckets: dict[str, list[MaintenanceRecord]],
                   today: date, path: str) -> int:
    """Write overdue tasks to a CSV. Returns the number of rows written."""
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "equipment_id", "equipment_name", "task",
            "last_service_date", "next_due_date", "days_overdue",
        ])
        for record in buckets["OVERDUE"]:
            writer.writerow([
                record.equipment_id,
                record.equipment_name,
                record.task,
                record.last_service_date.isoformat(),
                record.next_due_date.isoformat(),
                -record.days_until_due(today),
            ])
    return len(buckets["OVERDUE"])


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Flag overdue preventive maintenance from equipment logs."
    )
    parser.add_argument("log_file", help="CSV file of maintenance records")
    parser.add_argument(
        "--due-within", type=int, default=DEFAULT_DUE_WITHIN_DAYS,
        help="days ahead that counts as 'due soon' (default: 7)",
    )
    parser.add_argument(
        "--output", help="write the text report to this file instead of stdout",
    )
    parser.add_argument(
        "--export", help="write overdue tasks to this CSV file",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.due_within < 0:
        print("Error: --due-within must be 0 or more.", file=sys.stderr)
        return 2

    today = date.today()
    records, warnings = load_records(args.log_file)
    for warning in warnings:
        print(f"Warning: {warning}", file=sys.stderr)
    if not records:
        print("No valid maintenance records found.", file=sys.stderr)
        return 1

    buckets = analyze(records, today, args.due_within)
    report = format_report(buckets, today, args.due_within)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(report + "\n")
        print(f"Report written to {args.output}")
    else:
        print(report)

    if args.export:
        count = export_overdue(buckets, today, args.export)
        print(f"Exported {count} overdue task(s) to {args.export}")

    return 0 if not buckets["OVERDUE"] else 0


if __name__ == "__main__":
    sys.exit(main())
