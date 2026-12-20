# -*- coding: utf-8 -*-
"""定稿體例統一（2026-12-20）：
1. jieshu 16c_卷四上之一_0013 雙層括號「（（按：〕」→「（按：」
2. 按語標籤統一：〔按：…〕／〔校按：…〕→（按：…）；〔按〕→按：；
   【按】／【按（…）】獨立按語塊→（按：…）；「（註：」「（注：」→「（按：」；
   「（原注：」→「（原註：」。
3. 譯文注音統一：拼音（含聲調）→注音符號；已有注音者去重；梵語拉丁轉寫不動。
4. 「 vs 」→「與」。

只改 translation（row 與 segments 同步），不動 source。重複執行結果不變（冪等）。
用法：
  python -X utf8 _src/yf110_fix_style_unify.py --dry
  python -X utf8 _src/yf110_fix_style_unify.py
"""
import argparse
import io
import json
import os
import re
import sys
import unicodedata
from collections import Counter

from pypinyin.constants import PINYIN_DICT
from pypinyin.style.bopomofo import BopomofoConverter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = ['jieshu', 'yeshu', 'xingshichao', 'zhichi', 'nicao', 'yichao']

CONV = BopomofoConverter()


def _base(s):
    s = unicodedata.normalize('NFD', s)
    s = ''.join(ch for ch in s if unicodedata.category(ch) != 'Mn')
    return s.lower()


VALID = set()
for _v in PINYIN_DICT.values():
    for _x in re.split(r'[,\s]+', _v):
        if _x:
            VALID.add(_base(re.sub(r'[1-5]$', '', _x)))

PY_CH = 'a-zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜü'
TONE_RE = re.compile('[āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]')
TOK = re.compile(r'(?<![A-Za-z\u00C0-\u024F\u1E00-\u1EFF])[%s]+(?![A-Za-z\u00C0-\u024F\u1E00-\u1EFF])' % PY_CH)
ZH_SYL = r'[\u3105-\u3129\u02C7\u02C9\u02CA\u02CB\u02D9]+'
ZH_RE = re.compile(ZH_SYL)
SANSKRIT_CTX = ('梵', '俗語', '巴利', 'Sanskrit', '對應梵')


def conv_token(w):
    if not TONE_RE.search(w):
        return None
    if _base(w) not in VALID:
        return None
    try:
        z = CONV.to_bopomofo(w)
    except Exception:
        return None
    if not z or not ZH_RE.fullmatch(z):
        return None
    return z


def pinyin_to_zhuyin(text, log):
    def ok_ctx(s, a, b):
        ctx = s[max(0, a - 28):b + 28]
        return not any(k in ctx for k in SANSKRIT_CTX)

    # 先處理與既有注音並列者（去重，保留注音）
    def sub_pair(s):
        # ZH ／/ pinyin 或 pinyin ／/ ZH
        pats = [
            (re.compile(r'(%s)\s*[／/]\s*([%s]+)' % (ZH_SYL, PY_CH)), 'zh_first'),
            (re.compile(r'([%s]+)\s*[／/]\s*(%s)' % (PY_CH, ZH_SYL)), 'py_first'),
            (re.compile(r'(%s)\s*[，,]\s*([%s]+)' % (ZH_SYL, PY_CH)), 'zh_first'),
            (re.compile(r'([%s]+)\s*[，,]\s*(%s)' % (PY_CH, ZH_SYL)), 'py_first'),
            (re.compile(r'(%s)\s+([%s]+)' % (ZH_SYL, PY_CH)), 'zh_first'),
            (re.compile(r'([%s]+)\s+(%s)' % (PY_CH, ZH_SYL)), 'py_first'),
        ]
        changed = True
        while changed:
            changed = False
            for rx, kind in pats:
                m = rx.search(s)
                if not m:
                    continue
                if kind == 'zh_first':
                    zh, py = m.group(1), m.group(2)
                else:
                    py, zh = m.group(1), m.group(2)
                z = conv_token(py)
                if not z or not ok_ctx(s, m.start(), m.end()):
                    continue
                if z == zh:
                    s = s[:m.start()] + zh + s[m.end():]
                    log.append(('dedupe', py, zh))
                    changed = True
                else:
                    # 注音與拼音不一致：保留注音，另記警告
                    log.append(('mismatch', py, zh))
        return s

    def repl(m):
        w = m.group(0)
        if not ok_ctx(text, m.start(), m.end()):
            return w
        z = conv_token(w)
        if not z:
            return w
        log.append(('conv', w, z))
        return z

    text = sub_pair(text)
    # sub_pair 內文已用原 text 判 ctx，重跑以新 text 為準
    def repl2(m):
        w = m.group(0)
        if not ok_ctx(m.string, m.start(), m.end()):
            return w
        z = conv_token(w)
        if not z:
            return w
        log.append(('conv', w, z))
        return z
    text = TOK.sub(repl2, text)
    return text


