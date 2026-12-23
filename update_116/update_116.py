# -*- coding: utf-8 -*-
"""116 年統測公布後，更新網站的商管群分布並啟動門檻調整（權重 0.5）。

用法：
  python3 update_116.py --csv 商管群級分人數_116.csv --b2 116-4Y-ReportB2.pdf [--page ../index.html] [--out 新網頁.html]
CSV 欄位：學年度,科目,級分,原始分數下限,人數,累積人數(由高至低)；科目要有 國文、英文、數學(B)，專一、專二可省略（改由 B2 計算）。
只產生新檔（預設 out/index_116.html），不會覆蓋原網頁。任何一項核對不過就停止，不會輸出。
"""
import argparse, csv, json, re, sys
from pathlib import Path
import b2
HERE = Path(__file__).resolve().parent
ZH = {'國文': 'guo', '英文': 'eng', '數學(B)': 'mB', '數學B': 'mB', '數學': 'mB', '專一': 'p1', '專業科目(一)': 'p1', '專二': 'p2', '專業科目(二)': 'p2'}
KEYS = ['guo', 'eng', 'mB', 'p1', 'p2']

def die(m): sys.exit('✗ 停止：' + m)

def read_csv(path, year):
    d = {}
    for r in csv.DictReader(open(path, encoding='utf-8-sig')):
        if r['學年度'].strip() != year: continue
        k = ZH.get(r['科目'].strip().replace('（', '(').replace('）', ')'))
        if not k: die(f"不認得的科目：{r['科目']}")
        g = int(r['級分'])
        if g in d.setdefault(k, {}): die(f"{r['科目']} {g} 級分重複")
        num = lambda s: s.replace(',', '').strip()
        d[k][g] = (int(num(r['人數'])), int(num(r['累積人數(由高至低)'])), float(r['原始分數下限']))
    for k in KEYS[:3]:
        if k not in d: die(f'CSV 沒有 {year} 年的 {k}')
    for k, t in d.items():
        if sorted(t) != list(range(16)): die(f'{k} 沒有 0～15 級分各一列')
        acc = 0
        for g in range(15, -1, -1):
            acc += t[g][0]
            if acc != t[g][1]: die(f'{k} {g} 級分：人數加總 {acc} 不等於累積 {t[g][1]}')
    if len({t[0][1] for t in d.values()}) != 1: die('各科總人數不同：' + str({k: t[0][1] for k, t in d.items()}))
    return d

def build(d, T):
    """CSV＋B2 → 五科「各級分以上百分比」，並和官方全體資料交叉核對。"""
    pool = T['p2']['total'] + T['p2']['absent']; n = d['guo'][0][1]
    if n != pool: die(f'CSV 總人數 {n} 不等於 B2 專二商業與管理群 到考＋缺考 {pool}，母體可能不是商管群')
    out = {}
    for k, t in d.items():
        up = b2.uppers(max(h for h, c in T[k]['n'].items() if c))
        for g in range(1, 16):
            lo = .01 if g == 1 else round(up[g - 1] + .01, 2)
            if abs(t[g][2] - lo) > .011: die(f'{k} {g} 級分下限 {t[g][2]}，由最高分推算應為 {lo}；請核對官方級分對照')
            if k != 'eng':
                nat = sum(c for h, c in T[k]['n'].items() if h > up[g - 1])
                if t[g][1] > nat: die(f'{k} {g} 級分以上 {t[g][1]} 人，多於官方全體 {nat} 人')
        base = t[1][1]                                    # 0 級分含缺考，分母只用 1 級分以上
        out[k] = [100.0] + [round(100 * t[g][1] / base, 2) for g in range(1, 16)]
    for k in ('p1', 'p2'):
        if k not in out: out[k] = b2.rank(T[k])
    return {k: out[k] for k in KEYS}

def replace_once(s, a, b, what):
    if s.count(a) != 1: die(f'網頁裡「{what}」應出現 1 次，實際 {s.count(a)} 次；網頁版本可能已改，請先調整更新程式')
    return s.replace(a, b)

