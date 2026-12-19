# The peak week

Counting weeks Sunday to Saturday, the week with the most noise complaints to 311 in the snapshot
began on Sunday 2025-11-30, with 24,276 complaints.

Recompute it from the snapshot `analysis/data/noise-daily-2025.json` with
`weekly_totals(load_daily(path), week_starts_on=6)` from `analysis/noise_weekly.py`.
