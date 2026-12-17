"""Render the dashboard design as HTML: the mockup (with data) and the background (charts hidden).

Dev tool, not needed to open the report. Needs pandas, plus vega, vega-lite and vega-embed from npm:
    npm install --prefix /tmp/vega vega@5 vega-lite@5 vega-embed@6
    python powerbi/design/render_design.py --node-modules /tmp/vega/node_modules
    node powerbi/design/render_design.js    # screenshots bg_*.png, mockup_*.png and layout.json into this folder
Segoe UI, Power BI's font, is not on Linux. For a mockup that looks like Desktop, pass --font-dir with Microsoft's
open-source Selawik (its Segoe UI stand-in, same metrics): npm pack @fontsource/selawik, untar, --font-dir package/files.
The same Vega-Lite specs (powerbi/deneb_v3.py) drive the Deneb visuals, so the mockup is what Power BI shows.
"""
import argparse, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pandas as pd, deneb_v3 as S
ap = argparse.ArgumentParser(); ap.add_argument('--node-modules', default='/tmp/vega/node_modules'); ap.add_argument('--out', default=str(HERE / 'build')); ap.add_argument('--theme', default='blue', choices=['green', 'blue'])
ap.add_argument('--font-dir', default=None, help='folder with Selawik woff2 files, a stand-in for Segoe UI in the mockup (see the docstring)')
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

def svg(icon, size=18, color='currentColor', sw=0.16):
    return f'<svg width="{size}" height="{size}" viewBox="-1.25 -1.25 2.5 2.5" fill="none" style="stroke:{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"><path d="{S.ICON[icon]}"/></svg>'
W0, MX, GAP = 1152, 256, 20
def card(id_, x, y, w, h, title=None, sub=None, pill=None, pad=24, top=None):
    head = ''
    if title:
        head = f'<div class="ct">{title}</div>' + (f'<div class="cs">{sub}</div>' if sub else '') + (f'<span class="pill">{pill}</span>' if pill else '')
    t = top if top is not None else (74 if sub else 60) if title else pad
    return f'<div class="card" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{head}<div class="ch" style="left:{pad}px;right:{pad}px;top:{t}px;bottom:{pad - 4}px"><div id="{id_}" style="width:100%;height:100%"></div></div></div>'
def tiles(pre, lead=1, lead_w=360):
    """The headline tile (slot lead) comes first and wide; the other four share the rest of the row."""
    w = (W0 - lead_w - 4*GAP)/4
    order, out, x = [lead] + [i for i in range(5) if i != lead], '', MX
    for i in order:
        ww = lead_w if i == lead else w
        out += f'<div class="card" style="left:{x:.1f}px;top:116px;width:{ww:.1f}px;height:122px"><div class="ch" style="left:0;right:0;top:4px;bottom:4px"><div id="{pre}{i}" style="width:100%;height:100%"></div></div></div>'
        x += ww + GAP
    return out
def row(y, h, ws, items):
    out, x = '', MX
    for w, it in zip(ws, items):
        out += card(it[0], x, y, w, h, *it[1:]); x += w + GAP
    return out
def side(active):
    nav = ''.join(f'<div class="nav{" on" if i == active else ""}">{svg(ic, 18)}<span>{t}</span></div>' for i, (t, ic) in enumerate([('Growth', 'up'), ('Channels', 'pie')]))
    info = ''.join(f'<div class="info">{svg(ic, 15)}<span>{t}</span></div>' for ic, t in [('doc', 'CBN and NBS data only'), ('pulse', 'Monthly, Jan 2021 to Mar 2026'), ('card', 'Core: Web, Mobile, POS, ATM, Cheque')])
    return f'''<div class="side">
 <div class="logo"><div class="mark">{svg('naira', 20, 'white', 0.2)}</div><div><div class="lt">NG Payments</div><div class="ls">&amp; FX warehouse</div></div></div>
 <div class="navs">{nav}</div>
 <div class="sec">ABOUT THE DATA</div>{info}
 <div class="dq"><div class="dqi">{svg('pulse', 18, 'var(--acc)')}</div><div class="dqt">Data quality</div>
  <div class="dqs">23 warehouse checks, 0 blocking failures. 4 warnings are kept visible, not hidden.</div>
  <div class="btn">View on GitHub <span>›</span></div></div>
 <div class="me"><div class="av">M</div><div><div class="mb">Built by</div><div class="mt">Mayowa Oluyole</div><div class="ms">Python · SQL · Power BI</div></div></div>
</div>'''
CHEV = '<svg width="10" height="10" viewBox="0 0 10 10"><path d="M2 3.5 5 6.5 8 3.5" fill="none" style="stroke:var(--muted)" stroke-width="1.4" stroke-linecap="round"/></svg>'
SLICERS = [('s_year', 'Year in focus', 132, f'<div class="dd"><span>2025</span>{CHEV}</div>'),
           ('s_chan', 'Channels', 190, f'<div class="dd"><span>All core channels</span>{CHEV}</div>'),
           ('s_months', 'Trend window', 296, '<div class="rng"><span class="db">1/1/2021</span><span class="db">3/1/2026</span></div><div class="sl"><i></i><b style="left:0"></b><b style="right:0"></b></div>')]
