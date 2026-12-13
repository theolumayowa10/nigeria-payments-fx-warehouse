// Screenshot the rendered design for each theme: background images + mockups at 2x, and the slot layout for build_pbip.py.
// Green keeps the original file names (bg_growth.png); blue adds a suffix (bg_growth_blue.png). Both themes share one layout.
const {chromium} = require('playwright'); const fs = require('fs'); const path = require('path');
const here = __dirname, build = path.join(here, 'build');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({viewport: {width: 1440, height: 2000}, deviceScaleFactor: 2});
  for (const theme of ['green', 'blue']) {
    const suffix = theme === 'green' ? '' : '_' + theme;
    for (const [file, prefix] of [['mockup.html', 'mockup_'], ['background.html', 'bg_']]) {
      await p.goto('file://' + path.join(build, theme, file)); await p.waitForTimeout(2500);
      const err = await p.evaluate(() => document.body.dataset.err); if (err) throw new Error(theme + ' ' + file + ': ' + err);
      for (const [pg, name] of [['pg1', 'growth'], ['pg2', 'channels']])
        await (await p.$('#' + pg)).screenshot({path: path.join(here, prefix + name + suffix + '.png')});
    }
  }
  const lay = {};
  for (const pg of ['pg1', 'pg2']) lay[pg] = await p.evaluate(pg => {
    const P = document.getElementById(pg).getBoundingClientRect(), o = {}, r1 = v => Math.round(v * 10) / 10;
    document.querySelectorAll('#' + pg + ' .ch > div[id], #' + pg + ' .fs[id]').forEach(e => { const r = e.getBoundingClientRect(); o[e.id] = [r.left - P.left, r.top - P.top, r.width, r.height].map(r1); });
    document.querySelectorAll('#' + pg + ' .nav, #' + pg + ' .btn').forEach((e, i) => { const r = e.getBoundingClientRect(); o[e.classList.contains('btn') ? 'btn' : 'nav' + i] = [r.left - P.left, r.top - P.top, r.width, r.height].map(Math.round); });
    return o; }, pg);
  fs.writeFileSync(path.join(here, 'layout.json'), JSON.stringify(lay, null, 1)); await b.close();
})();
