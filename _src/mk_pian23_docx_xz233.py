# -*- coding: utf-8 -*-
"""用 xz233.txt（審核校閱後的最終回覆）重出第2、3篇 Word：
每段＝【鈔文】/【記文】原文 → 白話 → **補註**（有才加）。
版面沿用 mk_pian23_docx.py（標楷體 14pt、A4）。
"""
import importlib.util
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('docx23', os.path.join(B, '_src', 'mk_pian23_docx.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

TR = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129', 'xz233.txt')
NOTE_RE = re.compile(r'^\s*\*\*補註\*\*\s*[:：]\s*', re.M)


def parse(path):
    t = io.open(path, encoding='utf-8').read()
    parts = re.split(r'^## (\S+)\s*$', t, flags=re.M)
    out = {}
    for i in range(1, len(parts), 2):
        key = parts[i].strip()
        body = parts[i + 1]
        note = ''
        mm = NOTE_RE.search(body)
        if mm:
            note = body[mm.end():].strip()
            body = body[:mm.start()]
        body = re.sub(r'\n{3,}', '\n\n', body).strip()
        tr = strip_orig_notes(apply_fixes(clean_md(body)))
        tr = re.sub(r'^\s*(?:【(?:鈔文|記文)】\s*)+', '', tr)
        out[key] = dict(translation=norm_codes(tr),
                        note=norm_codes(apply_fixes(clean_md(note))))
    return out


def clean_md(s):
    """去掉殘留 markdown（粗體/斜體星號、行首 >／-、行內 code 反引號）。"""
    s = (s or '').replace('**', '').replace('*', '').replace('`', '')
    lines = []
    for ln in s.split('\n'):
        ln = re.sub(r'^\s*(?:>\s*)?[-–・]?\s*', '', ln)
        lines.append(ln.rstrip())
    return '\n'.join(lines).strip()


# 校閱回饋的修訂：內部段號改自然指代、錯別字、考據與義理修正
FIXES = [
    # 鈔114：「稚音地」原註補出，並與下文《資持記》辨正呼應
    ('將「犍稚」（鈔文原註：「犍」讀作巨寒反；「稚」音「地」）翻譯為漢語',
     '將「犍稚」（據藏經本《行事鈔》夾注：「犍」音虔，「稚」音地；惟下文《資持記》辨正此「稚」字與「音地」係後人誤改）翻譯為漢語'),
    # 聚落界、蘭若界：暗補的原書夾注要標明「鈔文省略、據原書補出」
    ('（原注：《十誦律》下文雖說界限到『行來處』，但這只是外圍的勢分分齊；依《四分律》，聚落界只取聚落四周的院相本身。）',
     '（原注，鈔文省略未錄，今據藏經本《行事鈔》夾注補出：《十誦律》下文雖說界限到『行來處』，但這只是外圍的勢分分齊；依《四分律》，聚落界只取聚落四周的院相本身。）'),
    ('（原注：《明了論疏》說是一鼓聲能傳及的距離）',
     '（原注，鈔文省略未錄，今據藏經本《行事鈔》夾注補出：《明了論疏》說是一鼓聲能傳及的距離）'),
    # P205：古記名稱
    ('（如《增輝記》、《會正記》等）', '（如《增暉記》、《鈔批》等）'),
    # P255：《四分律》引號內不再夾《資持記》夾注
    ('說：「有四種僧：', '說：「有四種僧。」律文接著明列：'),
    ('一、四人僧：除了受大戒（包括教授師白召入眾、戒師對眾問難白和這兩個單白羯磨，以及中國受戒的正授一白四羯磨）、自恣（五德和僧的一個單白羯磨）、出罪（懺除僧殘罪的一白四羯磨）之外，其餘一切羯磨都可以作。',
     '一、四人僧：除了受大戒、自恣、出罪之外，其餘一切羯磨都可以作。（《資持記》註：受大戒中，包括教授師白召入眾、戒師對眾問難白和這兩個單白羯磨，以及中國受戒的正授一白四羯磨；自恣指五德和僧的一個單白羯磨；出罪指懺除僧殘罪的一白四羯磨。）'),
    ('四、二十人僧：一切羯磨都應當可以作。」', '四、二十人僧：一切羯磨都應當可以作。'),
    # P238：刪「或依說戒堂」（時間邏輯倒錯）
    ('（當時佛制須一化盡集，或依說戒堂，不依此六相）',
     '（當時佛制須一化盡集，不依此六相）'),
    # P235：戒名
    ('《四分律》卷二十二〈比丘尼獨入村戒〉',
     '《四分律》卷二十二〈比丘尼僧殘・獨行戒〉'),
    # P224：「語冠首題」不可解成篇題之首
    ('「通局」二字高居本篇篇題（〈集僧通局篇〉）之首',
     '「通局」二字就標舉在本篇篇首的總題（〈集僧通局篇〉）之中'),
    # P223：「曲而釋之」是貶義，主詞是《古記》
    ('此外，由於《古記》對鈔文這段話妄加錯解，所以我拿《羯磨疏》來互相對照，委細周詳地把這段原委解釋清楚。',
     '此外，《古記》對鈔文這段話妄加錯解；拿《羯磨疏》來對照，就可看出它完全是牽強曲解。'),
    # P209 補註 3：刪掉誤拼的《十誦律》卷四十八
    ('檢《十誦律》卷四十八（「與僧作小食中食怛鉢那……打揵搥」）、卷十七',
     '檢《十誦律》卷十七'),
    # 白話裡的段號殘留
    ('（鈔134後半「又前四人若據自行……」）', '（上段鈔文後半「又前四人若據自行……」）'),
    ('（鈔136）', '（上一段鈔文）'),
    ('鈔136這段鈔文', '這段鈔文'),
    ('之一一衣', '之一衣'),
    ('（見下 P208）', '（見下段「二時至」釋）'),
    ('詳見下 P212 辨明', '詳見下段「七種集法」辨明'),
    ('詳見 P213 考辨', '詳見下段「梵號」考辨'),
    ('（見下 P219）', '（見下「長打」一節）'),
    ('（鈔162）', '（下段問答）'),
    ('（見下 P305「上句明異界非別，下句言通三業四儀」）',
     '（見下段「上句明異界非別，下句言通三業四儀」）'),
    ('（見下 P307）', '（見下段）'),
    ('（P313）', '（下段）'),
    ('（P314）', '（下段）'),
    ('前文（P311）', '前文'),
    ('（見 P321）', '（見下文）'),
    ('（P321）', '（下文）'),
    # ---- 第3篇校閱：義理與翻譯修訂 ----
    ('又怎麼可能一整個僧團大眾裡面竟然找不出一個懂得念誦的人（竟無解者）？律文與《行事鈔》在這裡特地標明',
     '可見律文所說的「竟無解者」，是指整個僧團裡竟然找不到真正通曉律法（緣起、開遮持犯）的人，而不是說連會照本念誦的人都沒有！律文與《行事鈔》特地標明'),
    ('（亦即唯獨被治罰者除外、不許坐下）', '（亦即被治罰者依律不許就坐，站著亦不算別眾）'),
    ('（即自恣和僧一白，以及受戒召入、對問二白）',
     '（即自恣時的五德白和僧，以及邊方受戒的教授師白召入眾、戒師對眾問難白和）'),
    ('（在受戒一開始一次問和，後面就不再逐條分問）',
     '（差教授師時先總問一次「受戒羯磨」，其餘三法──包含威儀師入眾白召──都不再另行問和）'),
    ('」（等語）', '」'),
    ('如授戒時戒師向僧白和請任問難，以及捨墮罪中受懺主向僧白和請求受懺。',
     '如授戒時戒師在僧中先作單白，問僧是否和合聽許其主持羯磨（問難另由教授師負責）；以及捨墮罪中懺主自己單白和僧，請求大眾受其懺悔並還財。'),
    ('（如戒師對眾問遮難、或受懺主向僧作白等）', '（如戒師向僧白和、或懺主向僧作白等）'),
    ('（原文作「若言：『我是白衣……』」）', '（原文作「若言：『我白衣……』」）'),
    ('這或許是後人因為錯解文意而妄加改動，也或許是傳抄時脫漏了文字。',
     '這或許是後人因為錯解文意而妄加改動，也或許是傳抄時脫漏了文字。只是如此一來，元照同時也留下一個疑問：為何現存傳本只見〈淫戒〉文，而沒有〈受戒〉中多出的「醉人」一項？究竟是祖師原本只引〈淫戒〉，還是後人也把「醉人」誤改、傳寫脫漏了？'),
]


def apply_fixes(s):
    for a, b in FIXES:
        s = s.replace(a, b)
    return s


def strip_orig_notes(s):
    """白話正文不保留〔原注…〕記號（原文段已顯示），改為一般文句。"""
    s = re.sub(r'〔(?:元照律師夾註：)?([^〕]*)〕', r'\1', s)
    return s.replace('〔', '').replace('〕', '')



# 原文顯示修補：校閱指出《行事鈔》原書夾注漏錄／漏右括號
SOURCE_FIXES = {
    '鈔170': [('次明別眾。有二：初明別相，後明成不。',
               '次明別眾。有二：初明別相，後明成不。（謂同一界住，相中有乖〔大正藏舊作「華」〕，不同僧法，故云別眾也）')],
    '鈔172': [('唯據清淨一色。', '唯據清淨一色。（淨僧睡定，身不至僧，亦不足也）')],
    '鈔179': [('自餘一切皆須坐秉。', '自餘一切皆須坐秉（必有餘緣，行臥亦得）。')],
    'P270': [('二不乞直與〔如諸差人及治諫等。', '二不乞直與〔如諸差人及治諫等。〕')],
    'P296': [('〔殘蘭等同此說。', '〔殘蘭等同此說。〕')],
}


def norm_codes(s):
    return (s or '').replace('T1804', 'T40n1804').replace('T1428', 'T22n1428')


def apply_source_fixes(key, src):
    for a, b in SOURCE_FIXES.get(key, []):
        src = src.replace(a, b)
    return src

def add_section(doc, kind, src, entry):
    label = '【鈔文】' if kind == '鈔' else '【記文】'
    color = m.C_CAO if kind == '鈔' else m.C_JI
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = m.Pt(1)
    pf.space_after = m.Pt(1)
    r = p.add_run(label)
    m.set_font(r, 10.5, color, True)
    r2 = p.add_run(src)
    m.set_font(r2, 14, m.C_SRC)

    tr = (entry.get('translation') or '').strip()
    if tr:
        for i, seg in enumerate(re.split(r'\n+', tr)):
            m.para(doc, seg, size=14, color=m.C_INK, after=(4 if i == 0 else 2))
    else:
        m.para(doc, '（尚無譯文）', size=10.5, color=m.C_GRAY, after=3)

    note = (entry.get('note') or '').strip()
    if note:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = m.Pt(2)
        pf.space_after = m.Pt(6)
        pf.left_indent = m.Cm(0.45)
        r = p.add_run('補註：')
        m.set_font(r, 9.5, m.C_ACCENT, True)
        lines = [x.strip() for x in note.split('\n') if x.strip()]
        for li, line in enumerate(lines):
            if li:
                p.add_run().add_break()
            r = p.add_run(line)
            m.set_font(r, 10, m.C_DICT)


def add_title_page(doc, ch):
    """標題頁：補列《資持記》作者宋·元照律師。"""
    m.para(doc, '', size=12, after=0)
    m.para(doc, '四分律行事鈔資持記合編', size=24, color=m.C_TITLE, bold=True,
           align=m.WD_ALIGN_PARAGRAPH.CENTER, before=76, after=4)
    m.para(doc, '白話對照本', size=16, color=m.C_ACCENT, bold=True,
           align=m.WD_ALIGN_PARAGRAPH.CENTER, after=8)
    m.para(doc, '', size=12, after=0)
    m.para(doc, ch['title'], size=15, color=m.C_SRC, bold=True,
           align=m.WD_ALIGN_PARAGRAPH.CENTER, after=3)
    m.para(doc, '南山三大部・句級合編　唐·道宣律師 撰／述　宋·元照律師 撰記', size=10.5,
           color=m.C_GRAY, align=m.WD_ALIGN_PARAGRAPH.CENTER, after=2)
    m.para(doc, '標楷體 14pt‧依 2026-11-30 校閱定稿重出', size=9.5,
           color=m.C_GRAY, align=m.WD_ALIGN_PARAGRAPH.CENTER, after=0)
    doc.add_page_break()


def build(ch, mat, trans):
    doc = m.new_doc()
    add_title_page(doc, ch)
    m.para(doc, ch['name'], size=12.5, color=m.C_SRC, bold=True, before=8, after=3)

    ch_data = [c for c in mat['chapters'] if c['no'] == ch['no']][0]
    cmap = {r['key']: r['source'] for r in ch_data['chao']}
    jmap = {u['p']: u for u in ch_data['ji']}
    align = json.load(io.open(os.path.join(m.SRC, ch['align']), encoding='utf-8'))

    n_sec = n_note = n_missing = 0
    for u in align['units']:
        for k in u['chao']:
            e = trans.get('鈔' + k, {})
            add_section(doc, '鈔', apply_source_fixes('鈔' + k, cmap[k]), e)
            n_sec += 1
            n_note += 1 if e.get('note') else 0
            n_missing += 0 if (e.get('translation') or '').strip() else 1
        for p in u['ji']:
            e = trans.get('P' + p, {})
            add_section(doc, '記', apply_source_fixes('P' + p, jmap[p]['source']), e)
            n_sec += 1
            n_note += 1 if e.get('note') else 0
            n_missing += 0 if (e.get('translation') or '').strip() else 1

    fn = os.path.join(m.OUT, '四分律行事鈔資持記合編_%s.docx' % ch['title'].replace('\u3000', ''))
    for suffix in ('', '_校訂', '_校訂2'):
        target = fn if not suffix else fn[:-5] + suffix + '.docx'
        try:
            doc.save(target)
            if suffix:
                print('（原檔被鎖定，改存 %s）' % os.path.basename(target))
            break
        except PermissionError:
            continue
    else:
        raise RuntimeError('所有檔名都被鎖定: ' + fn)
    print('%s paragraphs=%d sections=%d notes=%d missing=%d' %
          (os.path.basename(fn), len(doc.paragraphs), n_sec, n_note, n_missing))
    return fn


def main():
    if not os.path.isdir(m.OUT):
        os.makedirs(m.OUT)
    trans = parse(TR)
    mat = json.load(io.open(m.MAT, encoding='utf-8'))
    print('xz233 段數', len(trans))
    for ch in m.CHAPTERS:
        build(ch, mat, trans)


if __name__ == '__main__':
    main()