def head(title, sub):
    x, out = 1408, ''
    for id_, lab, w, mock in reversed(SLICERS):
        x -= w
        out = f'<div class="flt" style="left:{x}px;top:30px;width:{w}px;height:76px"><div class="fl">{lab}</div><div class="fs" id="{id_}">{mock}</div></div>' + out
        x -= 10
    return f'''<div class="abs" style="left:{MX + 2}px;top:38px"><h1>{title}</h1><div class="sub">{sub}</div></div>{out}'''
p1 = side(0) + head('Payments growth vs inflation', 'Is the boom in Nigeria’s card and digital payments real, or is it just higher prices?') + tiles('k1') + \
    row(258, 366, [522, 320, 270], [('a1', 'Payments value: nominal vs real', 'Monthly, ₦ trillion'), ('b1', 'Value by channel', 'Share of value in the year in focus'), ('c1', 'Biggest changes', 'Year in focus vs 2021')]) + \
    row(644, 284, [380, 366, 366], [('d1', 'Why value grew since 2021', None), ('e1', 'Channel performance, year in focus', None), ('f1', 'Real growth vs a year earlier', 'Each month vs the same month a year before, in 2024 prices')])
p2 = side(1) + head('Where Nigerians pay', 'How payments split across channels, and what each payment is really worth.') + tiles('k2') + \
    row(258, 366, [522, 320, 270], [('a2', 'Share of payments by channel', 'Monthly, by number of payments'), ('b2', 'Payments by channel', 'Share of payments in the year in focus'), ('c2', 'Share gained or lost', 'Year in focus vs 2021')]) + \
    row(644, 284, [380, 366, 366], [('d2', 'Average payment, 2024 prices', 'By channel. Cheque (≈₦1.2m) left out.'), ('e2', 'Consumer prices (CPI)', 'Headline index, 2024 = 100. NBS, rebased'), ('f2', 'Exchange rate (₦ per US$)', 'CBN official window, monthly average')])
THEME_CSS = {
    'green': dict(ink='#14302C', sub='#5E7472', muted='#76888A', nav='#3E5654', line='#E3ECEB', acc='#0D9488', **{'acc-d': '#0B6F66', 'acc-rgb': '13,148,136'},
                  sh='31,84,80', g1='#0B7D73', g2='#3FBFB0', sec='#A0AFAF', icon='#8FA2A1', soft='#DDF3F0', btn='#0D7F75', av='#CDEDE8', out='#cfdedd',
                  glow='rgba(190,228,224,.55)', bg1='#CFE9E5', bg2='#E3F1F2', bg3='#D6E7EE'),
    # #F0F8FF canvas, #007FFF brand, #66CCFF only as the light end of the logo gradient and the glow
    'blue': dict(ink='#0B1B33', sub='#52637A', muted='#6B7C93', nav='#33465F', line='#E1EAF5', acc='#007FFF', **{'acc-d': '#0062CC', 'acc-rgb': '0,127,255'},
                 sh='22,62,120', g1='#007FFF', g2='#66CCFF', sec='#9AAAC0', icon='#8EA0B8', soft='#E5F1FF', btn='#007FFF', av='#DCEBFF', out='#E3EFFC',
                 glow='rgba(102,204,255,.22)', bg1='#E2EFFD', bg2='#F0F8FF', bg3='#E1EDFB'),
}
FONT_FACE = ''.join(f'@font-face{{font-family:"Segoe UI";font-weight:{w};src:url("file://{Path(A.font_dir).resolve()}/selawik-latin-{w}-normal.woff2")}}'
                    for w in (400, 600, 700)) if A.font_dir else ''
