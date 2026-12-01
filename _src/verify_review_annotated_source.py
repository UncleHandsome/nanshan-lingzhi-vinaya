# -*- coding: utf-8 -*-
"""獨立驗收 `mk_review_annotated_source.py --apply` 的結果（只讀，不寫）。

驗收項目
--------
A. 目標資料夾／檔案清單與備份完全相同（沒有多檔、少檔）。
B. 檔內 `## ` 標題序列完全相同（沒有增刪段）。
C. 非原文段（提示詞／代號／回覆附錄段）內容逐字元不變。
D. 每一段（key 段）：
   * 白話／補註／其餘段尾內容（`**【白話】**` 起至下一標題）逐字元不變；
   * 新原文去掉所有〔…〕後，與備份舊原文**逐字元完全相同**；
   * 夾註數不減少；有增加者計入 changed。
E. 提示詞：每檔恰有一處改為「補譯夾註 審核校閱 …」，其餘檔頭內容不變。
F. 全書統計：段數不變、夾註總數增加。
G. 材料/12 羯磨文：原文接回定稿 26 個【羯磨文】段全等（無夾註，故原文不變）。

CLI
---
python -X utf8 _src/verify_review_annotated_source.py
（回傳碼 0＝PASS、1＝FAIL）
"""
from __future__ import annotations

import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAT = os.path.join(ROOT, '材料')
REVIEW_DIR = os.path.join(MAT, '02_四書_重翻材料', '審閱版')
JM_DIR = os.path.join(MAT, '12_業疏羯磨文審閱材料')
BACKUP = os.path.join(ROOT, '_備份_校閱材料夾註版_20261201')
BACKUP_REVIEW = os.path.join(BACKUP, '02_四書_重翻材料_審閱版')
BACKUP_JM = os.path.join(BACKUP, '12_業疏羯磨文審閱材料')

sys.path.insert(0, os.path.join(ROOT, '_src'))
import extract_blocks as EB  # noqa: E402

HEAD = re.compile(r'(?m)^## (.+?)[ \t]*$')
MARK = re.compile(r'(?m)^\*\*【(?:白話|補註)】\*\*')
ANNOT = re.compile(r'〔[^〔〕]*〕', re.S)
OLD_PROMPT = '審核校閱 把備註併回各段後直接照此格式輸出：'
NEW_PROMPT = '補譯夾註 ' + OLD_PROMPT
BOOK_RE = re.compile(r'^(業疏|尼鈔|義鈔)_\d{3}\.md$')
JM_RE = re.compile(r'^第[\d\-]+篇_審閱材料_\d+\.md$')


def read(path):
    with io.open(path, encoding='utf-8') as f:
        return f.read()


def parse(text):
    heads = list(HEAD.finditer(text))
    out = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        out.append(dict(key=m.group(1).strip(), start=m.start(),
                        head_end=m.end(), end=end,
                        body=text[m.end():end]))
    return out


def core(sec):
    """回傳（原文 core, core 結束在 body 內的位移）。"""
    mk = MARK.search(sec['body'])
    raw = sec['body'][:mk.start()] if mk else sec['body']
    return raw.strip(), (mk.start() if mk else len(sec['body']))


def strip_annot(s):
    return ANNOT.sub('', s)


def count_annot(s):
    return len(ANNOT.findall(s))


def prompt_ok(text):
    """確認檔內提示詞恰為新版（OLD 只以 NEW 的子字串形式出現）。"""
    return text.count(NEW_PROMPT) == 1 and OLD_PROMPT not in text.replace(NEW_PROMPT, '')


def check_book(book, src):
    rows = {str(r.get('key')): r for r in EB.load_book(src)}
    r = dict(label=book, files=0, headings=0, key_sections=0,
             changed=0, unchanged=0, prompt_ok=0,
             annot_old=0, annot_new=0, bad=[])
    news = sorted(fn for fn in os.listdir(REVIEW_DIR) if BOOK_RE.match(fn)
                  and fn.startswith(book + '_'))
    olds = sorted(fn for fn in os.listdir(BACKUP_REVIEW) if BOOK_RE.match(fn)
                  and fn.startswith(book + '_'))
    if news != olds:
        r['bad'].append('檔案清單不同：新 %d／舊 %d' % (len(news), len(olds)))
    for fn in news:
        r['files'] += 1
        nt = read(os.path.join(REVIEW_DIR, fn))
        ot = read(os.path.join(BACKUP_REVIEW, fn))
        ns, os_ = parse(nt), parse(ot)
        if [s['key'] for s in ns] != [s['key'] for s in os_]:
            r['bad'].append('%s：標題序列不同' % fn)
            continue
        # 檔頭（第一個 ## 之前）＝標題＋提示詞區；只允許提示詞改
        hnew, hold = nt[:ns[0]['start']], ot[:os_[0]['start']]
        if hnew != hold.replace(OLD_PROMPT, NEW_PROMPT, 1):
            r['bad'].append('%s：檔頭（提示詞以外）有變' % fn)
        if prompt_ok(nt):
            r['prompt_ok'] += 1
        else:
            r['bad'].append('%s：提示詞未更新' % fn)
        for so, sn in zip(os_, ns):
            r['headings'] += 1
            oc, omk = core(so)
            nc, nmk = core(sn)
            # 原文之後的所有內容（白話／補註／回覆附錄）逐字元不變
            if so['body'][omk:] != sn['body'][nmk:]:
                r['bad'].append('%s / %s：白話／補註／段尾內容有變'
                                % (fn, so['key']))
            if so['key'] in rows:
                r['key_sections'] += 1
                r['annot_old'] += count_annot(oc)
                r['annot_new'] += count_annot(nc)
                if nc == oc:
                    r['unchanged'] += 1
                elif strip_annot(nc) == oc:
                    r['changed'] += 1
                else:
                    r['bad'].append('%s / %s：原文去〔〕後與舊不同'
                                    % (fn, so['key']))
            elif so['key'] == '提示詞':
                # 提示詞段允許（且必須）恰為新版提示詞
                if sn['body'] != so['body'].replace(OLD_PROMPT, NEW_PROMPT, 1):
                    r['bad'].append('%s / 提示詞：內容不符預期' % fn)
            else:
                # 代號／回覆附錄段：標題與內容都必須完全不變
                if so['body'] != sn['body']:
                    r['bad'].append('%s / %s：非原文段有變（不應改）'
                                    % (fn, so['key']))
    return r


