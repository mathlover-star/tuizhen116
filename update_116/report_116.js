// 比較更新前後：node report_116.js 舊網頁.html 新網頁.html 報告.csv（需要 playwright）
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
(async () => {
  const [a, b, out] = process.argv.slice(2), br = await chromium.launch(), R = [];
  for (const f of [a, b]) {
    const p = await br.newPage(), err = []; p.on('pageerror', e => err.push(e.message));
    await p.goto('file://' + path.resolve(f), { waitUntil: 'load' });
    const r = await p.evaluate(() => ({
      g: DATA.rows.flatMap(r => r.c.map((c, i) => ({ k: keyOf(r) + '|' + (i + 1), s: c.s.map(x => SUBJ[x]).join('＋'), n: c.s.length, sp: r.g === '21' && c.s[0] >= 3, need: c.need, lo: c.lo, hi: c.hi, safe: c.safe ?? null, sh: c.prShift ?? null, adj: c.prAdj ?? 0 }))),
      note: document.getElementById('prNote').textContent, pr: [0, 1, 2, 3, 4].map(autoPR), rows: document.querySelectorAll('#rankOut tr').length }));
    if (err.length) { console.error('✗ 網頁錯誤', f, err); process.exit(1); }
    R.push(r);
  }
  await br.close();
  const [o, n] = R, bad = [], ch = [];
  n.g.forEach((c, i) => { const p = o.g[i], d = c.need - p.need;
    if (p.k !== c.k) bad.push('關卡順序不同 ' + c.k);
    if (d !== c.adj) bad.push(`${c.k} 改變 ${d} 與記錄 ${c.adj} 不符`);
    if (d && (c.n > 1 || c.sp)) bad.push(c.k + ' 不該調整卻改變');
    if (c.need < 0 || c.need > 15 * c.n || c.lo > c.need || c.hi < c.need) bad.push(c.k + ' 範圍不合理');
    if (Math.abs(d) > 2) bad.push(`${c.k} 一次改 ${d} 級分，請人工確認`);
    if (d) ch.push([...c.k.split('|'), c.s, p.need, c.need, d, c.sh.toFixed(2), `${p.lo}~${p.hi}`, `${c.lo}~${c.hi}`, p.safe ?? '', c.safe ?? '']); });
  fs.writeFileSync(out, '\ufeff' + [['群', '校系', '第幾關', '科目', '原預估', '新預估', '改變', '完整位移', '原範圍', '新範圍', '原安全線', '新安全線'], ...ch].map(r => r.join(',')).join('\n') + '\n');
  const by = {}; ch.forEach(r => { const k = r[3]; by[k] = by[k] || { 上調: 0, 下調: 0 }; by[k][r[6] > 0 ? '上調' : '下調']++; });
  console.log(`共 ${n.g.length} 關，調整 ${ch.length} 關`, by); console.log(n.note);
  console.log(bad.length ? '✗ 需要檢查：\n' + bad.join('\n') : '✓ 檢查通過'); if (bad.length) process.exit(1);
})();