def fix_brackets(text, log):
    # 雙層括號 typo
    if '（（按：〕' in text:
        text = text.replace('（（按：〕', '（按：')
        log.append(('typo', '（（按：〕', '（按：'))
    # 〔按：…〕 / 〔校按：…〕 → （按：…）
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith('〔按：', i) or text.startswith('〔校按：', i):
            start = i
            j = i + 1
            depth = 1
            while j < n and depth:
                if text[j] == '〔':
                    depth += 1
                elif text[j] == '〕':
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if j < n and text[j] == '〕':
                inner = text[i + 1:j]
                if inner.startswith('校按：'):
                    inner = '按：' + inner[3:]
                out.append('（' + inner + '）')
                log.append(('note_bracket', text[start:j + 1][:40], '（' + inner[:36] + '）'))
                i = j + 1
                continue
        out.append(text[i])
        i += 1
    return ''.join(out)


def fix_notes(text, log):
    # 〔按〕 在括號內 → 按：
    if '（〔按〕' in text:
        text = text.replace('（〔按〕', '（按：')
        log.append(('note_inline', '（〔按〕', '（按：'))
    # 獨立按語塊 【按】 / 【按（…）】
    if '【按' in text:
        parts = text.split('\n\n')
        changed = False
        for idx, p in enumerate(parts):
            if p.startswith('【按】'):
                body = p[4:].lstrip()
                parts[idx] = '（按：' + body + '）'
                log.append(('note_block', '【按】', '（按：…）'))
                changed = True
            elif p.startswith('【按（'):
                m = re.match(r'^【按（(.+?)）】\s*\n?(.*)$', p, re.S)
                if m:
                    title, rest = m.group(1), m.group(2)
                    parts[idx] = '（按：' + title + '。' + ('\n' + rest if rest else '') + '）'
                    log.append(('note_block', '【按（%s）】' % title, '（按：…）'))
                    changed = True
        if changed:
            text = '\n\n'.join(parts)
    # 註：/注：標籤 → 按：；原注 → 原註
    for a, b in (('（註：', '（按：'), ('（注：', '（按：'), ('（原注：', '（原註：')):
        if a in text:
            c = text.count(a)
            text = text.replace(a, b)
            log.append(('tag', a, b))
    # vs
    if ' vs ' in text:
        text = text.replace(' vs ', '與')
        log.append(('vs', ' vs ', '與'))
    return text


def fix_text(text, log):
    text = fix_brackets(text, log)
    text = fix_notes(text, log)
    text = pinyin_to_zhuyin(text, log)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    total = 0
    log_all = []
    for book in BOOKS:
        path = os.path.join(B, '定稿', book + '.jsonl')
        rows = [json.loads(x) for x in io.open(path, encoding='utf-8') if x.strip()]
        changed = 0
        for r in rows:
            log = []
            new = fix_text(r.get('translation') or '', log)
            if new != (r.get('translation') or ''):
                changed += 1
                total += 1
                log_all.append((book, r['key'], log))
                if not a.dry:
                    r['translation'] = new
            for s in (r.get('segments') or []):
                log = []
                new = fix_text(s.get('translation') or '', log)
                if new != (s.get('translation') or ''):
                    log_all.append((book, r['key'] + '/seg', log))
                    if not a.dry:
                        s['translation'] = new
        print('%s 改 %d 列' % (book, changed))
        if not a.dry:
            with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print('合計改 %d 列（row 層）' % total)
    # 摘要
    cnt = Counter()
    samples = {}
    for book, key, log in log_all:
        for kind, x, y in log:
            cnt[kind] += 1
            samples.setdefault(kind, []).append((book, key, x, y))
    for k, v in cnt.items():
        print('\n##', k, v)
        for s in samples[k][:12]:
            print('  ', s)
    if a.dry:
        # 全部 mismatch 列出
        for book, key, log in log_all:
            for kind, x, y in log:
                if kind == 'mismatch':
                    print('MISMATCH', book, key, x, y)


if __name__ == '__main__':
    main()
