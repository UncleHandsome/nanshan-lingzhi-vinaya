# -*- coding: utf-8 -*-
"""由 CBETA 排科底本（X0728 業疏／X0714 戒疏）直接抽取科文與精確落點。

這兩部底本是「新刻入註排科」本，CBETA HTML 在每段疏文前都有
`<a id="note_anchor_0148k03">[科03]</a>`，對應的 `<span class="footnote"
id="n0148k03">` 就是原書給定的科文。因此**不需要任何「X下」對位演算法**：
只要照錨點順序把科文放到該段疏文之前，即為原書精確位置。

執行一次即可，把結果寫入權威資料：
  定稿/<book>_kepan_align.json  每條排科的 path／_aid（CBETA 錨點）／stem／ord／note
科判樹層級另由 X0727／X0713 獨立科判提供（定稿/<book>_kepan.json），
兩者由 map_kepan_tree.py 單調對齊為定稿/<book>_kepan_tree_align.json。
之後日常重建只讀這幾份 JSON，不需網路。

用法：
  python -X utf8 _src/extract_kepan_cbeta.py --book yeshu
  python -X utf8 _src/extract_kepan_cbeta.py --book nicao
"""
import argparse
import io
import json
import os
import re
import urllib.request
import zipfile

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
API = 'https://cbdata.dila.edu.tw/stable/download/html/%s.html.zip'

BOOKS = {
    'yeshu': {
        'wid': 'X0728', 'title': '四分律刪補隨機羯磨疏濟緣記（排科本）',
        'book': '四分律刪補隨機羯磨疏', 'pref': 'y',
        'byline': '唐·道宣律師　疏／宋·元照律師　記',
        'canon': '卍新纂大日本續藏經 第41冊 No.728（X41n0728）',
        'url': 'https://cbetaonline.dila.edu.tw/zh-tw/X0728',
    },
    'jieshu': {
        'wid': 'X0714', 'title': '四分律含注戒本疏行宗記（排科本）',
        'book': '四分律含注戒本疏', 'pref': 'j',
        'byline': '唐·道宣律師　撰／宋·元照律師　述記',
        'canon': '卍新纂大日本續藏經 第39–40冊 No.714（X39n0714、X40n0714）',
        'url': 'https://cbetaonline.dila.edu.tw/zh-tw/X0714',
    },
}

HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return ''.join(HAN.findall(s))


def clean(s):
    s = re.sub(r'<[^>]+>', '', s)
    s = re.sub(r'\[科\d+\]|\[\d+k\d+\]|\[A\d+\]|\[\d+\]', '', s).strip()
    # 含注戒本疏排科本以「疏／律／註／科」標示錨點所屬部類，非正文文字
    s = re.sub(r'^【[疏律註科]】|^[疏律註科]', '', s)
    return han(s)


def fetch_html(wid):
    req = urllib.request.Request(API % wid, headers={'User-Agent': 'Mozilla/5.0'})
    z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(req, timeout=60).read()))
    return [z.read('%s_%03d.html' % (wid, j)).decode('utf-8') for j in range(1, 5)]


def parse_juan(t):
    """回傳 [(note_id, 科文, 錨點段漢字)]，照 HTML 出現順序。"""
    notes = {}
    for m in re.finditer(r'<span class=.footnote. id=.n(\d+k\d+).>(.*?)</span>', t, re.S):
        txt = re.sub(r'<[^>]+>', '', m.group(2))
        txt = re.sub(r'^\[\d+k\d+\]\s*', '', txt).strip()
        notes[m.group(1)] = txt
    out = []
    for p in re.finditer(r'<p class="[^"]*">(.*?)</p>', t, re.S):
        for m in re.finditer(r'id=.note_anchor_(\d+k\d+).', p.group(1)):
            nid = m.group(1)
            out.append((nid, notes.get(nid, ''), clean(p.group(1))))
    return out


