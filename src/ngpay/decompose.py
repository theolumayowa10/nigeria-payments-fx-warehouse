"""Step 5: split nominal payment-value growth into volume, inflation and FX effects.

Method (deliberately simple and exact)
--------------------------------------
For any period, nominal value V is an identity of three parts:

    V = Q  x  T  x  D
        |     |     +-- price level: D = V / V_real   (value-weighted CPI actually applied, 2024 = 100)
        |     +-------- real average ticket: T = V_real / Q   (2024 naira per transaction)
        +-------------- volume: Q = number of transactions

Taking logs turns the product into a sum, so between two periods

    ln(V1/V0) = ln(Q1/Q0) + ln(T1/T0) + ln(D1/D0)
    nominal   = volume    + real ticket + inflation              (exact, no residual)

The same identity seen in dollars gives the FX lens:

    V = Q x T_usd x F,   F = V / V_usd (value-weighted naira per USD), T_usd = V_usd / Q
    nominal   = volume    + USD ticket  + FX (naira depreciation)  (exact, no residual)

Each effect is reported three ways: log points, a multiplier (exp of the log, so the
multipliers multiply to the nominal multiplier) and a share of nominal log growth.

The real ticket change is then split, by midpoint shift-share, into a within-channel
part (tickets changing inside each channel) and a mix part (transactions moving
between channels with different ticket sizes). Channel contributions to real value
growth are the change in each channel's real value over the base-period total, so
they add up to total real growth.

All inputs come from the Step 4 views (an_core_total_monthly, an_channel_monthly).
Nothing is estimated, smoothed or imputed here.
"""
from __future__ import annotations

import csv
import math
import sqlite3
from dataclasses import dataclass
from pathlib import Path


SHARE_MIN_NOMINAL_LOG = 0.05   # shares of nominal growth only when |nominal| >= 5 log points


@dataclass(frozen=True)
class Period:
    label: str          # e.g. "2025 vs 2024"
    kind: str           # annual | span | latest_ytd
    base: tuple         # (year, first_month, last_month)
    comp: tuple


@dataclass
class Agg:
    q: float            # volume
    v: float            # nominal naira
    r: float            # real 2024 naira
    u: float            # USD
    months: int


def periods(con: sqlite3.Connection) -> list[Period]:
    """Full-year pairs, the first-to-last full-year span, and the latest same-months comparison."""
    yrs = con.execute("SELECT year, COUNT(*) n, MAX(CAST(substr(period_month, 6, 2) AS INT)) mx "
                      "FROM an_core_total_monthly GROUP BY year ORDER BY year").fetchall()
    full = [y for y, n, _ in yrs if n == 12]
    out = [Period(f"{b} vs {a}", "annual", (a, 1, 12), (b, 1, 12)) for a, b in zip(full, full[1:])]
    if len(full) >= 2:
        out.append(Period(f"{full[-1]} vs {full[0]}", "span", (full[0], 1, 12), (full[-1], 1, 12)))
    last_y, last_n, last_m = yrs[-1]
    if last_n < 12 and last_y - 1 in full:
        lab = f"Jan-{_mon(last_m)} {last_y} vs Jan-{_mon(last_m)} {last_y - 1}"
        out.append(Period(lab, "latest_ytd", (last_y - 1, 1, last_m), (last_y, 1, last_m)))
    return out


def _mon(m: int) -> str:
    return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1]


def _where(p: tuple) -> tuple[str, tuple]:
    return ("year = ? AND CAST(substr(period_month, 6, 2) AS INT) BETWEEN ? AND ?", p)


def agg_total(con, p: tuple) -> Agg:
    w, a = _where(p)
    r = con.execute(f"""SELECT SUM(volume), SUM(value_ngn), SUM(value_ngn_real_2024), SUM(value_usd), COUNT(*)
                        FROM an_core_total_monthly WHERE {w}""", a).fetchone()
    return Agg(*r)


def agg_channels(con, p: tuple) -> dict[str, Agg]:
    w, a = _where(p)
    rows = con.execute(f"""SELECT channel_code, SUM(volume), SUM(value_ngn), SUM(value_ngn_real_2024), SUM(value_usd),
                                  COUNT(*)
                           FROM an_channel_monthly WHERE in_core_total = 1 AND is_core_window = 1 AND {w}
                           GROUP BY channel_code""", a).fetchall()
    return {r[0]: Agg(*r[1:]) for r in rows}


