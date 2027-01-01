# -*- coding: utf-8 -*-
"""產出戒疏／業疏「合段（多排科錨點落同一段）人工判斷材料」（只讀定稿，不改任何資料）。

收錄條件（唯一）：同一 pair（= 一個 segments[] 段）內有 ≥2 個不同的 CBETA
[科NN] 排科錨點。單一錨點承載多層嵌套科名（母科→子科→…）不是合段，不收。

原書每個 [科NN] 錨點都已釘死在某一個原文段落上，故：
  - 錨點順序照 CBETA 原書，科名以「母科 → 子科」嵌套鏈顯示；
  - L# 由錨點正文在本段原文漢字序列中順序查找得到（不猜、不模糊比對）；
  - 原文 L1..Ln、白話 T1..Tm 全部完整列出（不節錄），供直接指定切點。

回覆格式（每案一行；有多個切點可重複多行）：
  <案號> | 確認          （原文行數＝白話段數，照 L#→T# 一對一拆）
  <案號> | 不拆          （維持現狀，並加⚠理由）
  <案號> | 拆至第N行：<該新段白話起首 4～10 字>
  （「拆至第N行」指在第 N 行原文之前切開；片語須在白話中唯一出現，不得劈在句中。）
"""
import collections
import io
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_assets as SA
import extract_kepan_cbeta as E
import site_kepan as K

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '_人工拆段判斷材料_戒疏業疏_20270102')
BOOKS = {'yeshu': '業疏（X0727 科／X0728 排科）', 'jieshu': '戒疏（X0713 科／X0714 排科）'}
WID = {'yeshu': 'X0728', 'jieshu': 'X0714'}
HEADER = [
    '讀法：只收「≥2 個不同 CBETA 排科錨點落在同一段」的真合段；單一錨點的多層嵌套科鏈不收。',
    '      每個 [NNNNkNN] 為 CBETA 原書排科錨點，其下科名為「母科 → 子科」嵌套鏈（非並列科）；',
    '      L# 為該錨點正文所在原文行（由錨點正文順序查找定位，非猜測）。',
    '      原文 L1..Ln 與白話 T1..Tm 均為完整全文，不節錄。',
    '回覆格式（每案一行；有多個切點可重複多行）：',
    '  <案號> | 確認          （原文行數＝白話段數，照 L#→T# 一對一拆；若有意不拆改寫「不拆」）',
    '  <案號> | 不拆（理由）  （維持合段，並加⚠）',
    '  <案號> | 拆至第N行：<該新段白話起首 4～10 字>',
    '  （「拆至第N行」指在第 N 行原文之前切開；片語須在白話中唯一出現，不得劈在句中或引號內。）',
    '〔對應〕＝原文行數＝白話段數，可直接一對一；〔不對應〕＝須人工指明白話切分。',
    '〔原文1行〕＝兩錨點落在同一底本行，須人工判斷是否連原文行一起切開。',
    '〔錨點亂序〕＝CBETA 錨點順序與底本行序不一致（底本合併／重排），須人工判斷科名歸屬。',
    '〔未對上樹〕＝該排科錨點在科判樹無對應節點，科名暫取排科原文末段；L? 表示錨點正文未見於本段。',
]


def anchor_texts(book):
    """{note_id: 錨點段漢字}（由快取 CBETA HTML 抽取，不聯網）。"""
    zpath = os.path.join(B, '_src', '_cbeta_cache', WID[book] + '.html.zip')
    out = {}
    if not os.path.exists(zpath):
        return out
    z = zipfile.ZipFile(zpath)
    for j in range(1, 5):
        t = z.read('%s_%03d.html' % (WID[book], j)).decode('utf-8')
        for nid, _kewen, anc in E.parse_juan(t):
            if anc and nid not in out:
                out[nid] = anc
    return out


def locate_lines(anchors, groups, lines):
    """依序在原文漢字序列中查找錨點正文，回傳每個錨點的 L#（1 起算；0 表未找到）。"""
    seg = ''.join(E.han(ln) for ln in lines)
    line_of = []
    for i, ln in enumerate(lines, 1):
        line_of.extend([i] * len(E.han(ln)))
    cur = 0
    res = []
    for g in groups:
        anc = anchors.get(g['aid'], '')
        pos, hit = -1, 0
        for n in range(min(len(anc), 40), 3, -1):
            p = seg.find(anc[:n], cur)
            if p >= 0:
                pos, hit = p, n
                cur = p + n
                break
        res.append(line_of[pos] if hit and pos < len(line_of) else 0)
    return res


