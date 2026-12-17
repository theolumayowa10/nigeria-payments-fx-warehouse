"""Render the dashboard design as HTML: the mockup (with data) and the background (charts hidden).

Dev tool, not needed to open the report. Needs pandas, plus vega, vega-lite and vega-embed from npm:
    npm install --prefix /tmp/vega vega@5 vega-lite@5 vega-embed@6
    python powerbi/design/render_design.py --node-modules /tmp/vega/node_modules
    node powerbi/design/render_design.js    # screenshots bg_*.png, mockup_*.png and layout.json into this folder
Segoe UI (Power BI's font) is not on Linux. For a mockup that looks like Desktop, pass --font-dir with Microsoft's
open-source Selawik (its Segoe UI fallback, same metrics): npm pack @fontsource/selawik, untar, --font-dir package/files.
The same Vega-Lite specs (powerbi/deneb_v3.py) drive the Deneb visuals, so the mockup is what Power BI shows.
"""
import argparse, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pandas as pd, deneb_v3 as S
ap = argparse.ArgumentParser(); ap.add_argument('--node-modules', default='/tmp/vega/node_modules'); ap.add_argument('--out', default=str(HERE / 'build')); ap.add_argument('--theme', default='blue', choices=['green', 'blue'])
ap.add_argument('--font-dir', default=None, help='folder with Selawik woff2 files (npm pack @fontsource/selawik), used as a Segoe UI stand-in')
A = ap.parse_args(); OUT = Path(A.out) / A.theme; OUT.mkdir(parents=True, exist_ok=True); S.set_theme(A.theme)
X = str(HERE.parents[1] / 'exports' / 'powerbi') + '/'
p = pd.read_csv(X+'fact_payments.csv'); d = pd.read_csv(X+'dim_date.csv'); c = pd.read_csv(X+'dim_channel.csv')
m = p.merge(d, on='date_key').merge(c, on='channel_key'); core = m[(m.in_core_total == 1) & (m.is_core_window == 1)]
yr = core.groupby('year')[['value_ngn', 'value_ngn_real_2024', 'value_usd', 'volume']].sum()
k, k4, k1 = yr.loc[2025], yr.loc[2024], yr.loc[2021]
mon = core.groupby('month_start')[['value_ngn', 'value_ngn_real_2024']].sum().reset_index()
area = [{'month': r.month_start, 'nominal': r.value_ngn/1e12, 'real': r.value_ngn_real_2024/1e12, 'hv': k.value_ngn/1e12, 'hd': k.value_ngn/k4.value_ngn-1} for r in mon.itertuples()]
# full monthly real (include pre-window for lags)
allc = m[m.in_core_total == 1].groupby('month_start').value_ngn_real_2024.sum()
g = (allc/allc.shift(12)-1).dropna()
rg = k.value_ngn_real_2024/k4.value_ngn_real_2024-1
yoy = [{'m': i[:7], 'g': v, 'r': allc[i]/1e12, 'rl': allc.shift(12)[i]/1e12, 'hv': rg} for i, v in g.items() if '2023-01' <= i[:7] <= '2026-03']
yc = core.groupby(['year', 'channel_code']).agg(v=('value_ngn', 'sum'), n=('volume', 'sum'), r=('value_ngn_real_2024', 'sum'))
yc['vs'] = yc.v/yc.groupby('year').v.transform('sum'); yc['ns'] = yc.n/yc.groupby('year').n.transform('sum'); yc['tk'] = yc.r/yc.n
y5, y4, y1 = yc.loc[2025], yc.loc[2024], yc.loc[2021]
don1 = [{'channel': ch, 'v': y5.loc[ch, 'v']/1e12, 'p': y4.loc[ch, 'v']/1e12} for ch in S.CHANNELS]
don2 = [{'channel': ch, 'v': y5.loc[ch, 'n']/1e9, 'p': y4.loc[ch, 'n']/1e9} for ch in S.CHANNELS]
score = [{'channel': ch, 'v': y5.loc[ch, 'v']/1e12, 'share': y5.loc[ch, 'vs'], 'n': y5.loc[ch, 'n']/1e9, 'yoy': y5.loc[ch, 'v']/y4.loc[ch, 'v']-1, 'tk': y5.loc[ch, 'tk']/1e3} for ch in S.CHANNELS]
tk = [{'year': int(yy), 'channel': ch, 't': r.tk/1e3} for (yy, ch), r in yc.iterrows()]
mc = core.groupby(['month_start', 'channel_code']).volume.sum().reset_index()
pm = y5.loc['POS', 'ns']+y5.loc['MOBILE', 'ns']; pm4 = y4.loc['POS', 'ns']+y4.loc['MOBILE', 'ns']
shr = [{'month': r.month_start, 'channel': r.channel_code, 'n': r.volume} for r in mc.itertuples()]
dt = pd.read_csv(X+'decomposition_total.csv'); t = dt[dt.kind == 'annual'] if 'kind' in dt else dt
row = dt[dt.period == '2025 vs 2021'].iloc[0].to_dict()
mult = [dict(k=1, step='Number of payments', mult=row['volume_mult'], kind='up'), dict(k=2, step='Real size of a payment', mult=row['real_ticket_mult'], kind='up'),
        dict(k=3, step='Prices (CPI)', mult=row['inflation_mult'], kind='up'), dict(k=4, step='Naira per US dollar', mult=row['fx_mult'], kind='fx')]