def split(a0: Agg, a1: Agg) -> dict:
    """Exact log decomposition of nominal growth between two aggregates."""
    ln = math.log
    nominal = ln(a1.v / a0.v)
    volume = ln(a1.q / a0.q)
    ticket = ln((a1.r / a1.q) / (a0.r / a0.q))
    inflation = ln((a1.v / a1.r) / (a0.v / a0.r))
    usd_ticket = ln((a1.u / a1.q) / (a0.u / a0.q))
    fx = ln((a1.v / a1.u) / (a0.v / a0.u))
    real = ln(a1.r / a0.r)
    usd = ln(a1.u / a0.u)
    for lhs, rhs in ((nominal, volume + ticket + inflation), (nominal, volume + usd_ticket + fx),
                     (real, volume + ticket), (usd, volume + usd_ticket)):
        assert abs(lhs - rhs) < 1e-9, "decomposition identity broken"
    return dict(nominal=nominal, volume=volume, real_ticket=ticket, inflation=inflation,
                usd_ticket=usd_ticket, fx=fx, real=real, usd=usd,
                fx_beyond_inflation=fx - inflation)


def mix_split(c0: dict[str, Agg], c1: dict[str, Agg]) -> dict:
    """Midpoint shift-share of the change in the real average ticket.

    T = sum_i s_i * T_i  (s_i = volume share, T_i = channel real ticket), so exactly
    T1 - T0 = sum_i sbar_i * dT_i  (within)  +  sum_i Tbar_i * ds_i  (mix)."""
    assert set(c0) == set(c1), "channel sets differ between periods"
    q0, q1 = sum(a.q for a in c0.values()), sum(a.q for a in c1.values())
    within = mix = 0.0
    rows = []
    for ch in sorted(c0):
        s0, s1 = c0[ch].q / q0, c1[ch].q / q1
        t0, t1 = c0[ch].r / c0[ch].q, c1[ch].r / c1[ch].q
        w, m = (s0 + s1) / 2 * (t1 - t0), (t0 + t1) / 2 * (s1 - s0)
        within += w
        mix += m
        rows.append(dict(channel_code=ch, share_volume_base=s0, share_volume_comp=s1,
                         real_ticket_base=t0, real_ticket_comp=t1, within_ngn=w, mix_ngn=m))
    t_base = sum(a.r for a in c0.values()) / q0
    t_comp = sum(a.r for a in c1.values()) / q1
    assert abs((t_comp - t_base) - (within + mix)) < 1e-6 * max(1.0, abs(t_base))
    return dict(real_ticket_base=t_base, real_ticket_comp=t_comp, within_ngn=within, mix_ngn=mix, rows=rows)


def run(con: sqlite3.Connection) -> dict[str, list[dict]]:
    total, channel, mix_tot, mix_ch, contrib = [], [], [], [], []
    for p in periods(con):
        a0, a1 = agg_total(con, p.base), agg_total(con, p.comp)
        s = split(a0, a1)
        total.append(dict(period=p.label, kind=p.kind, months=a1.months, **_fmt(s)))
        c0, c1 = agg_channels(con, p.base), agg_channels(con, p.comp)
        for ch in sorted(c0):
            channel.append(dict(period=p.label, kind=p.kind, channel_code=ch, **_fmt(split(c0[ch], c1[ch]))))
            contrib.append(dict(period=p.label, kind=p.kind, channel_code=ch,
                                real_base=c0[ch].r, real_comp=c1[ch].r,
                                contribution_to_real_growth=(c1[ch].r - c0[ch].r) / a0.r,
                                usd_contribution=(c1[ch].u - c0[ch].u) / a0.u,
                                volume_contribution=(c1[ch].q - c0[ch].q) / a0.q))
        m = mix_split(c0, c1)
        dt = m["real_ticket_comp"] - m["real_ticket_base"]
        # log points of the real-ticket effect attributed pro rata to within and mix
        mix_tot.append(dict(period=p.label, kind=p.kind,
                            real_ticket_base=m["real_ticket_base"], real_ticket_comp=m["real_ticket_comp"],
                            change_ngn=dt, within_ngn=m["within_ngn"], mix_ngn=m["mix_ngn"],
                            within_log=s["real_ticket"] * m["within_ngn"] / dt if dt else 0.0,
                            mix_log=s["real_ticket"] * m["mix_ngn"] / dt if dt else 0.0))
        for r in m["rows"]:
            mix_ch.append(dict(period=p.label, kind=p.kind, **r))
    return dict(dc_total=total, dc_channel=channel, dc_ticket_mix=mix_tot, dc_ticket_mix_channel=mix_ch,
                dc_channel_contribution=contrib)


def _fmt(s: dict) -> dict:
    out = {}
    for k, v in s.items():
        out[f"{k}_log"] = v
        out[f"{k}_mult"] = math.exp(v)
    n = s["nominal"]
    for k in ("volume", "real_ticket", "inflation", "usd_ticket", "fx"):
        # a share of a near-zero total is meaningless (e.g. +808% of -1%), so it is left empty
        out[f"{k}_share_of_nominal"] = s[k] / n if abs(n) >= SHARE_MIN_NOMINAL_LOG else None
    return out


