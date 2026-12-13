"""Render the dashboard design as HTML: the mockup (with data) and the background (charts hidden).

Dev tool, not needed to open the report. Needs pandas, plus vega, vega-lite and vega-embed from npm:
    npm install --prefix /tmp/vega vega@5 vega-lite@5 vega-embed@6
    python powerbi/design/render_design.py --node-modules /tmp/vega/node_modules
    node powerbi/design/render_design.js    # screenshots bg_*.png, mockup_*.png and layout.json into this folder
The same Vega-Lite specs (powerbi/deneb_v3.py) drive the Deneb visuals, so the mockup is what Power BI shows.
"""
import argparse, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pandas as pd, deneb_v3 as S
ap = argparse.ArgumentParser(); ap.add_argument('--node-modules', default='/tmp/vega/node_modules'); ap.add_argument('--out', default=str(HERE / 'build'))
A = ap.parse_args(); OUT = Path(A.out); OUT.mkdir(parents=True, exist_ok=True)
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
yoy = [{'m': i[:7], 'g': v, 'hv': rg, 'hd': rg} for i, v in g.items() if '2023-01' <= i[:7] <= '2026-03']
yc = core.groupby(['year', 'channel_code']).agg(v=('value_ngn', 'sum'), n=('volume', 'sum'), r=('value_ngn_real_2024', 'sum'))
yc['vs'] = yc.v/yc.groupby('year').v.transform('sum'); yc['ns'] = yc.n/yc.groupby('year').n.transform('sum'); yc['tk'] = yc.r/yc.n
y5, y4, y1 = yc.loc[2025], yc.loc[2024], yc.loc[2021]
don1 = [{'channel': ch, 'v': y5.loc[ch, 'v']/1e12} for ch in S.CHANNELS]
don2 = [{'channel': ch, 'v': y5.loc[ch, 'n']/1e9} for ch in S.CHANNELS]
score = [{'channel': ch, 'v': y5.loc[ch, 'v']/1e12, 'share': y5.loc[ch, 'vs'], 'n': y5.loc[ch, 'n']/1e9, 'yoy': y5.loc[ch, 'v']/y4.loc[ch, 'v']-1} for ch in S.CHANNELS]
tk = [{'year': int(yy), 'channel': ch, 't': r.tk/1e3} for (yy, ch), r in yc.iterrows()]
mc = core.groupby(['month_start', 'channel_code']).volume.sum().reset_index()
pm = y5.loc['POS', 'ns']+y5.loc['MOBILE', 'ns']; pm4 = y4.loc['POS', 'ns']+y4.loc['MOBILE', 'ns']
shr = [{'month': r.month_start, 'channel': r.channel_code, 'n': r.volume, 'hv': pm, 'hd': pm-pm4} for r in mc.itertuples()]
dt = pd.read_csv(X+'decomposition_total.csv'); t = dt[dt.kind == 'annual'] if 'kind' in dt else dt
row = dt[dt.period == '2025 vs 2021'].iloc[0].to_dict()
mult = [dict(k=1, step='Number of payments', mult=row['volume_mult'], kind='up'), dict(k=2, step='Real size of a payment', mult=row['real_ticket_mult'], kind='down'),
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
PS = S.page_specs()
charts = {kk: (PS[kk], DATA[kk]) for kk in PS}
specs = {}
for kk, (s, data) in charts.items():
    s = json.loads(json.dumps(s, default=float)); s['$schema'] = 'https://vega.github.io/schema/vega-lite/v5.json'
    s['data'] = {'values': json.loads(json.dumps(data, default=float))}; s['config'] = S.CONFIG
    s['width'] = 'container'; s['height'] = 'container'; s['autosize'] = {'type': 'fit', 'contains': 'padding'}
    specs[kk] = s

def svg(icon, size=18, color='currentColor', sw=0.16):
    return f'<svg width="{size}" height="{size}" viewBox="-1.25 -1.25 2.5 2.5" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"><path d="{S.ICON[icon]}"/></svg>'
W0, MX, GAP = 1152, 256, 16
def card(id_, x, y, w, h, title=None, sub=None, pill=None, pad=20, top=None):
    head = ''
    if title:
        head = f'<div class="ct">{title}</div>' + (f'<div class="cs">{sub}</div>' if sub else '') + (f'<span class="pill">{pill}</span>' if pill else '')
    t = top if top is not None else (66 if sub else 50) if title else pad
    return f'<div class="card" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{head}<div class="ch" style="left:{pad}px;right:{pad}px;top:{t}px;bottom:{pad - 4}px"><div id="{id_}" style="width:100%;height:100%"></div></div></div>'
def tiles(pre):
    w = (W0 - 4*GAP)/5
    return ''.join(f'<div class="card" style="left:{MX + i*(w+GAP):.1f}px;top:116px;width:{w:.1f}px;height:122px"><div class="ch" style="left:0;right:0;top:4px;bottom:4px"><div id="{pre}{i}" style="width:100%;height:100%"></div></div></div>' for i in range(5))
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
 <div class="dq"><div class="dqi">{svg('pulse', 18, '#0D9488')}</div><div class="dqt">Data quality</div>
  <div class="dqs">23 warehouse checks, 0 blocking failures. 4 warnings are kept visible, not hidden.</div>
  <div class="btn">View on GitHub <span>›</span></div></div>
 <div class="me"><div class="av">M</div><div><div class="mb">Built by</div><div class="mt">Mayowa Oluyole</div><div class="ms">Python · SQL · Power BI</div></div></div>
</div>'''
def head(title, sub):
    return f'''<div class="abs" style="left:{MX + 2}px;top:38px"><h1>{title}</h1><div class="sub">{sub}</div></div>
<div class="abs chips" style="right:32px;top:44px"><span class="chip">{svg('doc', 15, '#5E7472')} Source: CBN · NBS</span><span class="chip">{svg('pulse', 15, '#5E7472')} Jan 2021 – Mar 2026 <b>⌄</b></span></div>'''
p1 = side(0) + head('Growth overview', 'Is Nigeria’s card and digital payments boom real, or is it inflation?') + tiles('k1') + \
    row(254, 340, [492, 330, 298], [('a1', 'Core payments value', None, 'Monthly · ₦ trillion'), ('b1', 'Where the value went', None, '2025'), ('c1', 'Key signals', None, '2021 → 2025')]) + \
    row(610, 318, [384, 368, 368], [('d1', 'What multiplied the value', None), ('e1', 'Channel scorecard', None, '2025'), ('f1', 'Real growth, month by month', 'vs the same month a year earlier, in 2024 prices')])
p2 = side(1) + head('Channel mix', 'Where Nigerians pay, and how much each payment is really worth.') + tiles('k2') + \
    row(254, 340, [492, 330, 298], [('a2', 'Share of payments by channel', None, 'Monthly · count'), ('b2', 'Payments by channel', None, '2025'), ('c2', 'Channel shifts', None, '2021 → 2025')]) + \
    row(610, 318, [384, 368, 368], [('d2', 'Real size of a payment', 'Average ticket, 2024 prices. Cheque (≈₦1.2m) left out.'), ('e2', 'Headline CPI, 2024 = 100', 'NBS, rebased'), ('f2', 'Naira per US dollar', 'CBN official window, monthly average')])
N = A.node_modules.rstrip('/') + '/'
html = f'''<!doctype html><html><head><meta charset="utf-8">
<script src="file://{N}vega/build/vega.min.js"></script><script src="file://{N}vega-lite/build/vega-lite.min.js"></script><script src="file://{N}vega-embed/build/vega-embed.min.js"></script>
<style>
body{{margin:0;background:#cfdedd;font-family:"Segoe UI",Inter,sans-serif;color:#14302C}}
.page{{position:relative;width:1440px;height:960px;overflow:hidden;margin-bottom:20px;
 background:radial-gradient(900px 500px at 8% 105%,rgba(255,255,255,.75),transparent 60%),radial-gradient(700px 420px at 92% -8%,rgba(255,255,255,.7),transparent 60%),
 radial-gradient(600px 400px at 60% 55%,rgba(190,228,224,.55),transparent 70%),linear-gradient(140deg,#CFE9E5 0%,#E3F1F2 45%,#D6E7EE 100%)}}
.waves{{position:absolute;inset:0;pointer-events:none}}
.frame{{position:absolute;left:14px;top:14px;right:14px;bottom:14px;border-radius:28px;background:rgba(255,255,255,.28);border:1px solid rgba(255,255,255,.75);box-shadow:0 20px 60px rgba(30,80,78,.10);backdrop-filter:blur(6px)}}
.abs{{position:absolute}} h1{{font-size:27px;font-weight:700;margin:0;letter-spacing:-.4px}} .sub{{font-size:13px;color:#5E7472;margin-top:6px}}
.card{{position:absolute;box-sizing:border-box;background:rgba(255,255,255,.66);backdrop-filter:blur(18px);border:1px solid rgba(255,255,255,.9);border-radius:18px;
 box-shadow:0 10px 28px rgba(31,84,80,.07),inset 0 1px 0 rgba(255,255,255,.7)}}
.ch{{position:absolute}} .ct{{position:absolute;left:20px;top:18px;font-size:15px;font-weight:600}} .cs{{position:absolute;left:20px;top:40px;font-size:11.5px;color:#76888A}}
.pill{{position:absolute;right:16px;top:14px;font-size:11px;color:#3E5654;background:rgba(255,255,255,.85);border:1px solid #E3ECEB;border-radius:9px;padding:5px 10px;box-shadow:0 1px 2px rgba(20,60,58,.05)}}
.chips{{display:flex;gap:10px}} .chip{{display:flex;align-items:center;gap:8px;font-size:12.5px;color:#14302C;background:rgba(255,255,255,.72);border:1px solid rgba(255,255,255,.95);border-radius:12px;padding:9px 14px;box-shadow:0 4px 14px rgba(31,84,80,.06)}} .chip b{{color:#76888A;font-weight:400;margin-left:4px}}
.side{{position:absolute;left:30px;top:30px;width:202px;bottom:30px;border-radius:22px;background:rgba(255,255,255,.5);border:1px solid rgba(255,255,255,.9);backdrop-filter:blur(16px);box-shadow:0 10px 30px rgba(31,84,80,.06)}}
.logo{{display:flex;gap:11px;align-items:center;margin:26px 0 0 22px}} .mark{{width:38px;height:38px;border-radius:11px;background:linear-gradient(135deg,#0B7D73,#3FBFB0);display:flex;align-items:center;justify-content:center;box-shadow:0 6px 14px rgba(13,148,136,.3)}}
.lt{{font-size:16px;font-weight:700;letter-spacing:-.2px}} .ls{{font-size:11px;color:#76888A;margin-top:1px}}
.navs{{margin:30px 12px 0}} .nav{{display:flex;gap:12px;align-items:center;font-size:13.5px;color:#3E5654;padding:11px 14px;border-radius:12px;margin-bottom:4px}} .nav svg{{color:#5E7472}}
.nav.on{{background:rgba(13,148,136,.11);color:#0B6F66;font-weight:600}} .nav.on svg{{color:#0D9488}}
.sec{{font-size:10px;letter-spacing:.8px;color:#A0AFAF;font-weight:600;margin:26px 0 8px 26px}}
.info{{display:flex;gap:10px;align-items:flex-start;font-size:11.5px;color:#5E7472;margin:0 18px 10px 26px;line-height:1.35}} .info svg{{flex:none;color:#8FA2A1;margin-top:1px}}
.dq{{position:absolute;left:14px;right:14px;bottom:86px;border-radius:16px;background:rgba(255,255,255,.75);border:1px solid rgba(255,255,255,.95);padding:16px;box-shadow:0 6px 18px rgba(31,84,80,.06)}}
.dqi{{width:34px;height:34px;border-radius:50%;background:#DDF3F0;display:flex;align-items:center;justify-content:center}} .dqt{{font-size:13.5px;font-weight:600;margin-top:10px}}
.dqs{{font-size:11px;color:#5E7472;line-height:1.45;margin-top:5px}} .btn{{margin-top:12px;background:#0D7F75;color:#fff;font-size:12px;font-weight:600;border-radius:10px;padding:9px 12px;display:flex;justify-content:space-between}}
.me{{position:absolute;left:14px;right:14px;bottom:16px;display:flex;gap:9px;align-items:center;border-radius:14px;background:rgba(255,255,255,.6);padding:9px 11px}}
.av{{flex:none;width:32px;height:32px;border-radius:50%;background:#CDEDE8;color:#0B6F66;font-weight:700;display:flex;align-items:center;justify-content:center}} .mb{{font-size:9.5px;color:#76888A}} .mt{{font-size:12.5px;white-space:nowrap;font-weight:600}} .ms{{font-size:9.5px;white-space:nowrap;color:#76888A}}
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
(OUT / 'background.html').write_text(html.replace('</style>', '.ch{{visibility:hidden}}</style>'.replace('{{','{').replace('}}','}')), encoding='utf-8')
print('wrote', OUT)
