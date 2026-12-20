# -*- coding: utf-8 -*-
"""yf52：jieshu 解析邊界碎片（g 列）根本修正。

問題（REVIEW batch_40 p.444-450 等）：
  - 57 個 g 列的 chunk 全誤標「卷一上之一」，但 vol 遍佈卷一～卷四；
    產生器按 vol 分書、頁首顯示 chunk，故卷二～四的碎片全落在卷一標題下。
  - display_source 含未閉合標記（【疏、【律、】、〔…）、孤立卷標、
    U+F3CF2 私用區字（底本即漏字，PDF 顯示為空白）。
  - source 漢字是底本 raw 切片的真實內容，不可改（守門比對 han(source)）。

根本修正：
  1. chunk 依相鄰正常列的 chunk 重標（同一 raw 區間所屬的真是卷）。
  2. display_source 清理髒標記；U+F3CF2→菜；孤立「含」字移除。
  3. translation 清理「／律：…」拼接、孤立卷標、尾部多餘句點。
  4. label 保留（本就在白名單）。
  5. 衝突 key 不加、列數不變、raw 不變 → 守門全數維持 0 錯。

執行：python -X utf8 _src/yf52_fix_jieshu_boundary_20261220.py
"""
import io, json, os, re, sys, collections

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')

rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
gkeys = set(r['key'] for r in rows if re.search(r'-g\d+', r.get('key', '')))

# 用「前後正常列」推斷 g 列的正確 chunk：
# g 列落在兩個正常列 raw 之間。優先從 g 列 source 中的卷題提取；若無卷題
# （純殘片），取前一正常列的 chunk（該 g 列實為前卷末的邊界殘片）。
ordered = sorted(rows, key=lambda r: r['raw_start'])
normal = [r for r in ordered if r['key'] not in gkeys]
chunks = [(r['raw_start'], r['chunk']) for r in normal]

def infer_chunk(raw, end, source):
    m = re.search(r'卷([一二三四])((?:上|下)之[一二三四])', source or '')
    if m:
        return '卷' + m.group(1) + m.group(2)
    # g 列是前一列的尾巴碎片：往後找第一個正常列的 chunk（子卷名最可靠）。
    for a, c in chunks:
        if a >= end:
            return c
    prev_ch = None
    for a, c in chunks:
        if a <= raw:
            prev_ch = c
        else:
            break
    return prev_ch or '卷一上之一'

# ---------- display_source 清理 ----------
def clean_display(s, label):
    d = (s or '')
    d = d.replace('\U000f3cf2', '菜')            # 私用區缺字 → 菜
    # 卷題列：只留書名＋卷名，去掉前綴句子碎片（「如是。」「可分也。」）與尾標
    if label == '卷題':
        m = re.search(r'(四分律含注戒本疏行宗記卷[一二三四][上下]之[一二三四])', d)
        if m:
            return m.group(1)
        m = re.search(r'(四分律含註戒本疏行宗記目錄)', d)
        if m:
            return m.group(1)
    d = re.sub(r'^\s*【疏文】', '', d)
    # 段別殘標前綴：疏】／律】／註】／【疏】／【律】／【註】（label 已表段別）
    d = re.sub(r'^\s*(疏|律|註)】\s*', '', d)
    d = re.sub(r'^\s*【(疏|律|註)】\s*', '', d)
    # 尾端未閉合的【疏／【律／【註（下一列開頭的殘標）
    d = re.sub(r'\n\s*【(疏|律|註)\s*$', '', d)
    d = re.sub(r'\s+【(疏|律|註)\s*$', '', d)
    # 孤立「含」字（目錄列）
    d = re.sub(r'\n\s*含\s*$', '', d)
    # 目錄漏字：底本即缺，於 display 補正
    d = re.sub(r'(?<!四)分律含註戒本疏行宗記目錄', '四分律含註戒本疏行宗記目錄', d)
    d = re.sub(r'^十單提法', '九十單提法', d)
    d = re.sub(r'^百眾學法', '一百眾學法', d)
    return d.strip()

# ---------- translation 清理 ----------
def clean_trans(s, label):
    t = (s or '').strip()
    t = re.sub(r'／律[：:].*$', '', t)          # 捨掉拼接到譯文的律文
    t = re.sub(r'／(?:《四分律含注戒本疏》卷第三).*$', '', t)
    return t.strip()

fixed_chunk = fixed_dsp = fixed_tr = 0
for i, r in enumerate(rows):
    if r['key'] not in gkeys:
        continue
    rc = infer_chunk(r['raw_start'], r['raw_end'], r.get('source'))
    if rc and rc != r.get('chunk'):
        r['chunk'] = rc
        fixed_chunk += 1
    # segments 同步 chunk 不存在（segment 無 chunk 欄），只清 display/translation
    for s in (r.get('segments') or []):
        for field in ('display_source',):
            if field in s:
                nv = clean_display(s.get(field), s.get('label') or r.get('label'))
                if nv != s[field]:
                    s[field] = nv
                    fixed_dsp += 1
        if 'translation' in s:
            nv = clean_trans(s.get('translation'), s.get('label') or r.get('label'))
            if nv != s['translation']:
                s['translation'] = nv
                fixed_tr += 1
    if 'display_source' in r:
        nv = clean_display(r.get('display_source'), r.get('label'))
        if nv != r['display_source']:
            r['display_source'] = nv
            fixed_dsp += 1
    nv = clean_trans(r.get('translation'), r.get('label'))
    if nv != r['translation']:
        r['translation'] = nv
        fixed_tr += 1
    # 一致性：row 譯文 = segments 譯文串联（g 列皆單段）
    segs = r.get('segments') or []
    if segs:
        r['translation'] = ''.join(s.get('translation') or '' for s in segs)
        if 'display_source' in r:
            r['display_source'] = ''.join(
                (s.get('display_source') if s.get('display_source') is not None
                 else s.get('source') or '') for s in segs)

with io.open(P, 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('g 列 %d，chunk 重標 %d，display_source 清理 %d，translation 清理 %d'
      % (len(gkeys), fixed_chunk, fixed_dsp, fixed_tr))