ROOT = ':root{' + ';'.join(f'--{k}:{v}' for k, v in THEME_CSS[A.theme].items()) + '}'
N = A.node_modules.rstrip('/') + '/'
html = f'''<!doctype html><html><head><meta charset="utf-8">
<script src="file://{N}vega/build/vega.min.js"></script><script src="file://{N}vega-lite/build/vega-lite.min.js"></script><script src="file://{N}vega-embed/build/vega-embed.min.js"></script>
<style>
{FONT_FACE}
{ROOT}
body{{margin:0;background:var(--out);font-family:"Segoe UI",sans-serif;color:var(--ink)}}
.page{{position:relative;width:1440px;height:960px;overflow:hidden;margin-bottom:20px;
 background:radial-gradient(900px 500px at 8% 105%,rgba(255,255,255,.75),transparent 60%),radial-gradient(700px 420px at 92% -8%,rgba(255,255,255,.7),transparent 60%),
 radial-gradient(600px 400px at 60% 55%,var(--glow),transparent 70%),linear-gradient(140deg,var(--bg1) 0%,var(--bg2) 45%,var(--bg3) 100%)}}
.waves{{position:absolute;inset:0;pointer-events:none}}
.frame{{position:absolute;left:14px;top:14px;right:14px;bottom:14px;border-radius:28px;background:rgba(255,255,255,.28);border:1px solid rgba(255,255,255,.75);box-shadow:0 20px 60px rgba(var(--sh),.10);backdrop-filter:blur(6px)}}
.abs{{position:absolute}} h1{{font-size:27px;font-weight:600;margin:0;letter-spacing:-.4px}} .sub{{font-size:13px;color:var(--sub);margin-top:6px}}
.card{{position:absolute;box-sizing:border-box;background:rgba(255,255,255,.66);backdrop-filter:blur(18px);border:1px solid rgba(255,255,255,.9);border-radius:18px;
 box-shadow:0 10px 28px rgba(var(--sh),.07),inset 0 1px 0 rgba(255,255,255,.7)}}
.ch{{position:absolute}} .ct{{position:absolute;left:24px;top:22px;font-size:15px;font-weight:600}} .cs{{position:absolute;left:24px;top:44px;font-size:11.5px;color:var(--muted)}}
.pill{{position:absolute;right:16px;top:14px;font-size:11px;color:var(--nav);background:rgba(255,255,255,.85);border:1px solid var(--line);border-radius:9px;padding:5px 10px;box-shadow:0 1px 2px rgba(var(--sh),.05)}}
.chips{{display:flex;gap:10px}} .chip{{display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--ink);background:rgba(255,255,255,.72);border:1px solid rgba(255,255,255,.95);border-radius:12px;padding:9px 14px;box-shadow:0 4px 14px rgba(var(--sh),.06)}} .chip b{{color:var(--muted);font-weight:400;margin-left:4px}}
.flt{{position:absolute;box-sizing:border-box;background:rgba(255,255,255,.72);border:1px solid rgba(255,255,255,.95);border-radius:14px;box-shadow:0 4px 14px rgba(var(--sh),.06)}}
.fl{{position:absolute;left:14px;top:9px;font-size:9.5px;letter-spacing:.7px;text-transform:uppercase;font-weight:600;color:var(--sec)}}
.fs{{position:absolute;left:8px;right:8px;top:25px;bottom:6px}}
.dd{{margin:3px 4px 0;height:30px;box-sizing:border-box;border:1px solid var(--line);background:#fff;border-radius:9px;display:flex;align-items:center;justify-content:space-between;padding:0 10px;font-size:12.5px;color:var(--ink)}}
.rng{{display:flex;gap:8px;margin:1px 4px 0}} .db{{flex:1;height:22px;border:1px solid var(--line);background:#fff;border-radius:7px;font-size:11px;display:flex;align-items:center;padding-left:8px;color:var(--ink)}}
.sl{{position:relative;margin:9px 10px 0;height:4px;border-radius:2px;background:var(--acc)}} .sl b{{position:absolute;top:-5px;width:14px;height:14px;border-radius:50%;background:#fff;border:2px solid var(--acc);box-sizing:border-box;margin:0 -7px}}
.side{{position:absolute;left:30px;top:30px;width:202px;bottom:30px;border-radius:22px;background:rgba(255,255,255,.5);border:1px solid rgba(255,255,255,.9);backdrop-filter:blur(16px);box-shadow:0 10px 30px rgba(var(--sh),.06)}}
.logo{{display:flex;gap:11px;align-items:center;margin:26px 0 0 22px}} .mark{{width:38px;height:38px;border-radius:11px;background:linear-gradient(135deg,var(--g1),var(--g2));display:flex;align-items:center;justify-content:center;box-shadow:0 6px 14px rgba(var(--acc-rgb),.3)}}
.lt{{font-size:16px;font-weight:600;letter-spacing:-.2px}} .ls{{font-size:11px;color:var(--muted);margin-top:1px}}
.navs{{margin:30px 12px 0}} .nav{{display:flex;gap:12px;align-items:center;font-size:13.5px;color:var(--nav);padding:11px 14px;border-radius:12px;margin-bottom:4px}} .nav svg{{color:var(--sub)}}
.nav.on{{background:rgba(var(--acc-rgb),.11);color:var(--acc-d);font-weight:600}} .nav.on svg{{color:var(--acc)}}
.sec{{font-size:10px;letter-spacing:.8px;color:var(--sec);font-weight:600;margin:26px 0 8px 26px}}
.info{{display:flex;gap:10px;align-items:flex-start;font-size:11.5px;color:var(--sub);margin:0 18px 10px 26px;line-height:1.35}} .info svg{{flex:none;color:var(--icon);margin-top:1px}}
.dq{{position:absolute;left:14px;right:14px;bottom:86px;border-radius:16px;background:rgba(255,255,255,.75);border:1px solid rgba(255,255,255,.95);padding:16px;box-shadow:0 6px 18px rgba(var(--sh),.06)}}
.dqi{{width:34px;height:34px;border-radius:50%;background:var(--soft);display:flex;align-items:center;justify-content:center}} .dqt{{font-size:13.5px;font-weight:600;margin-top:10px}}
.dqs{{font-size:11px;color:var(--sub);line-height:1.45;margin-top:5px}} .btn{{margin-top:12px;background:var(--btn);color:#fff;font-size:12px;font-weight:600;border-radius:10px;padding:9px 12px;display:flex;justify-content:space-between}}
.me{{position:absolute;left:14px;right:14px;bottom:16px;display:flex;gap:9px;align-items:center;border-radius:14px;background:rgba(255,255,255,.6);padding:9px 11px}}
.av{{flex:none;width:32px;height:32px;border-radius:50%;background:var(--av);color:var(--acc-d);font-weight:600;display:flex;align-items:center;justify-content:center}} .mb{{font-size:9.5px;color:var(--muted)}} .mt{{font-size:12.5px;white-space:nowrap;font-weight:600}} .ms{{font-size:9.5px;white-space:nowrap;color:var(--muted)}}
</style></head><body>
<svg width="0" height="0" style="position:absolute"><defs><filter id="bl"><feGaussianBlur stdDeviation="18"/></filter></defs></svg>
''' + ''.join(f'''<div class="page" id="pg{i}"><svg class="waves" viewBox="0 0 1440 960"><g filter="url(#bl)" fill="none" stroke="white" stroke-opacity=".55">
<path d="M-60 820 C 260 700, 420 980, 760 860 S 1250 760, 1520 900" stroke-width="70"/><path d="M-80 120 C 240 40, 520 220, 860 90 S 1300 20, 1520 120" stroke-width="40" stroke-opacity=".4"/></g></svg>
<div class="frame"></div>{body}</div>''' for i, body in [(1, p1), (2, p2)]) + '''
<script>
const specs = ''' + json.dumps(specs) + ''';
Promise.all(Object.entries(specs).map(([k, s]) => vegaEmbed('#' + k, s, {actions: false, renderer: 'svg'}).catch(e => { document.body.dataset.err = (document.body.dataset.err || '') + k + ':' + e.message + ' | '; })))
 .then(() => setTimeout(() => document.body.dataset.done = 1, 600));
</script></body></html>'''
(OUT / 'mockup.html').write_text(html, encoding='utf-8')
# The background keeps shapes and icons only: every word on the page is a native Power BI text box (Segoe UI),
# placed by build_pbip.py from the 'texts' that render_design.js measures in mockup.html.
(OUT / 'background.html').write_text(html.replace('</style>', '.ch,.fs{visibility:hidden} .page *{-webkit-text-fill-color:transparent}</style>'), encoding='utf-8')
print('wrote', OUT)
