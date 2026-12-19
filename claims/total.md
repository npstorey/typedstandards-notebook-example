# The total

Across the 51 Monday-to-Sunday weeks from 2025-01-06 to 2025-12-28, the snapshot holds 803,385
noise complaints to 311.

Recompute it from the snapshot `analysis/data/noise-daily-2025.json` with
`findings(weekly_totals(load_daily(path)))["total"]` from `analysis/noise_weekly.py`.