for r_ in mult: r_.update(n=row['nominal_mult'], r=row['volume_mult']*row['real_ticket_mult'], u=row['usd_mult'])
cpi = pd.read_csv(X+'fact_cpi.csv'); cpi = cpi[cpi.cpi_series == 'HEADLINE'].merge(d, on='date_key')
c25 = float(cpi[cpi.date_key == 202512].cpi_index_2024.iloc[0]); c24 = float(cpi[cpi.date_key == 202412].cpi_index_2024.iloc[0])
cp = [{'month': r.month_start, 'cpi': r.cpi_index_2024, 'hv': c25, 'hd': c25/c24-1} for r in cpi.itertuples() if r.year >= 2021 and r.date_key <= 202603]
fx = pd.read_csv(X+'fact_fx_monthly.csv'); fx = fx[fx.is_primary == 1].merge(d, on='date_key')
f5, f4 = fx[fx.year == 2025].usd_ngn_avg.mean(), fx[fx.year == 2024].usd_ngn_avg.mean()
fxr = [{'month': r.month_start, 'fx': r.usd_ngn_avg, 'hv': f5, 'hd': f5/f4-1} for r in fx.itertuples() if r.year >= 2021 and r.date_key <= 202603]
tick = lambda yrow: yrow.value_ngn_real_2024/yrow.volume
sig1 = [dict(k=1, icon='down', tint='red', title='Real value, 2025', sub='vs 2024, in 2024 prices', val=f"{rg:+.1%}".replace('-', '−'), tone='bad'),
        dict(k=2, icon='swap', tint='teal', title='Number of payments', sub='2025 vs 2021', val=f"{k.volume/k1.volume:.2f}x", tone='good'),
        dict(k=3, icon='receipt', tint='purple', title='Real size of a payment', sub=f"₦{tick(k1)/1e3:.1f}k → ₦{tick(k)/1e3:.1f}k", val=f"{tick(k)/tick(k1)-1:+.0%}".replace('-', '−'), tone='bad'),
        dict(k=4, icon='percent', tint='amber', title='Consumer prices', sub='2025 vs 2021', val=f"{row['inflation_mult']:.2f}x", tone='neutral'),
        dict(k=5, icon='dollar', tint='blue', title='Naira per US dollar', sub='2025 vs 2021 average', val=f"{row['fx_mult']:.2f}x", tone='bad')]
