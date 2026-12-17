// Screenshot the rendered design: background images at 2x, and the slot layout for build_pbip.py.
// layout.json holds, per page, the visual slots and a 'texts' list: every word drawn by the page chrome (titles,
// card headers, sidebar), with its box and style. build_pbip.py turns each into a native Power BI text box, so the
// report's text uses Power BI's own fonts and the background PNG carries no text.
const {chromium} = require('playwright'); const fs = require('fs'); const path = require('path');
const here = __dirname, build = process.env.BUILD || path.join(here, 'build');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({viewport: {width: 1440, height: 2000}, deviceScaleFactor: 2});
  for (const theme of ['blue']) {
    const suffix = '_' + theme;
    for (const [file, prefix] of [['mockup.html', 'mockup_'], ['background.html', 'bg_']]) {
      await p.goto('file://' + path.join(build, theme, file)); await p.waitForTimeout(2500);
      const err = await p.evaluate(() => document.body.dataset.err); if (err) throw new Error(theme + ' ' + file + ': ' + err);
      for (const [pg, name] of [['pg1', 'growth'], ['pg2', 'channels']])
        await (await p.$('#' + pg)).screenshot({path: path.join(here, prefix + name + suffix + '.png')});
    }
  }
  await p.goto('file://' + path.join(build, 'blue', 'mockup.html')); await p.waitForTimeout(2500);
  const lay = {};
  for (const pg of ['pg1', 'pg2']) lay[pg] = await p.evaluate(pg => {
    const page = document.getElementById(pg), P = page.getBoundingClientRect(), o = {}, r1 = v => Math.round(v * 10) / 10;
    const box = r => [r.left - P.left, r.top - P.top, r.width, r.height].map(r1);
    document.querySelectorAll('#' + pg + ' .ch > div[id], #' + pg + ' .fs[id]').forEach(e => { o[e.id] = box(e.getBoundingClientRect()); });
    document.querySelectorAll('#' + pg + ' .nav, #' + pg + ' .btn').forEach((e, i) => { const r = e.getBoundingClientRect(); o[e.classList.contains('btn') ? 'btn' : 'nav' + i] = [r.left - P.left, r.top - P.top, r.width, r.height].map(Math.round); });
    const hex = c => '#' + c.match(/\d+/g).slice(0, 3).map(v => (+v).toString(16).padStart(2, '0')).join('').toUpperCase();
    const texts = [], walk = document.createTreeWalker(page, NodeFilter.SHOW_TEXT);
    for (let n; (n = walk.nextNode());) {
      const t = n.textContent.replace(/\s+/g, ' ').trim(), el = n.parentElement;
      if (!t || el.closest('.ch, .fs, svg')) continue;
      const cs = getComputedStyle(el), rg = document.createRange(); rg.selectNodeContents(n);
      const host = el.closest('.nav, .pill, .av'), lines = rg.getClientRects().length, center = !!host;   // button labels sit centred in their button
      const r = host ? host.getBoundingClientRect() : lines > 1 ? el.getBoundingClientRect() : rg.getBoundingClientRect();
      texts.push({text: cs.textTransform === 'uppercase' ? t.toUpperCase() : t, box: box(r), size: parseFloat(cs.fontSize),
                  weight: +cs.fontWeight, color: hex(cs.color), align: center ? 'center' : 'left', lines});
    }
    o.texts = texts;
    return o; }, pg);
  fs.writeFileSync(path.join(here, 'layout.json'), JSON.stringify(lay, null, 1)); await b.close();
})();