def load_chapter_pairs(book, stem):
    p = os.path.join(DOCS, book, stem + '.html')
    t = io.open(p, encoding='utf-8').read()
    i0 = t.find('<main id="main"')
    i1 = t.find('</main>', i0)
    out = []
    for c in t[i0:i1].split('<div class="pair')[1:]:
        o = re.search(r'<div class="o[^"]*">(.*?)</div></div><div class="t">', c, re.S)
        cls = re.search(r'<div class="o ([^"]*)"', c)
        idm = re.search(r'id="([^"]+)"', c[:120])
        s = han(re.sub(r'^【[^】]+】', '', o.group(1))) if o else ''
        out.append({'cls': cls.group(1) if cls else '', 'id': idm.group(1) if idm else '',
                    's': s})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    ap.add_argument('--overwrite-tree', action='store_true',
                    help='強制覆寫既有 定稿/<book>_kepan.json（預設拒絕覆寫 X0713/X0727 嵌套樹）')
    a = ap.parse_args()
    book = a.book
    cfg = BOOKS[book]
    pm = json.load(io.open(os.path.join(DOCS, 'pian_volume_map.json'), encoding='utf-8'))[book]
    # 卷 j → 該卷的網站篇章（依序）
    vol_chaps = {}
    for e in pm:
        for v in e['vols']:
            vol_chaps.setdefault(int('一二三四'.index(v.replace('卷', '')) + 1), []).append(e['stem'])

    htmls = fetch_html(cfg['wid'])
    roots = []
    rows = []
    for j, t in enumerate(htmls, 1):
        nid = '%s%02d' % (cfg['pref'], j)
        items = parse_juan(t)
        stems = vol_chaps[j]
        # 把該卷所有篇章的 .pair 串成一條漢字序列（疏文＋記文＋註文全納入錨點參照：
        # X0714/X0728 排科本的 [科NN] 錨點有落在記文段者，只串疏文會找不到而黏回上一科）。
        pairs = []
        offs, txt_idx, text = [], [], ''
        for stem in stems:
            for k, p in enumerate(load_chapter_pairs(book, stem)):
                p['stem'], p['ord'] = stem, k
                if p['s']:
                    offs.append(len(text))
                    txt_idx.append(len(pairs))
                    text += p['s']
                pairs.append(p)

        def pos2txt(q):
            lo, hi = 0, len(offs) - 1
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if offs[mid] <= q:
                    lo = mid
                else:
                    hi = mid - 1
            return lo

        def pos2pair(q):
            return txt_idx[pos2txt(q)] if txt_idx else 0

        children = []
        cur = 0
        fallbacks = []
        for note_id, kewen, anchor in items:
            if not kewen:
                continue
            if not anchor:
                q = cur
            else:
                found = None
                for n in range(min(len(anchor), 40), 7, -1):
                    pos = text.find(anchor[:n], cur)
                    if pos >= 0:
                        found = (pos, n)
                        break
                if not found and txt_idx:
                    # 短單句過渡段（如「二解歸意者」「四約境真偽者」≤7字）：
                    # 先在接下來數個段落內比對段首完全符合，避免誤撞遠處且不退回上一科。
                    sk = pos2txt(cur)
                    hi_k = min(len(txt_idx), sk + 8)
                    for k in range(sk, hi_k):
                        s_txt = pairs[txt_idx[k]]['s']
                        if s_txt == anchor or (len(anchor) >= 3 and s_txt.startswith(anchor[:min(len(anchor), 8)])):
                            found = (offs[k], len(anchor))
                            break
                        if len(s_txt) >= 3 and anchor.startswith(s_txt):
                            found = (offs[k], len(s_txt))
                            break
                    if not found and len(anchor) >= 4:
                        win_end = min(len(text), cur + 1200)
                        for n in range(min(len(anchor), 7), 3, -1):
                            pos = text.find(anchor[:n], cur, win_end)
                            if pos >= 0:
                                found = (pos, n)
                                break
                if found:
                    # 必須取匹配起點 found[0]（而非 found[0]+found[1]，否則短疏文整段匹配時會順延至下一段）
                    q = found[0]
                    cur = q
                else:
                    q = cur
                    fallbacks.append((note_id, kewen[:24], anchor[:16]))
            pi = pos2pair(min(q, len(text) - 1)) if text else 0
            p = pairs[pi]
            # 以 CBETA 排科錨點作穩定 ID，日後補漏科也不會位移舊書籤
            aid = 'kp-%s-%s' % (cfg['wid'], note_id)
            rows.append({'block': nid, 'path': '%s/%d' % (nid, len(children)),
                         '_aid': aid, 't': kewen, 'depth': 1,
                         'stem': p['stem'], 'ord': p['ord'], 'id': p['id'],
                         'anchored': True, 'note': note_id})
            children.append({'t': kewen, 'c': []})
        roots.append({'id': nid, 't': '卷' + '一二三四'[j - 1], 'juan': j, 'chapter': None,
                      'c': children})
        print('  %s 卷%d：%d 條排科 → %d 個正文段（%s）'
              % (book, j, len(children), len(txt_idx), ','.join(stems)))
        if fallbacks:
            print('    錨點定位 fallback（找不到對應正文、黏回上一科）：%d 條，例：%s'
                  % (len(fallbacks), '；'.join('%s|%s' % (f[0], f[1]) for f in fallbacks[:5])))

    data = {
        'book': cfg['book'],
        'source': {'id': cfg['wid'], 'title': cfg['title'], 'alt_title': '排科夾註本原書科文',
                   'byline': cfg['byline'], 'canon': cfg['canon'], 'url': cfg['url'],
                   'publisher': 'CBETA 2026.R3'},
        'stats': {'blocks': len(roots), 'items': len(rows), 'children': len(rows),
                  'notes': 0, 'roots': 4},
        'notes': {}, 'roots': roots,
    }
    kp_path = os.path.join(B, '定稿', book + '_kepan.json')
    if os.path.exists(kp_path) and not a.overwrite_tree:
        old = json.load(io.open(kp_path, encoding='utf-8'))
        old_id = (old.get('source') or {}).get('id', '')
        if old_id and old_id != cfg['wid']:
            print('跳過覆寫 %s（既有來源為 %s 嵌套樹；如需強制覆寫請加 --overwrite-tree）'
                  % (os.path.relpath(kp_path, B), old_id))
        else:
            io.open(kp_path, 'w', encoding='utf-8',
                    newline='\n').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    else:
        io.open(kp_path, 'w', encoding='utf-8',
                newline='\n').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    io.open(os.path.join(B, '定稿', book + '_kepan_align.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(rows, ensure_ascii=False, indent=1) + '\n')
    print('%s：共 %d 條原書排科，已直接寫入定稿（無對位演算法）' % (book, len(rows)))


if __name__ == '__main__':
    main()