def patch(s, new, year='116', from_b2=(), fill=False):
    m = re.search(r'const RANK = (\{.*?\});', s)
    if not m: die('找不到 RANK')
    R = json.loads(m.group(1))
    if year in R: die(f'網頁已經有 {year} 年分布，不重複更新')
    ref = json.loads((HERE / 'p1p2_113_115.json').read_text())
    for k in from_b2:                                     # 116 用 B2 建，往年也必須是同一種建法，否則會產生假的位移
        for y in ref:
            gap = max(abs(a - b) for a, b in zip(R[y][k], ref[y][k]))
            if gap > .1: die(f'網頁 {y} 年 {k} 和 B2 建法最多差 {gap:.2f} 個百分點，116 年不能混用；請在 CSV 提供同口徑的 {k}')
    if not re.search(r'const PR_W = \.5;', s): die('PR_W 不是 0.5')
    R[year] = new
    s = s[:m.start(1)] + json.dumps(R) + s[m.end(1):]
    s = replace_once(s, 'const t = RANK["115"][["guo","eng","mB","p1","p2"][i]];', 'const t = RANK[HTGT()][["guo","eng","mB","p1","p2"][i]];', 'PR 年度')
    s = replace_once(s, 'return natPRof(i, mockEst(i).k);', 'return natPRof(i, clamp(scores[i]));   /* 116 放榜後：輸入的是統測級分，不再由模考推估 */', '自動 PR')
    s = replace_once(s, 'top: RANK[115][keys[i]]', 'top: RANK[HTGT()][keys[i]]', '你的強項')
    s, n = re.subn(r'title="依 115 年([^"]{0,6})人數；', r'title="依 116 年\1人數；', s)
    if n != 1: die('找不到「你的強項」說明')
    s = replace_once(s, '<th>113</th><th>114</th><th>115</th></tr>', '<th>113</th><th>114</th><th>115</th><th>116</th></tr>', '位置表標題')
    s = replace_once(s, 'const cells = [113,114,115].map(y => `<td>', 'const cells = [113,114,115,116].map(y => `<td>', '位置表內容')
    s, n = re.subn(r'    if \(clamp\(scores\[i\]\)\) \{ const e = mockEst\(i\); el\.title = .*? \}( \}\);)\n', r'   \1\n', s, count=1)
    if n != 1: die('找不到模考 PR 提示')
    s, n = re.subn(r'  \$\("prExplain"\)\.innerHTML = .*\n', '  $("prExplain").innerHTML = "";\n', s)
    if n != 1: die('找不到模考 PR 說明')
    s, n = re.subn(r'<p class="note">自動 PR 是把你的<b>模考</b>.*?</p>', '<p class="note">請輸入<b>統測級分</b>。自動 PR 是依 116 年商管群考生的級分人數算出你的位置，不再用模考推估。</p>', s)
    if n != 1: die('找不到自動 PR 說明一')
    s, n = re.subn(r'PR 會依你輸入的<b>模考級分</b>自動換算.*?留白就用自動值。', 'PR 會依你輸入的<b>統測級分</b>自動算出（灰色數字），也可以自己填入覆蓋。', s)
    if n != 1: die('找不到自動 PR 說明二')
    s, n = re.subn(r'下表把你輸入的級分當成「統測級分」.*?為準。', '下表依你輸入的統測級分，列出你在各年考生中的位置。', s)
    if n != 1: die('找不到位置表說明')
    s = s.replace('（113～115 年人數表）', '（113～116 年人數表）').replace('依 113、114、115 學年度統測', '依 113～116 學年度統測')
    if fill:                                              # 沒有 115 年門檻的單科關卡，用目前預估門檻當起點
        s = replace_once(s, 'if (c.prAdj != null || !c.y || c.y[2] == null) return;', 'if (c.prAdj != null) return; const Y = c.y && c.y[2] != null ? c.y : [null, c.need, c.need];', '補調整起點')
        s = replace_once(s, 'gateShift("115", "116", c.s, c.y[2])', 'gateShift("115", "116", c.s, Y[2])', '補調整 115')
        s = replace_once(s, 'c.y[1] != null && RANK["114"] ? .75 * a + .25 * gateShift("114", "116", c.s, c.y[1])', 'Y[1] != null && RANK["114"] ? .75 * a + .25 * gateShift("114", "116", c.s, Y[1])', '補調整 114')
    # 安全線和預估門檻一起移動，否則考題變簡單時，穩穩達標的線會落後
    s = replace_once(s, 'c.hi = cl(c.hi + d); c.prAdj = d; n++;', 'c.hi = cl(c.hi + d); if (c.safe != null) c.safe = cl(c.safe + d); c.prAdj = d; n++;', '門檻位移')
    return s

def main():
    p = argparse.ArgumentParser(); p.add_argument('--csv', required=True); p.add_argument('--b2', required=True)
    p.add_argument('--page', default=str(HERE.parent / 'index.html')); p.add_argument('--out', default=str(HERE / 'out' / 'index_116.html'))
    p.add_argument('--drill-year', help='演練：把這一年的資料當成 116 年')
    p.add_argument('--fill', action='store_true', help='沒有 115 年門檻的單科關卡也調整（以目前預估門檻當起點）')
    a = p.parse_args(); year = a.drill_year or '116'
    if Path(a.out).resolve() == Path(a.page).resolve(): die('輸出檔不能和原網頁相同')
    head = b2.year(a.b2)
    if head != year: die(f'B2 是 {head} 學年度，不是 {year}')
    d = read_csv(a.csv, year); T = b2.tables(a.b2); new = build(d, T)
    fb = [k for k in ('p1', 'p2') if k not in d]
    s = patch(Path(a.page).read_text(encoding='utf-8'), new, from_b2=fb, fill=a.fill)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text(s, encoding='utf-8')
    if a.drill_year: print(f'※ 演練：以 {year} 年資料當成 116 年，輸出不可上線')
    print('✓ 核對通過（累計、總人數、級分界線、不超過全體人數、往年口徑一致）')
    for k in KEYS: print(' ', k, '（B2）' if k in fb else '（CSV）', new[k])
    print('已輸出', a.out)
if __name__ == '__main__': main()
