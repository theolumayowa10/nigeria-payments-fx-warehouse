"""Step 4 helper: export the an_* analysis views to CSV and print the headline tables.

The analysis itself lives in sql/60_analysis.sql; this module only reads it."""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

# view -> ORDER BY, so the CSVs are identical whichever database engine produced them
VIEWS = {
    "an_core_total_annual": "year",
    "an_core_total_monthly": "date_key",
    "an_channel_annual": "year, channel_code, regime_code",
    "an_channel_mix_shift": "channel_code",
    "an_channel_monthly": "date_key, channel_code, regime_code",
    "an_value_by_basis": "date_key, channel_code, regime_code, value_basis",
    "an_fx_monthly": "date_key",
}


def export_csv(con: sqlite3.Connection, out_dir: Path) -> dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = {}
    for v, order in VIEWS.items():
        cur = con.execute(f"SELECT * FROM {v} ORDER BY {order}")
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        with open(out_dir / f"{v}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            w.writerows(tuple(r) for r in rows)
        counts[v] = len(rows)
    return counts


def _pct(x):
    return "" if x is None else f"{x * 100:+.1f}%"


def print_headline(con: sqlite3.Connection) -> None:
    print("\nLike-for-like core total by year (real = average-2024 naira)")
    print(f"{'year':<6}{'mths':>5}{'txns bn':>9}{'N tn':>9}{'real N tn':>11}{'USD bn':>9}"
          f"{'vol YoY':>9}{'nom YoY':>9}{'real YoY':>10}{'USD YoY':>9}{'CPI YoY':>9}{'N/$ YoY':>9}")
    for r in con.execute("SELECT * FROM an_core_total_annual ORDER BY year"):
        print(f"{r['year']:<6}{r['months']:>5}{r['volume'] / 1e9:>9.2f}{r['value_ngn'] / 1e12:>9.1f}"
              f"{r['value_ngn_real_2024'] / 1e12:>11.1f}{r['value_usd'] / 1e9:>9.1f}"
              f"{_pct(r['yoy_volume']):>9}{_pct(r['yoy_value_nominal']):>9}{_pct(r['yoy_value_real']):>10}"
              f"{_pct(r['yoy_value_usd']):>9}{_pct(r['yoy_cpi_avg']):>9}{_pct(r['yoy_fx_avg']):>9}")
    print("\nChannel mix shift (share of like-for-like total, first vs last full year)")
    print(f"{'channel':<10}{'vol share':>18}{'pp':>8}{'value share':>18}{'pp':>8}{'real CAGR':>11}{'USD CAGR':>10}")
    for r in con.execute("SELECT * FROM an_channel_mix_shift ORDER BY share_value_to DESC"):
        print(f"{r['channel_code']:<10}{r['share_volume_from'] * 100:>8.1f}% -> {r['share_volume_to'] * 100:>4.1f}%"
              f"{r['share_volume_change_pp']:>+8.1f}{r['share_value_from'] * 100:>8.1f}% -> {r['share_value_to'] * 100:>4.1f}%"
              f"{r['share_value_change_pp']:>+8.1f}{_pct(r['cagr_value_real']):>11}{_pct(r['cagr_value_usd']):>10}")
