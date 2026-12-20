# -*- coding: utf-8 -*-
"""yf63：列出 REVIEW 指定片語在業疏定稿的上下文，避免誤改。"""
import io, json, os, re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]

PATTERNS = [
    '無味', '味於即機', '艸味', '冥味', '想無', '名、句、味',
    '昆尼', '昆尼母', '毘尼母', '母論',
    '紗', '玅',
    '誠', '教誠', '誠勸', '誠文', '誡',
    '垃', '竝', '並',
    '跋闇', '跋闍', '闇尼', '闍尼', '闇梨',
    '扐', '剏',
    '泝', '㳂', '沿濫',
    '稀', '稊',
    '往止', '住止',
    '逃卦', '迍卦',
    '曲禮日', '曲禮曰',
    '半尸迦', '半迦尸',
    '鳥板反', '烏板反',
    '出入品', '出八品',
    '不丟', '不去',
    '就事是中', '就事而言',
    '金票', '金粟',
    '委胃', '委冒',
    '列命中', '列名中',
    '座營', '座菅',
    '第冊', '第41冊',
    '疑「互」為「互」', '疑「互」為「亙」',
    '四、人非', '四、人法非', '見本書卷四之五',
    '業疏》前文（卷一之三）', '濟緣記》下文（卷一之六）',
    '順師', '願師', '今依之逕改',
    '解善惡。言議', '解善惡言議', '善惡言语', '善惡言語', '善惡言議',
    '昔記謾解', '昔記謖解',
    '底本重出', '前文所述',
]

fields = ('display_source', 'translation')
seen = set()
for pat in PATTERNS:
    out = []
    for r in rows:
        for f in fields:
            v = r.get(f) or ''
            for m in re.finditer(re.escape(pat), v):
                a = max(0, m.start() - 45); b = min(len(v), m.end() + 55)
                snip = v[a:b].replace('\n', ' / ')
                key = (r['key'], f, snip)
                if key in seen:
                    continue
                seen.add(key)
                out.append((r['key'], f, snip))
    if not out:
        print('%-22s : 0' % pat)
        continue
    print('%-22s : %d' % (pat, len(out)))
    for k, f, s in out[:4]:
        print('   %s [%s] …%s…' % (k, f, s))