def write(con: sqlite3.Connection, results: dict[str, list[dict]], out_dir: Path) -> dict[str, int]:
    """Store each result as a warehouse table (for Power BI) and as CSV."""
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name, rows in results.items():
        cols = list(rows[0])
        con.execute(f"DROP TABLE IF EXISTS {name}")
        con.execute(f"CREATE TABLE {name} ({', '.join(f'{c} {_sql_type(rows, c)}' for c in cols)})")
        con.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(cols))})",
                        [tuple(r[c] for c in cols) for r in rows])
        with open(out_dir / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        counts[name] = len(rows)
    con.commit()
    return counts


def _sql_type(rows: list[dict], col: str) -> str:
    """Column type from the values (typed DDL is required by PostgreSQL, harmless in SQLite)."""
    vals = [r[col] for r in rows if r[col] is not None]
    if vals and all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
        return "BIGINT"
    if vals and all(isinstance(v, (int, float)) for v in vals):
        return "DOUBLE PRECISION"
    return "TEXT"


def print_summary(results: dict[str, list[dict]]) -> None:
    print("\nNominal growth = volume x real ticket x inflation  (multipliers; log shares in brackets)")
    for r in results["dc_total"]:
        sh = lambda k: "" if r[k + "_share_of_nominal"] is None else f"({r[k + '_share_of_nominal'] * 100:+.0f}%)"
        print(f"  {r['period']:<30} nominal x{r['nominal_mult']:.2f} = volume x{r['volume_mult']:.2f} {sh('volume')}"
              f"  ticket x{r['real_ticket_mult']:.2f} {sh('real_ticket')}  prices x{r['inflation_mult']:.2f} "
              f"{sh('inflation')}  | USD lens: USD ticket x{r['usd_ticket_mult']:.2f}  FX x{r['fx_mult']:.2f}"
              f"  -> real x{r['real_mult']:.2f}, USD x{r['usd_mult']:.2f}")


def chart(results: dict[str, list[dict]], path: Path) -> Path | None:
    """Stacked log-point contributions per period with the nominal total marked. Needs matplotlib."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    rows = results["dc_total"]
    groups = [[r for r in rows if r["kind"] != "span"], [r for r in rows if r["kind"] == "span"]]
    parts = [("volume_log", "Volume", "#257de0"), ("real_ticket_log", "Real average ticket", "#f47230"),
             ("inflation_log", "Inflation", "#00b894")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.4), dpi=150, sharey=True,
                             gridspec_kw={"width_ratios": [max(1, len(groups[0])), 1.4]})
    for ax, grp, title in zip(axes, groups, ["Year on year", "Whole window"]):
        x = list(range(len(grp)))
        pos = [0.0] * len(grp)
        neg = [0.0] * len(grp)
        for key, name, color in parts:
            vals = [r[key] * 100 for r in grp]
            bottoms = [pos[i] if v >= 0 else neg[i] for i, v in enumerate(vals)]
            ax.bar(x, vals, bottom=bottoms, width=0.5, color=color, label=name, edgecolor="white", linewidth=2)
            for i, v in enumerate(vals):
                if abs(v) >= 8:
                    ax.text(i, bottoms[i] + v / 2, f"{v:+.0f}", ha="center", va="center", fontsize=8,
                            color="#1a1a1a")
                if v >= 0:
                    pos[i] += v
                else:
                    neg[i] += v
        tot = [r["nominal_log"] * 100 for r in grp]
        xs = [i + 0.36 for i in x]
        ax.scatter(xs, tot, marker="D", s=40, color="#1a1a1a", zorder=3, label="Nominal growth (sum of the three)")
        for xi, t in zip(xs, tot):
            ax.text(xi + 0.08, t, f"{t:+.0f}", va="center", fontsize=8, color="#1a1a1a", fontweight="bold")
        ax.axhline(0, color="#9c9c9c", linewidth=1)
        ax.set_xticks(x, [r["period"].replace(" vs ", "\nvs ") for r in grp], fontsize=8)
        ax.set_xlim(-0.6, len(grp) - 0.2)
        ax.set_title(title, fontsize=9, loc="left", color="#555555")
        ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
        ax.set_axisbelow(True)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(axis="y", labelsize=8, colors="#555555", length=0)
    axes[0].set_ylabel("Log points (100 x ln ratio)", fontsize=9, color="#555555")
    fig.suptitle("What drove nominal growth in Nigerian payment value (five like-for-like channels)",
                 fontsize=11, x=0.01, ha="left")
    axes[0].legend(frameon=False, fontsize=8, ncol=4, loc="upper left", bbox_to_anchor=(0, -0.15))
    fig.text(0.01, 0.005, "Source: CBN QSB table A9 (payments), NBS CPI (2024=100). Log points add up exactly; "
             "+69 log points = x2.0. Real average ticket is in 2024 naira.", fontsize=7, color="#777777")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)
    return path