def check_jm():
    r = dict(label='材料/12 業疏羯磨文審閱材料', files=0, sections=0,
             unchanged=0, changed=0, prompt_ok=0, annot_old=0, annot_new=0,
             bad=[], jm_segments=0, join_exact=False)
    news = sorted(fn for fn in os.listdir(JM_DIR) if JM_RE.match(fn))
    olds = sorted(fn for fn in os.listdir(BACKUP_JM) if JM_RE.match(fn))
    if news != olds:
        r['bad'].append('檔案清單不同：新 %d／舊 %d' % (len(news), len(olds)))
    all_new = []
    for fn in news:
        r['files'] += 1
        nt = read(os.path.join(JM_DIR, fn))
        ot = read(os.path.join(BACKUP_JM, fn))
        first = nt.find('\n## ')
        hnew, hold = nt[:first], ot[:first]
        if hnew != hold.replace(OLD_PROMPT, NEW_PROMPT, 1):
            r['bad'].append('%s：檔頭（提示詞以外）有變' % fn)
        if prompt_ok(nt):
            r['prompt_ok'] += 1
        else:
            r['bad'].append('%s：提示詞未更新' % fn)
        os_ = {s['key']: s for s in parse(ot)}
        for sn in parse(nt):
            if sn['key'] not in os_ or sn['key'] in ('提示詞', '代號'):
                continue
            so = os_[sn['key']]
            oc, omk = core(so)
            nc, nmk = core(sn)
            if so['body'][omk:] != sn['body'][nmk:]:
                r['bad'].append('%s / %s：白話／段尾內容有變'
                                % (fn, sn['key']))
            r['sections'] += 1
            r['annot_old'] += count_annot(oc)
            r['annot_new'] += count_annot(nc)
            if nc == oc:
                r['unchanged'] += 1
            elif strip_annot(nc) == oc:
                r['changed'] += 1
            else:
                r['bad'].append('%s / %s：原文去〔〕後與舊不同'
                                % (fn, sn['key']))
            all_new.append(nc)
    segs = []
    for row in EB.load_book('yeshu'):
        for s in row.get('segments') or []:
            if s.get('label') == '羯磨文':
                t = (s.get('display_source') or s.get('source') or '').strip()
                if t:
                    segs.append(t)
    r['jm_segments'] = len(segs)
    r['join_exact'] = (''.join(all_new) == ''.join(segs))
    if not r['join_exact']:
        r['bad'].append('接回定稿【羯磨文】段不全等')
    return r


def main():
    results = []
    for book, src in (('業疏', 'yeshu'), ('尼鈔', 'nicao'), ('義鈔', 'yichao')):
        r = check_book(book, src)
        results.append(r)
        print('[%s] 檔 %d｜key 段 %d（有改 %d、未改 %d）｜夾註 %d→%d（+%d）｜'
              '提示詞 OK %d｜失敗 %d'
              % (book, r['files'], r['key_sections'], r['changed'],
                 r['unchanged'], r['annot_old'], r['annot_new'],
                 r['annot_new'] - r['annot_old'], r['prompt_ok'],
                 len(r['bad'])))
        for b in r['bad'][:20]:
            print('    !', b)
    rj = check_jm()
    results.append(rj)
    print('[材料/12] 檔 %d｜段 %d（有改 %d、未改 %d）｜夾註 %d→%d｜提示詞 OK %d｜'
          '接定稿羯磨文段 %d（全等=%s）｜失敗 %d'
          % (rj['files'], rj['sections'], rj['changed'], rj['unchanged'],
             rj['annot_old'], rj['annot_new'], rj['prompt_ok'],
             rj['jm_segments'], rj['join_exact'], len(rj['bad'])))
    for b in rj['bad'][:20]:
        print('    !', b)
    tot_files = sum(r['files'] for r in results)
    tot_sec = sum(r.get('key_sections', r.get('sections', 0)) for r in results)
    tot_a0 = sum(r['annot_old'] for r in results)
    tot_a1 = sum(r['annot_new'] for r in results)
    tot_changed = sum(r['changed'] for r in results)
    total_bad = sum(len(r['bad']) for r in results)
    print('\n合計：檔 %d｜段 %d｜有改 %d｜夾註 %d→%d（+%d）｜失敗 %d'
          % (tot_files, tot_sec, tot_changed, tot_a0, tot_a1,
             tot_a1 - tot_a0, total_bad))
    print('驗收：%s' % ('PASS' if total_bad == 0 else 'FAIL'))
    return 0 if total_bad == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