def build(book):
    rows = [json.loads(l) for l in io.open(os.path.join(B, '定稿', book + '.jsonl'), encoding='utf-8')]
    nat = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_align.json'), encoding='utf-8'))
    tree = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_tree_align.json'), encoding='utf-8'))
    aid2pid = {r['_aid']: r['id'] for r in nat}
    pid_page = {r['id']: (r['stem'], r['ord']) for r in nat}

    # 錨點順序以 CBETA 原書排科（kepan_align）為準；科名鏈取 tree_align 的
    # 「母科 → 子科」嵌套鏈，未對上樹的錨點降級取排科原文末段並標註。
    aid_chains = collections.defaultdict(dict)
    for tr in tree:
        pid = aid2pid.get(tr['_aid'])
        if pid:
            aid_chains[pid].setdefault(tr['_aid'], []).append(tr['tree_t'])
    pair_nat = collections.defaultdict(list)
    for r in nat:
        pair_nat[r['id']].append(r)  # nat 已照 CBETA 卷／錨點順序排列

    anchors = anchor_texts(book)
    cases = []
    for ri, r in enumerate(rows):
        for si, s in enumerate(r.get('segments') or []):
            pid = SA.uid('u', r['key'], (si + 1) if si else '')
            nrs = pair_nat.get(pid, [])
            if len(nrs) < 2:
                continue  # 唯一收錄條件：≥2 個不同排科錨點
            lines = [x for x in (s.get('source') or '').split('\n') if x.strip()]
            units = [x.strip() for x in re.split(r'\n+', s.get('translation') or '') if x.strip()]
            groups, no_tree = [], 0
            for nr in nrs:
                chain = aid_chains[pid].get(nr['_aid'])
                if chain:
                    unmatched = False
                else:
                    chain = [K.leaf_label(nr['t'])]
                    unmatched = True
                    no_tree += 1
                groups.append({
                    'aid': nr['_aid'].split('-', 2)[-1],
                    'chain': chain,
                    'no_tree': unmatched,
                })
            locs = locate_lines(anchors, groups, lines)
            for g, ln in zip(groups, locs):
                g['line'] = ln
            ls = [g['line'] for g in groups if g['line']]
            page = pid_page.get(pid, ('?', -1))
            cases.append({
                'id': '%s-%d' % (r['key'], si + 1), 'pid': pid,
                'key': r['key'], 'seg': si,
                'label': s.get('label') or r.get('label') or '',
                'stem': page[0], 'ord': page[1],
                'lines': lines, 'units': units, 'groups': groups,
                'match': len(lines) == len(units),
                'single_line': len(lines) == 1,
                'disorder': ls != sorted(ls),
                'no_tree': no_tree,
                'unlocated': sum(1 for g in groups if not g['line']),
            })
    return cases


def emit(out, book, cases):
    by_page = collections.defaultdict(list)
    for c in cases:
        by_page[c['stem']].append(c)
    out.append('')
    out.append('## %s：%d 案（對應 %d／不對應 %d／原文1行 %d）' % (
        BOOKS[book], len(cases), sum(1 for c in cases if c['match']),
        sum(1 for c in cases if not c['match']),
        sum(1 for c in cases if c['single_line'])))
    for stem in sorted(by_page):
        out.append('')
        out.append('### %s（%d 案）' % (stem, len(by_page[stem])))
        for seq, c in enumerate(by_page[stem], 1):
            tag = '對應' if c['match'] else '不對應'
            if c['single_line']:
                tag += '／原文1行'
            if c['disorder']:
                tag += '／錨點亂序'
            if c['no_tree']:
                tag += '／未對上樹%d' % c['no_tree']
            out.append('')
            out.append('#### %03d. %s｜pid=%s｜%s｜%s｜原文%d行／白話%d段｜錨點%d個｜〔%s〕' % (
                seq, c['id'], c['pid'], c['stem'], c['label'],
                len(c['lines']), len(c['units']), len(c['groups']), tag))
            out.append('  原書排科錨點（CBETA 原書順序；科名為母科→子科嵌套鏈）：')
            for g in c['groups']:
                loc = 'L%d' % g['line'] if g['line'] else 'L?'
                mark = '⚠' if (g['no_tree'] or not g['line']) else ''
                out.append('    [%s] %s%s：%s' % (g['aid'], loc, mark, ' → '.join(g['chain'])))
            if c['match']:
                out.append('  行段一對一：' + '、'.join('L%d→T%d' % (i, i) for i in range(1, len(c['lines']) + 1)))
            for i, ln in enumerate(c['lines'], 1):
                out.append('  L%d：%s' % (i, ln))
            for i, u in enumerate(c['units'], 1):
                out.append('  T%d：%s' % (i, u))
            out.append('  回覆：')


# 戒疏 475 案拆兩份（按篇章，約各半），其餘書維持單檔
SPLITS = {
    'jieshu': [('1_p001-p006', lambda s: s <= 'p006'),
               ('2_p007-p012', lambda s: s >= 'p007')],
}


def write(book, cases):
    os.makedirs(OUT, exist_ok=True)
    parts = [(suffix, [c for c in cases if pred(c['stem'])])
             for suffix, pred in SPLITS.get(book, [('', lambda s: True)])]
    for suffix, part in parts:
        out = ['%s 合段（多排科錨點落同一段）人工判斷材料%s（2027-01-02）' % (
            BOOKS[book], ('・' + suffix) if suffix else ''),
            '=' * 72] + HEADER
        out.append('合計：%d 案，分布：%s' % (
            len(part), '、'.join('%s %d案' % (k, v) for k, v in
                                sorted(collections.Counter(c['stem'] for c in part).items()))))
        emit(out, book, part)
        p = os.path.join(OUT, '%s_合段判斷材料%s.txt' % (book, ('_' + suffix) if suffix else ''))
        io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
        print('%s%s：%d 案（對應 %d／不對應 %d／原文1行 %d）→ %s' % (
            book, ('/' + suffix) if suffix else '', len(part),
            sum(1 for c in part if c['match']),
            sum(1 for c in part if not c['match']),
            sum(1 for c in part if c['single_line']), os.path.relpath(p, B)))
    old = os.path.join(OUT, book + '_合段判斷材料.txt')
    if book in SPLITS and os.path.exists(old):
        os.remove(old)


def write_focus(all_cases):
    out = ['戒疏／業疏 p007–p009 重點合段人工判斷材料（2027-01-02）', '=' * 72] + HEADER
    for book, cases in all_cases.items():
        emit(out, book, [c for c in cases if c['stem'] in ('p007', 'p008', 'p009')])
    p = os.path.join(OUT, '重點_p007-p009_判斷材料.txt')
    io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    print('重點材料 → %s' % os.path.relpath(p, B))


if __name__ == '__main__':
    all_cases = {}
    for b in ('yeshu', 'jieshu'):
        cs = build(b)
        all_cases[b] = cs
        write(b, cs)
    write_focus(all_cases)
