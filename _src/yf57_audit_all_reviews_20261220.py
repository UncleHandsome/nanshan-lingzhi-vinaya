# -*- coding: utf-8 -*-
"""yf57：完整盤點所有 REVIEW，提取「錯字→正字」對，對照現行六書定稿。

只讀，不修改。目的：找出 REVIEW 明確要求修改、但現行定稿仍存在的字串。
提取模式（REVIEW 常見寫法）：
  `錯` 應作/應為/當作/改為/應改成 `正`
  `錯` 誤作/誤植/誤轉/印成 `正`（此處正字其實是對照，錯字在後）
  `正` 誤作/誤植/誤轉/印成 `錯`（錯字在前）
  `錯`→`正`
  `錯`（應為 `正`）
"""
import os, re, glob, json, collections

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RV = sorted(glob.glob(os.path.join(B, '_src', '_REVIEW_batch_*.txt')) +
            glob.glob(os.path.join(B, '_src', '_REVIEW_new_*.txt')))

books = ['jieshu', 'yeshu', 'xingshichao', 'zhichi', 'nicao', 'yichao']
corpus = {}
for b in books:
    txt = open(os.path.join(B, '定稿', b + '.jsonl'), encoding='utf-8').read()
    corpus[b] = txt

# 收集所有 REVIEW 文字（修正可能的編碼問題：有些檔是 UTF-8 被誤存）
alltext = []
for f in RV:
    raw = open(f, 'rb').read()
    try:
        t = raw.decode('utf-8')
    except UnicodeDecodeError:
        continue
    alltext.append((os.path.basename(f), t))

# 提取反引號中的中文詞（2-8 字，可含少量符號）
TICK = re.compile(r'`([^`\n]{2,12})`')
# 錯字指示詞後接的詞（應作/應為/改為/誤作/誤植/誤轉/印成/當作）
AFTER_FIX = re.compile(r'(?:應作|應為|應改成|改為|當作|應改|正字是|原字為)\s*[`「]?([^`」），。、\s]{2,8})')
AFTER_WRONG = re.compile(r'(?:誤作|誤植|誤轉|印成|寫成|誤寫為)\s*[`「]?([^`」），。、\s]{2,8})')

# 真實錯字判定：出現在 REVIEW 且被明確標為「誤/錯/應改」
wrong_candidates = collections.Counter()
for name, t in alltext:
    for m in AFTER_WRONG.finditer(t):
        w = m.group(1).strip('`「」')
        if re.search(r'[\u4e00-\u9fff]', w):
            wrong_candidates[w] += 1

# 檢查這些「誤字」是否仍存在於定稿
print('=== REVIEW 標為「誤作/誤植/印成」且現行定稿仍存在的字串 ===')
hits = []
for w, cnt in wrong_candidates.most_common():
    if len(w) < 2:
        continue
    where = [b for b in books if w in corpus[b]]
    if where:
        hits.append((w, cnt, where))
for w, cnt, where in hits:
    print('  %-10s REVIEW×%d  仍見於 %s' % (w, cnt, ','.join(where)))
print('小計', len(hits))

# 提取「X→Y」明確替換對（反引號包裹）
arrow = collections.Counter()
for name, t in alltext:
    for m in re.finditer(r'`([^`\n]{1,10})`\s*[→＞>]\s*`([^`\n]{1,10})`', t):
        arrow[(m.group(1), m.group(2))] += 1
print('\n=== REVIEW 明確的 X→Y 替換對，X 仍存在於定稿 ===')
n = 0
for (x, y), cnt in arrow.most_common():
    where = [b for b in books if x in corpus[b]]
    if where and re.search(r'[\u4e00-\u9fff]', x):
        print('  %-8s → %-8s REVIEW×%d X仍見 %s' % (x, y, cnt, ','.join(where)))
        n += 1
print('小計', n)
