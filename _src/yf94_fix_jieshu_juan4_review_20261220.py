# -*- coding: utf-8 -*-
"""yf94：依 _REVIEW_new_51~52 修正戒疏卷四定稿（source 受底本座標保護，只改顯示／譯文）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}
changes = []
SAFE = ('display_source', 'translation')


def apply_text(r, old, new, fields=SAFE):
    n = 0
    for f in fields:
        v = r.get(f) or ''
        if old in v:
            r[f] = v.replace(old, new)
            n += 1
    for s in (r.get('segments') or []):
        for f in fields:
            v = s.get(f) or ''
            if old in v:
                s[f] = v.replace(old, new)
                n += 1
    return n


def apply_all(old, new, fields=SAFE):
    n = 0
    for r in rows:
        n += apply_text(r, old, new, fields)
    return n


def apply_key(key, old, new, fields=SAFE):
    return apply_text(rows[idx[key]], old, new, fields)


# ---------- 一、內部標記／ID 與 Markdown ----------
n = apply_key('16a_卷四上之一_0002',
              '（※註：已將原錯置於 16a_卷四上之一_0003 開首之夾注「〔突入王宮〕」移回本條「宮」字之後，並校正原本錯置於夾注之前的多處逗號。）',
              '（按：已將原錯置於下一條開首之夾注「〔突入王宮〕」移回本條「宮」字之後，並校正原本錯置於夾注之前的多處逗號。）')
changes.append('16a_0002 內部條號清除（下一條） %d 處' % n)

n = apply_key('16a_卷四上之一_0003',
              '（※註：已移除誤入本條開首的「〔突入王宮〕」〔歸還至 16a_卷四上之一_0002 末尾〕，並修正「說、尼、疑、毗」等處錯置於夾注前的逗號及「無根謗〔僧殘法謗〕。『二』下」之引號與句讀位置。）',
              '（按：已移除誤入本條開首的「〔突入王宮〕」〔歸還至上一條末尾〕，並修正「說、尼、疑、毗」等處錯置於夾注前的逗號及「無根謗〔僧殘法謗〕。『二』下」之引號與句讀位置。）')
changes.append('16a_0003 內部條號清除（上一條） %d 處' % n)

for key, old, new in [
    ('16a_卷四上之一_0021', '如上文 `0017` 所列', '如上文所列'),
    ('16a_卷四上之一_0025', '上條 `0024` 末句', '上一條末句'),
    ('16b_卷四上之一_0021', '0023「毀呰語者」及 0025「波逸提」', '上文「毀呰語者」及「波逸提」'),
    ('16b_卷四上之一_0063', '下文0068《行宗記》', '下文《行宗記》'),
    ('16c_卷四上之一_0090', '前面註文（16c_0087）說到的', '前面註文說到的'),
    ('18a_卷四上之三_0004', '下文（0008）引《五分律》', '下文引《五分律》'),
    ('18a_卷四上之三_0029', '0019 的「若無別眾食緣……」', '下文「若無別眾食緣……」'),
    ('21c_卷四下之三_0008', '下文《疏》文 21c_0012 作', '下文《疏》文作'),
]:
    n = apply_key(key, old, new)
    changes.append('%s 內部 ID 清除 %d 處' % (key.split('_')[-1], n))

n = apply_all('（*tūla*）', '（梵語 tūla）')
changes.append('梵語斜體星號清除 %d 處' % n)

n = apply_all('\n*（按：', '\n（按：') + apply_all('*（按：', '（按：')
changes.append('按語行首星號清除 %d 處' % n)

n = apply_all('（按：梵語 Vipaśyin 實義為「勝觀」、「種種見」、「廣見」，道宣律師此處或因「毗婆沙」音譯相近，而與 Vibhāṣā（毗婆沙＝廣說）混同合釋。〕',
              '（按：梵語 Vipaśyin 實義為「勝觀」、「種種見」、「廣見」，道宣律師此處或因「毗婆沙」音譯相近，而與 Vibhāṣā（毗婆沙＝廣說）混同合釋。）')
n += apply_all('（按：《大智度論》卷九原文作「鞞婆尸（秦言種種見）」，《行宗記》作「種種具」，應為「見」與「具」形近之訛。〕',
               '（按：《大智度論》卷九原文作「鞞婆尸（秦言種種見）」，《行宗記》作「種種具」，應為「見」與「具」形近之訛。）')
changes.append('星號按語收尾括號改正 %d 處' % n)

# ---------- 二、重複貼文與白話標籤 ----------
def strip_dup(r):
    n = 0
    for f in ('translation',):
        v = r.get(f) or ''
        src = r.get('source') or ''
        for para in re.split(r'\n\s*\n', src):
            para = para.strip()
            if len(para) >= 8:
                for tail in ('\n\n', '\n', ''):
                    v = v.replace(para + tail, '')
        for tok in ('・白話翻譯：\n  ', '・白話翻譯：\n', '・白話翻譯：',
                    '白話：\n  ', '白話：\n', '白話：'):
            if tok in v:
                v = v.replace(tok, '')
                n += 1
        r[f] = v
    for s in (r.get('segments') or []):
        v = s.get('translation') or ''
        src = s.get('source') or r.get('source') or ''
        for para in re.split(r'\n\s*\n', src):
            para = para.strip()
            if len(para) >= 8:
                for tail in ('\n\n', '\n', ''):
                    v = v.replace(para + tail, '')
        for tok in ('・白話翻譯：\n  ', '・白話翻譯：\n', '・白話翻譯：',
                    '白話：\n  ', '白話：\n', '白話：'):
            if tok in v:
                v = v.replace(tok, '')
                n += 1
        s['translation'] = v
    return n


n = 0
dup_keys = []
for r in rows:
    if (r.get('vol') or '') != '卷四':
        continue
    v = r.get('translation') or ''
    src = re.sub(r'\s+', '', r.get('source') or '')
    if '・白話翻譯：' in v or (len(src) >= 24 and src[:24] in re.sub(r'\s+', '', v)):
        k = strip_dup(r)
        if k:
            dup_keys.append(r['key'])
            n += k
changes.append('重複貼文／白話標籤清除 %d 列、%d 處：%s' % (
    len(dup_keys), n, ', '.join(dup_keys[:12])))

# ---------- 三、義理、考訂與換算 ----------
n = apply_key('20c_卷四下之二_0015', '一搩手（四尺）', '一搩手（二尺）')
changes.append('一搩手換算四尺→二尺 %d 處' % n)

n = apply_key('16a_卷四上之一_0015', '並非不會招致世俗譏嫌醜惡', '難免招致世俗譏嫌醜惡')
changes.append('雙重否定改寫 %d 處' % n)

n = apply_key('21a_卷四下之三_0068',
              '現在特地畫出圖表來展示（注：《行宗記》此處原文附有一張圖表，用以說明七藥對應四諍九品的配對關係），清楚得就像看著自己的手掌心一樣。只要看過這張圖，從來覺得困難的地方，一下子就會變得十分容易了。',
              '現在依原文文義，把七藥對應四諍九品的配對關係條列出來（原典此處附有圖表，CBETA 電子文本未附圖檔；此處依文義整理），清楚得就像看著自己的手掌心一樣。只要看過下面的條列，從來覺得困難的地方，一下子就會變得十分容易了。')
changes.append('21a_0068 不存在圖表改寫 %d 處' % n)

n = apply_key('21a_卷四下之三_0072',
              '去查閱前文所附的圖表就可以一目了然',
              '依上文所整理七藥與四諍九品的配對，就可以一目了然')
changes.append('21a_0072 圖表指引改寫 %d 處' % n)

n = apply_key('21a_卷四下之三_0063',
              '俱睒彌國的三藏法師',
              '俱睒彌國的三藏法師（按：俱睒彌即拘睒彌，Kauśāmbī，譯寫異字。）')
changes.append('俱睒彌／拘睒彌異寫按語 %d 處' % n)

# ---------- 四、校按標籤統一與跋文 ----------
n = apply_all('（※註：', '（按：') + apply_all('〔註：', '（按：')
changes.append('校按標籤統一為（按：） %d 處' % n)

n = apply_key('21c_卷四下之三_0045', '【跋文】No. 714-F 分會含注戒本疏記䟦',
              '【跋文】分會含注戒本疏記䟦')
n += apply_key('21c_卷四下之三_0045', '編號 714-F　《分會含注戒本疏記》跋',
               '《分會含注戒本疏記》跋')
changes.append('No. 714-F 藏經編號清除 %d 處' % n)

for i in range(45, 55):
    key = '21c_卷四下之三_%04d' % i
    r = rows[idx[key]]
    if r.get('label') != '跋文':
        r['label'] = '跋文'
        changes.append('%s label→跋文' % key)
    for s in (r.get('segments') or []):
        if s.get('label') != '跋文':
            s['label'] = '跋文'

# ---------- 寫回 ----------
with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + '\n')

print('戒疏卷四定稿修正完成，列數 %d' % len(rows))
for c in changes:
    print('  -', c)