pp = lambda a, b: f"{(a-b)*100:+.1f} pp".replace('-', '−')
sig2 = [dict(k=1, icon='card', tint='teal', title='POS share', sub=f"Payments: {y1.loc['POS','ns']:.1%} → {y5.loc['POS','ns']:.1%}", val=pp(y5.loc['POS','ns'], y1.loc['POS','ns']), tone='good'),
        dict(k=2, icon='phone', tint='blue', title='Mobile share', sub=f"Payments: {y1.loc['MOBILE','ns']:.1%} → {y5.loc['MOBILE','ns']:.1%}", val=pp(y5.loc['MOBILE','ns'], y1.loc['MOBILE','ns']), tone='good'),
        dict(k=3, icon='globe', tint='teal', title='Web share', sub=f"Payments: {y1.loc['WEB','ns']:.1%} → {y5.loc['WEB','ns']:.1%}", val=pp(y5.loc['WEB','ns'], y1.loc['WEB','ns']), tone='neutral'),
        dict(k=4, icon='pie', tint='purple', title='Web share', sub=f"Value: {y1.loc['WEB','vs']:.1%} → {y5.loc['WEB','vs']:.1%}", val=pp(y5.loc['WEB','vs'], y1.loc['WEB','vs']), tone='neutral'),
        dict(k=5, icon='cash', tint='amber', title='ATM real ticket, 2025', sub=f"₦{y4.loc['ATM','tk']/1e3:.1f}k → ₦{y5.loc['ATM','tk']/1e3:.1f}k, flagged", val=f"{y5.loc['ATM','tk']/y4.loc['ATM','tk']-1:+.0%}", tone='neutral')]
T = lambda v, dd: [{'v': v, 'd': dd}]
td1 = [T(k.value_ngn/1e12, k.value_ngn/k4.value_ngn-1), T(k.value_ngn_real_2024/1e12, rg), T(k.value_usd/1e9, k.value_usd/k4.value_usd-1),
       T(k.volume/1e9, k.volume/k4.volume-1), T(tick(k)/1e3, tick(k)/tick(k4)-1)]
td2 = [T(y5.loc['WEB','vs'], y5.loc['WEB','vs']-y4.loc['WEB','vs']), T(pm, pm-pm4), T(y5.loc['POS','n']/1e9, y5.loc['POS','n']/y4.loc['POS','n']-1),
       T(y5.loc['MOBILE','n']/1e9, y5.loc['MOBILE','n']/y4.loc['MOBILE','n']-1), T(f5, f5/f4-1)]
DATA = {f'k1{i}': x for i, x in enumerate(td1)}
DATA.update({f'k2{i}': x for i, x in enumerate(td2)})
DATA.update(a1=area, b1=don1, c1=sig1, d1=mult, e1=score, f1=yoy, a2=shr, b2=don2, c2=sig2, d2=tk, e2=cp, f2=fxr)
for rows in DATA.values():
    for r_ in rows: r_.setdefault('y', 2025)   # the Year in focus slicer's default
PS = S.page_specs()
charts = {kk: (PS[kk], DATA[kk]) for kk in PS}
specs = {}
for kk, (s, data) in charts.items():
    s = json.loads(json.dumps(s, default=float)); s['$schema'] = 'https://vega.github.io/schema/vega-lite/v5.json'
    s['data'] = {'values': json.loads(json.dumps(data, default=float))}; s['config'] = S.CONFIG
    s['width'] = 'container'; s['height'] = 'container'; s['autosize'] = {'type': 'fit', 'contains': 'padding'}
    specs[kk] = s

# Plain report layout: a top bar with page tabs and the slicers, a finding as the page title, one headline number
# beside a strip of four smaller ones, a wide main chart, and a footer that carries the sources and the author.
# Flat white cards with a thin border; no glass, glow, gradients, icons or badges.
W, M, GAP = 1440, 32, 16
def card(id_, x, y, w, h, title, sub, pad=18):
    return (f'<div class="card" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><div class="ct">{title}</div><div class="cs">{sub}</div>'
            f'<div class="ch" style="left:{pad}px;right:{pad}px;top:68px;bottom:{pad - 6}px"><div id="{id_}" style="width:100%;height:100%"></div></div></div>')
def row(y, h, ws, items):
    out, x = '', M
    for w, it in zip(ws, items):
        out += card(it[0], x, y, w, h, *it[1:]); x += w + GAP
    return out
def kpis(pre, lead, rest):
    y, h, hw = 156, 128, 440
    out = f'<div class="card lead" style="left:{M}px;top:{y}px;width:{hw}px;height:{h}px"><div class="ch" style="left:22px;right:22px;top:12px;bottom:8px"><div id="{pre}{lead}" style="width:100%;height:100%"></div></div></div>'
    x0 = M + hw + GAP; sw = W - M - x0; cw = sw / len(rest)
    out += f'<div class="card" style="left:{x0}px;top:{y}px;width:{sw}px;height:{h}px">'
    for i, k in enumerate(rest):
        if i:
            out += f'<div class="vr" style="left:{i * cw:.1f}px"></div>'
        out += f'<div class="ch" style="left:{i * cw + 20:.1f}px;width:{cw - 36:.1f}px;top:20px;bottom:14px"><div id="{pre}{k}" style="width:100%;height:100%"></div></div>'
    return out + '</div>'
