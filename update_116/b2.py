# -*- coding: utf-8 -*-
"""讀測驗中心「B2 各群(類)成績人數累計及缺考統計表」PDF，換成各級分以上百分比。需要系統指令 pdftotext。"""
import re, subprocess
TITLES = {'guo': '共同科目-國文', 'eng': '共同科目-英文', 'mB': '共同科目-數學(B)',
          'p1': '專業科目(一)-商管外語群', 'p2': '專業科目(二)-商業與管理群'}

def tables(pdf):
    """回傳 {科目: {'n': {分數上限: 人數}, 'total': 到考, 'absent': 缺考}}；0 分的上限記為 0。"""
    txt = subprocess.run(['pdftotext', '-layout', pdf, '-'], check=True, capture_output=True, text=True).stdout
    parts = re.split(r'(?=\d{3}\s*學年度成績人數累計表)', txt); out = {}
    for key, title in TITLES.items():
        blk = [p for p in parts if title in re.sub(r'\s', '', p.split('\n')[0])]
        if len(blk) != 1: raise ValueError(f'{pdf}：找不到唯一的「{title}」表（找到 {len(blk)} 個）')
        b = blk[0]
        # 114 年第一列印成「99.01 100」或只有「99.01」，所以用下限認組距
        n = {int(lo) + 1: int(c.replace(',', '')) for lo, c in re.findall(r'(\d+)\.01\s*～?\s*(?:\d+\s+)?([\d,]+)\s+[\d.]+%', b)}
        z = re.search(r'(?<![\d.])0\.00\s+([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+100\.00%', b); a = re.search(r'缺考\s+([\d,]+)', b)
        if len(n) != 100 or not z or not a: raise ValueError(f'{pdf}「{title}」格式和預期不同（讀到 {len(n)} 個組距）')
        n[0] = int(z.group(1).replace(',', '')); total = int(z.group(2).replace(',', ''))
        if sum(n.values()) != total: raise ValueError(f'{pdf}「{title}」各組距加總 {sum(n.values())} 不等於到考 {total}')
        out[key] = {'n': n, 'total': total, 'absent': int(a.group(1).replace(',', ''))}
    return out

def uppers(top):
    """最高分 → 各級分上限（15 級＝最高分，往下每級減 最高分/15 取兩位小數）。"""
    step = round(top / 15 + 1e-9, 2)
    return [0.0] + [round(top - (15 - k) * step, 2) for k in range(1, 16)]

def rank(t):
    """各級分以上百分比。國文、數學、專業科目的實際分數是整數，所以組距上限就是實際分數（英文不可用這個函式）。"""
    up = uppers(max(h for h, c in t['n'].items() if c)); c = [0] * 16
    for h, m in t['n'].items():
        if m: c[0 if h == 0 else next(k for k in range(1, 16) if h <= up[k] + 1e-9)] += m
    return [round(100 * sum(c[k:]) / t['total'], 2) for k in range(16)]

def year(pdf):
    t = subprocess.run(['pdftotext', '-layout', '-l', '1', pdf, '-'], check=True, capture_output=True, text=True).stdout
    return re.search(r'(\d{3})\s*學年度', t).group(1)
