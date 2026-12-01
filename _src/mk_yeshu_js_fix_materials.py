# -*- coding: utf-8 -*-
"""產「業疏 08尾＋09＋10 J↔S 修正材料」：針對 r18.txt 已知問題，要求 AI 重吐修正後 units。

問題：
  08尾：r18 只有 1 unit（J0808–J0817 全→S2609），需重判。
  09：J0901（篇題，僅 5 字）被硬配 S2610–S2654 共 45 段；S2611–S2654 應為 jm:[]。
      另 J0902 等長段未拆，需視情況拆 Jxxxx-1…
  10：漏 S2753、S2754、S2755、S2762（無對應 J，應用 jm:[]）。
"""
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R18 = os.path.join(B, '材料', '18_業疏08尾-09-10_J對S重對位材料', 'r18.txt')
OUT = os.path.join(B, '材料', '20_業疏08尾09_10_J對S修正材料')
PROMPT = ('修正下列 J↔S 對位，只輸出 JSON：'
          '{"scope":"…","segs":{可選},"units":[{"jm":["J…"],"shu":["S…"],"note":"…"}]}\n'
          '規則：① S 每段都要被某 unit 覆蓋；疏有而羯磨文無者用 jm:[]。'
          '② 篇題 J 只對篇題 S；其餘疏文用 jm:[]。'
          '③ 長 J 若含多個獨立羯磨文，可拆成 Jxxxx-1、Jxxxx-2…（segs 放各段，串接須等於原 J 全文），units 用拆分代號。'
          '④ 不確定的在 note 說明，不要硬配。')


def parse_json_values(t):
    vals = []
    depth = 0
    start = None
    instr = esc = False
    for i, ch in enumerate(t):
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
            continue
        if ch in '[{':
            if depth == 0:
                start = i
            depth += 1
        elif ch in ']}':
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    vals.append(json.loads(t[start:i + 1]))
                except Exception:
                    pass
                start = None
    return vals


def main():
    jm = H.parse_jm()
    segs, _ = H.build_ys()
    jtxt = {}
    for pi, (name, paras) in enumerate(jm, 1):
        cl = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(cl, 1):
            jtxt['J%02d%02d' % (pi, j)] = p
    old = {}
    for v in parse_json_values(io.open(R18, encoding='utf-8').read()):
        for o in (v if isinstance(v, list) else [v]):
            if isinstance(o, dict) and o.get('scope'):
                old[o['scope']] = o.get('units') or []
    os.makedirs(OUT, exist_ok=True)

    def write(name, title, js, a, b, old_units, extra=''):
        lines = ['# 業疏 %s — J↔S 修正材料' % title, '',
                 '## 提示詞', '', PROMPT, '']
        if extra:
            lines += ['## 修正重點', '', extra, '']
        lines += ['---', '', '## 一、現有 r18 對位（要修正；可全部重判）', '', '```json',
                  json.dumps({'units': old_units}, ensure_ascii=False, indent=1), '```', '',
                  '## 二、J 段（可重判／可拆段）', '']
        for code in js:
            lines += ['### ' + code, '', jtxt[code].strip(), '']
        lines += ['## 三、疏文 S 段（S%04d–S%04d；本檔要求覆蓋此範圍）' % (a, b), '']
        for k in range(a - 1, b):
            sid = 'S%04d' % (k + 1)
            key, si, lab, txt = segs[k]
            lines += ['### %s｜`%s`｜seg%d｜%s' % (sid, key, si, lab), '', txt.strip(), '']
        lines += ['---', '', '## 回覆格式（只輸出 JSON）', '',
                  '```json',
                  '{"scope":"%s","segs":{},"units":[{"jm":["…"],"shu":["…"],"note":"…"}]}' % title,
                  '```', '']
        p = os.path.join(OUT, name)
        io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines).rstrip() + '\n')
        print(name, os.path.getsize(p))

    write('08tail_修正.md', '第08篇尾（亡物十段）',
          ['J08%02d' % i for i in range(8, 18)], 2584, 2609,
          old.get('第08篇尾（亡物十段）') or [],
          '- r18 把 J0808–J0817 全部併成 1 個 unit（只對 S2609）；請依文意重判是否應拆成多個 unit，'
          '或確認十段羯磨文都同屬 S2609 的總標。')
    write('09_修正.md', '第09篇 懺六聚法（S2610–S2673）',
          ['J0901', 'J0902', 'J0903'], 2610, 2673,
          [u for u in (old.get('第09篇 懺六聚法') or []) if any(
              s in ('S2610', 'S2611', 'S2655', 'S2669', 'S2674') for s in (u.get('shu') or []))],
          '- r18 把只有 5 字的篇題 J0901 硬配 S2610–S2654（45 段）；S2611–S2654 是「疏有而羯磨文無」，請改 jm:[]。\n'
          '- J0901 只應對 S2610（釋篇名）。\n'
          '- J0902 是否需拆成 J0902-1… 請依「懺悔通義 vs 正宗消文」判斷；長段可拆，拆後 segs 串接需等於 J0902 全文。')
    write('10_修正.md', '第10篇 雜法住持',
          ['J10%02d' % i for i in range(1, 40)], 2753, 2762,
          old.get('第10篇 雜法住持') or [],
          '- r18 漏了 S2753（篇題）、S2754（大科標分）、S2755（篇首敘意）、S2762（業疏後跋）；'
          '這四段沒有對應羯磨文，請補 jm:[] unit。\n'
          '- J1022–J1039 為卷尾題／附錄，無疏文，維持 shu:[]。')
    readme = ['# 業疏 08尾＋09＋10 J↔S 修正材料', '',
              '針對 `r18.txt` 的已知問題重吐修正 units；三檔各自回覆 JSON。', '',
              '| 檔 | 範圍 | 修正重點 |', '|:--|:--|:--|',
              '| `08tail_修正.md` | J0808–J0817、S2584–S2609 | r18 只有 1 unit，重判是否拆 |',
              '| `09_修正.md` | J0901–J0903、S2610–S2673 | J0901 只對 S2610；S2611–S2654 改 jm:[]；長段可拆 |',
              '| `10_修正.md` | J1001–J1039、S2753–S2762 | 補 S2753–2755、S2762 的 jm:[] |', '',
              '回覆後把三份 JSON 合併，即可取代 r18 的對應 scope。', '']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE ->', OUT)


if __name__ == '__main__':
    main()