CHEV = '<svg width="10" height="10" viewBox="0 0 10 10"><path d="M2 3.5 5 6.5 8 3.5" fill="none" style="stroke:var(--muted)" stroke-width="1.4" stroke-linecap="round"/></svg>'
SLICERS = [('s_year', 'Year in focus', 110, f'<div class="dd"><span>2025</span>{CHEV}</div>'),
           ('s_chan', 'Channels', 170, f'<div class="dd"><span>All</span>{CHEV}</div>'),
           ('s_months', 'Trend window', 260, '<div class="rng"><span class="db">1/1/2021</span><span class="db">3/1/2026</span></div>')]
def top(active, title, sub):
    tabs, x = '', 264
    for i, t in enumerate(['Growth', 'Channels']):
        tabs += f'<div class="nav{" on" if i == active else ""}" style="left:{x}px;width:108px"><span>{t}</span></div>'; x += 108 + 10
    sl, x = '', W - M
    for id_, lab, w, mock in reversed(SLICERS):
        x -= w
        sl = f'<div class="fl" style="left:{x}px">{lab}</div><div class="fs" id="{id_}" style="left:{x}px;width:{w}px">{mock}</div>' + sl
        x -= 16
    return (f'<div class="bar"></div><div class="brand">Nigeria Payments &amp; FX</div>{tabs}{sl}'
            f'<div class="abs" style="left:{M}px;top:92px"><h1>{title}</h1><div class="sub">{sub}</div></div>')
FOOT = ('<div class="foot"><span>Source: Central Bank of Nigeria; National Bureau of Statistics. Monthly, Jan 2021 to Mar 2026. '
        'Core channels: Web, Mobile, POS, ATM, Cheque.</span></div>'
        '<div class="foot r"><span>23 warehouse checks passed, 4 warnings shown</span><span>·</span>'
        '<span>Built by Mayowa Oluyole</span><span>·</span><span class="btn">Code on GitHub</span></div>')
R2, R3 = (300, 316, [760, 296, 288]), (632, 288, [480, 440, 424])
p1 = top(0, 'Payments boomed in naira since 2021, but most of the growth is inflation',
         'Core payment value, volume and ticket size, in nominal naira, 2024 prices and US dollars.') + kpis('k1', 1, [0, 2, 3, 4]) + \
    row(*R2, [('a1', 'Nominal value keeps climbing while real value has flattened', 'Core payments value per month, ₦ trillion'),
              ('b1', 'Web transfers carry most of the value', 'Value by channel in the year in focus'),
              ('c1', 'What changed since 2021', 'Year in focus vs 2021')]) + \
    row(*R3, [('d1', 'Prices and volume did the multiplying', 'What multiplied core value since 2021'),
              ('e1', 'How each channel did', 'Year in focus: value, and change vs the year before'),
              ('f1', 'Real growth turned negative in 2025', 'Real value vs the same month a year earlier, 2024 prices')]) + FOOT
p2 = top(1, 'Nigerians are moving from web transfers to POS and mobile',
         'Where payments happen, how that mix has shifted, and what each payment is worth in 2024 prices.') + kpis('k2', 1, [0, 2, 3, 4]) + \
    row(*R2, [('a2', 'POS and mobile took share from web transfers', 'Share of core payments by count, per month'),
              ('b2', 'Web transfers still lead on count', 'Payments by channel in the year in focus'),
              ('c2', 'Shifts since 2021', 'Year in focus vs 2021')]) + \
    row(*R3, [('d2', 'Mobile payments got smaller in real terms', 'Average payment, 2024 prices. Cheque (about ₦1.2m) left out.'),
              ('e2', 'Prices have kept rising since 2021', 'Headline CPI, 2024 = 100 (NBS, rebased)'),
              ('f2', 'The naira lost most of its value in 2023 and 2024', 'Naira per US dollar, CBN official window, monthly average')]) + FOOT
