# Maintenance Log Analyzer

A small Python command-line tool that reads a CSV of preventive-maintenance
records and flags which tasks are **overdue**, **due soon**, or **on schedule**.

## Why this project

It automates the exact kind of reliability work done in a manufacturing
plant: instead of eyeballing a spreadsheet for overdue PM tasks, you run one
command and get a prioritized list. It demonstrates file parsing, date math,
clean CLI design with `argparse`, graceful handling of bad input, and unit
tests — the Python skills that show up in automation and build-engineering
roles.

## Input format

A CSV file with a header row:

```csv
equipment_id,equipment_name,task,last_service_date,interval_days
P-101,Transfer Pump P-101,Inspect seals and bearings,2026-11-02,30
```

- `last_service_date` uses ISO format: `YYYY-MM-DD`
- `interval_days` is the number of days between services
- An optional `notes` column is allowed and ignored
- Rows with a bad date, a non-numeric interval, or an interval of 0 are
  skipped with a warning instead of crashing the run

## Usage

```bash
# Check the sample log (flags anything due within 7 days by default)
python pm_analyzer.py sample_logs.csv

# Flag anything due within the next 14 days
python pm_analyzer.py logs.csv --due-within 14

# Save the report to a file
python pm_analyzer.py logs.csv --output report.txt

# Export just the overdue tasks to a CSV
python pm_analyzer.py logs.csv --export overdue.csv
```

## Example output

```
Preventive Maintenance Report — 2026-12-03
Tasks checked: 11  |  Overdue: 3  |  Due soon (within 7 days): 2  |  OK: 6

OVERDUE — action needed
  [B-120] Boiler B-120 — Inspect safety valve (due 2026-11-28, 5 day(s) overdue)
  ...

DUE SOON — within 7 days
  [P-101] Transfer Pump P-101 — Inspect seals and bearings (due 2026-12-02, ...)
  ...

OK: 6 task(s) on schedule.
```

## Tests

```bash
python -m unittest test_pm_analyzer.py -v
```

## Files

- `pm_analyzer.py` — the tool (standard library only, no dependencies)
- `sample_logs.csv` — fictional sample data to try it with
- `test_pm_analyzer.py` — unit tests for status logic and bad-row handling

## Notes

The sample data is fictional. To use it with real logs, export them to CSV
with the columns above and point the tool at that file.