ROOT = ':root{--ink:#0B0B45;--muted:#4A4F7A;--line:#C5C9E8;--page:#00008B;--card:#DADAF2;--mid:#A3B5D9;--acc:#F28C28}'
FONT_FACE = ''.join(f'@font-face{{font-family:"Segoe UI";font-weight:{w};src:url("file://{Path(A.font_dir).resolve()}/selawik-latin-{w}-normal.woff2")}}'
                    for w in (400, 600, 700)) if A.font_dir else ''
N = A.node_modules.rstrip('/') + '/'
html = f'''<!doctype html><html><head><meta charset="utf-8">
<script src="file://{N}vega/build/vega.min.js"></script><script src="file://{N}vega-lite/build/vega-lite.min.js"></script><script src="file://{N}vega-embed/build/vega-embed.min.js"></script>
<style>
{FONT_FACE}
{ROOT}
body{{margin:0;background:#101060;font-family:"Segoe UI",Selawik,"Helvetica Neue",Arial,sans-serif;color:var(--ink)}}
.page{{position:relative;width:1440px;height:960px;overflow:hidden;margin-bottom:20px;background:var(--page)}}
.abs{{position:absolute}} h1{{font-size:24px;font-weight:600;margin:0;color:#fff}} .sub{{font-size:13px;color:var(--mid);margin-top:6px}}
.bar{{position:absolute;left:0;top:0;width:1440px;height:72px;border-bottom:1px solid rgba(163,181,217,.35);box-sizing:border-box}}
.brand{{position:absolute;left:32px;top:25px;font-size:16px;font-weight:600;color:#fff}}
.nav{{position:absolute;top:19px;height:34px;box-sizing:border-box;border-radius:4px;border:1px solid var(--mid);display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:600;color:var(--card)}}
.nav.on{{background:var(--acc);border-color:var(--acc);color:var(--ink)}}
.fl{{position:absolute;top:8px;font-size:11px;color:var(--mid)}}
.fs{{position:absolute;top:27px;height:36px}}
.dd{{height:30px;box-sizing:border-box;background:var(--card);border-radius:3px;display:flex;align-items:center;justify-content:space-between;padding:0 10px;font-size:12.5px}}
.rng{{display:flex;gap:8px}} .db{{flex:1;height:30px;box-sizing:border-box;background:var(--card);border-radius:3px;font-size:12px;display:flex;align-items:center;padding-left:8px}}
.card{{position:absolute;box-sizing:border-box;background:var(--card);border-radius:6px}}
.card.lead{{border-left:5px solid var(--acc)}}
.ch{{position:absolute}} .vr{{position:absolute;top:18px;bottom:18px;width:1px;background:var(--line)}}
.ct{{position:absolute;left:18px;right:18px;top:16px;font-size:14px;font-weight:600}} .cs{{position:absolute;left:18px;right:18px;top:38px;font-size:12px;color:var(--muted)}}
.foot{{position:absolute;left:32px;top:932px;font-size:11px;color:var(--mid);display:flex;gap:6px}} .foot.r{{left:auto;right:32px}}
.btn{{color:var(--acc)}}
</style></head><body>
''' + ''.join(f'<div class="page" id="pg{i}">{body}</div>' for i, body in [(1, p1), (2, p2)]) + '''
<script>
const specs = ''' + json.dumps(specs) + ''';
Promise.all(Object.entries(specs).map(([k, s]) => vegaEmbed('#' + k, s, {actions: false, renderer: 'svg'}).catch(e => { document.body.dataset.err = (document.body.dataset.err || '') + k + ':' + e.message + ' | '; })))
 .then(() => setTimeout(() => document.body.dataset.done = 1, 600));
</script></body></html>'''
(OUT / 'mockup.html').write_text(html, encoding='utf-8')
# The background keeps shapes only: every word on the page is a native Power BI text box (Segoe UI),
# placed by build_pbip.py from the 'texts' that render_design.js measures in mockup.html.
(OUT / 'background.html').write_text(html.replace('</style>', '.ch,.fs{visibility:hidden} .page *{-webkit-text-fill-color:transparent}</style>'), encoding='utf-8')
print('wrote', OUT)
