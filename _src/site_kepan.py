# -*- coding: utf-8 -*-
"""科判上線（義鈔／尼鈔／業疏／戒疏共用）：逐科插入白話對照正文＋全科判總表。

輸入：
  定稿/<book>_kepan.json          科判全文樹（roots；業疏／戒疏取 X0727／X0713 嵌套樹）
  定稿/<book>_kepan_align.json    逐科對位／原書排科落點（正文插入位置）
  定稿/<book>_kepan_tree_align.json  （業疏／戒疏）科判樹 node → 排科落點的單調對齊
輸出：
  docs/<book>/pNNN.html           對應對照段前插入 <div class="kp-head"> 科名行（不增加 pair）
  docs/<book>/kepan.html          全科判總表，每條連到「原文｜白話」對應位置
  docs/<book>/index.html          全書篇目加科判入口
  docs/nav.json                   specials.<book> → 側欄與首頁書卡按鈕

必須在 site_chapters.py 之後、build_nav_data.py／validate_site.py 之前執行；
三鈔的 align.json 是人工對位權威（apply_kepan_split_match.py 寫回），業疏／戒疏
由 extract_kepan_cbeta.py＋map_kepan_tree.py 抽取，均為既有定稿資料，本腳本只讀。
所有 HTML 由本腳本重建，不手改 docs/。
"""
import argparse
import html
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_assets as SA  # noqa: E402

MAIN_OPEN = '<main id="main" tabindex="-1">'
MAIN_CLOSE = '</main>'
KP_ENTRY = '<p class="kp-entry">'
KP_HEAD = '<div class="kp-head'
KP_BOX = '<details class="kp-box">'

BOOKS = {
    'yichao': {'source': '宋·元照《四分律拾毗尼義鈔科》（CBETA X0746）',
               'author': '宋·元照', 'nav_label': '義鈔科判', 'chapters': 17,
               'unit': '科分', 'item_unit': '科目',
               'chap_skip': {'k10'},
               'pointers': [('k02/1/%d' % i, 'k%02d' % (i + 2 if i < 8 else i + 3))
                            for i in range(1, 16)]
                           + [('k02/0', 'k02-1'), ('k02/1', 'k02-2-1')]},
    'nicao': {'source': '宋·允堪《四分比丘尼鈔科》（CBETA X0723）',
              'author': '宋·允堪', 'nav_label': '尼鈔科判', 'chapters': 31,
              'unit': '科分', 'item_unit': '科目',
              'pointers': [('n00/1/1/1/1', 'n01'), ('n00/1/2', 'n37')],
              'block_pointers': {'n24': 'n20/1/0/4', 'n25': 'n20/1/0/5',
                                 'n26': 'n20/1/0/6', 'n27': 'n20/1/1'}},
    'yeshu': {'source': '宋·元照《四分律刪補隨機羯磨疏科》（X0727）＋底本 X0728 原書排科',
              'author': '宋·元照', 'nav_label': '業疏科判', 'chapters': 12,
              'unit': '卷', 'item_unit': '科目', 'pointers': [], 'native': True},
    'jieshu': {'source': '宋·元照《釋四分律含注戒本疏科》（X0713）＋底本 X0714 原書排科',
               'author': '宋·元照', 'nav_label': '戒疏科判', 'chapters': 12,
               'unit': '卷', 'item_unit': '科目', 'pointers': [], 'native': True},
    'xingshichao': {'source': '宋·元照《四分律行事鈔科》（CBETA X0738）',
                    'author': '宋·元照', 'nav_label': '行事鈔科判', 'chapters': 34,
                    'unit': '科分', 'item_unit': '科目', 'pointers': [],
                    'page_unit': '分頁',
                    'chap_first_override': {'p002': 'kp-xingshichao-233'},
                    'dir': 'hebian'},
}


def read(p):
    with io.open(p, encoding='utf-8') as f:
        return f.read()


def write(p, s):
    import time
    tmp = p + '.tmp'
    for i in range(6):
        try:
            with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                f.write(s)
            os.replace(tmp, p)
            return
        except OSError:
            if i == 5:
                raise
            time.sleep(0.4 * (i + 1))


def esc(s):
    return html.escape(s or '', quote=True)


def fmt(n):
    return '{:,}'.format(n)


# 顯示層異體字歸併：保留底本原字於 data-orig，並可切換還原（不更動定稿原文）。
# 「闕」是「具闕／闕緣／闕缺」的實詞正字，非「缺」異體；誤併會把「院有闕缺」變成「院有缺缺」。
VARIANTS = {'佗': '他', '祗': '祇', '𣑽': '梵', '它': '他',
            '𢍉': '卑', '䔉': '蒜', '胷': '胸', '盋': '鉢', '弐': '式',
            '\U0002f835': '灰', '虗': '虛', '罸': '罰', '徃': '往', '煑': '煮',
            '羮': '羹', '䑛': '舐', '筭': '算', '輙': '輒', '婬': '淫',
            '緜': '綿', '呪': '咒', '竪': '豎', '歛': '斂',
            '巳': '己', '覔': '覓', '悞': '誤', '𨳝': '閏'}
# 僅供前端搜尋正規化（不包裹 .kp-var，避免改動底本原字）
VARIANTS_JS_EXTRA = {'槌': '椎', '牀': '床', '迴': '廻', '汙': '污'}


def norm_var_text(s):
    """純文字異體字歸併（供 data-crumb / 麵包屑等屬性使用，不動原始 data-orig／title）。"""
    for orig, norm in VARIANTS.items():
        if orig in s:
            s = s.replace(orig, norm)
    return s


def note_sort_key(item):
    """CBETA 校注鍵數值排序（A1, A2, ..., A10, A11 而非字典序）。"""
    k = item[0]
    prefix = re.sub(r'\d+', '', k)
    m = re.search(r'\d+', k)
    return (prefix, int(m.group(0)) if m else 0, k)


def circle(s):
    """保留 ○ 折行記號；異體字只輸出單一正規字，底本字存 data-orig 供 JS 切換。"""
    out = esc(s).replace('○', '<span class="kp-circle">○</span>')
    for orig, norm in VARIANTS.items():
        if orig in out:
            out = out.replace(orig, '<span class="kp-var" data-orig="%s" data-norm="%s" '
                              'title="底本作：%s">%s</span>'
                              % (esc(orig), esc(norm), esc(orig), esc(norm)))
    return out


# 底本疑似訛誤／體例存疑：忠實保留底本，另附淡淡校勘註（可切換）
# (科名片段, 說明)；以科名片段動態定位錨點，避免硬寫 ID 失效
KP_NOTES = {
    'jieshu': [
        ('二問示釋', '底本 X0714 如此；其下分「初立問、二答釋」，疑為「問答釋」之異寫或訛字，存疑備考。'),
        ('三遣末具', '底本 X0713 作「末具」，對照正文疑為「未具」，存疑備考。'),
        ('則序正流通', '底本作「則」，母科作「別」，兩處異文並存。'),
        ('二然下然六和釋', '底本重出「然」字，疑衍，存疑備考。'),
        ('二注釋', '底本作「二注釋」，相鄰同級皆作「二釋注」，體例不一。'),
        ('初敘問', '底本 X0713 作「初敘門」，疏文設問「何以分者？」、記文作「初問」，已校作「初敘問」。'),
        ('二就下隨釋(八)', '底本 X0713 誤刻「(二)」，其下實統八門（初捨不捨別～八沙彌任運），已校作「(八)」。'),
        ('二為下別配(四)', '底本 X0713／X0714 作「刖配」，依體例校作「別配」。'),
        ('初難三義不具', '底本 X0713 作「初難三義下具」，疏文作「三義難具」，已校作「不具」。'),
        ('二今下用兩意以定', '底本 X0713 作「用而意以定」，疏文作「今用兩意，以定前後」，已校作「兩」。'),
        ('二餘下無重犯(二)', '底本 X0713 作「二者下」，疏文起首「餘二十六戒」，已校作「二餘下」。'),
        ('三後師依文有無', '底本 X0713 作「依衣有無」，依「依《律》文好……文中不明僧悔」，已校作「依文」。'),
        ('二未下隨釋(二)', '底本 X0713 作「二末下」，疏文起首「未受具前」，已校作「二未下」。'),
        ('品位作下', '底本 X0714 誤於「作便有犯」處斷科，「作便有犯」四字實屬上一科「餘七十六，並是止持」末句，存疑備考。'),
        ('三戒單缺又下', '底本 X0714 誤於「又闕第三，捨還非用」首字斷章，前四戒疏文被割入後三戒一段，存疑備考。'),
        ('二有下正明(二)', '底本 X0713 作「二名下正明」，對應疏文起首「有十二戒」，無「名」字，已校作「二有下正明」。'),
        # 以下為 X0713 原典自身疑似訛誤／重出，底本原字不逕改，逐條存疑備考
        ('二正舉', '底本 X0713 如此；後接「二然下明標簡」「三問開迷」，疑「初」之訛，存疑備考。'),
        ('二總舉', '底本 X0713 如此；後接「二何下別配」「三講下結示」，疑「初」之訛，存疑備考。'),
        ('三釋注', '底本 X0713 如此；前為「初分文」、母科標(二)，疑「二」之訛，存疑備考。'),
        ('初戒本', '底本 X0713 如此；前為「初戒緣」、母科標(二)，疑「二」之訛，存疑備考。'),
        ('五一說便戒', '底本 X0713 如此；依捨戒文義，疑「一說便成」之訛，存疑備考。'),
        ('二釋主', '底本 X0713 如此；對應「初釋文」，疑「釋注」之訛，存疑備考。'),
        ('初第釋三', '底本 X0713 如此；對照後接「釋第四」「釋第五」，疑「初釋第三」誤倒，存疑備考。'),
        ('二一下別釋釋', '底本 X0713 如此；衍一「釋」字，存疑備考。'),
        ('三此迦提不通', '底本 X0713 如此；對照同級「初問…」「二問…」「四問…」，疑漏「問」字，存疑備考。'),
        ('二戒不', '底本 X0713 如此；對應「初戒緣」，疑「戒本」之訛，存疑備考。'),
        ('初釋反塼右', '底本 X0713 如此；掘地戒不犯開緣，疑「反塼石」之訛，存疑備考。'),
        ('二就下釋今他犯', '底本 X0713 如此；疑「令他犯」之訛，存疑備考。'),
        ('二願相', '底本 X0713 如此；對照鄰近諸戒，疑「釋相」之訛，存疑備考。'),
        ('五為巳', '底本 X0713 作「巳」，疑「己」之形近訛，可對照 CBETA 校注 [A1-1]，存疑備考。'),
        ('三求入巳', '底本 X0713 作「巳」，疑「己」之形近訛，可對照 CBETA 校注 [A2-1]，存疑備考。'),
        ('八僧衣寬狹多少', '底本 X0713 與前一科「七僧衣寬狹多少」逐字重複，疑原典重出，存疑備考。'),
    ],
    'yeshu': [
        ('初明四僧秉法通塞', '底本標「(五)」，其下實有 8 項，子科數不符。'),
        ('初錯筭步限', '底本標「(二)」，其下實有 3 項，子科數不符。'),
        ('初間相如可足', '底本作「間」，疑為「問」之訛，存疑備考。'),
        ('初引被所執', '底本作「被」，疑為「彼」之訛，存疑備考。'),
        ('初約法情往分', '底本 X0727 作「往」，疑為「性」之訛；對照 X0728 同處排科作「待分」（對待法爾與逐情），存疑備考。'),
        ('二稱名', '底本 X0727 作「二稱分」，依疏文「二『我某甲』者」，已校作「二稱名」。'),
        ('二余下親問', '底本 X0727 作「二人示下親問」，「余」字上下誤拆為「人示」，已校作「二余下親問」。'),
        ('二問自依須否', '底本 X0728 作「二問自衣須否」，X0727 與疏文「自身他依，復須依不」作「依」，已校作「依」。'),
        ('初通示兩位(二)', '底本 X0727 誤刻「(三)」，X0728 作「二」，其下實有 2 科，已校作「(二)」。'),
        ('三通論意', '底本 X0728 作「三通喻意」，X0727 作「通論意」；此段會通《五百問》論意，已校作「論」。'),
        ('二差五德(二)', '底本 X0727 作「善五德」，疏文作「二、差五德者」、記文作「次差五德」，已校作「差」。'),
        ('三一人心念法', '底本 X0727 作「三一人正念法」，X0728 與疏文作「心念法」，已校作「心念法」。'),
        ('初述意通標', '底本 X0727 作「迷意」，依疏文「述意」校作「述」。'),
        ('初受已是非(二)', '底本 X0727 作「受巳」，「巳」為「已」之訛，已校作「已」。'),
        ('三離等三人相乖失(二)', '底本 X0727 作「離上二人」，依記文「後三人約處中」及 X0728 排科「三三人相乖失」，已校作「離等三人」。'),
        ('初違情治法(二)', '底本 X0727 作「造情」，依疏文「違情」校作「違」。'),
        ('初約四緣統攝', '底本 X0727 作「統隨」，依義校作「統攝」。'),
        ('二倒作非', '底本 X0727 作「例作非」，疏文作「二倒作非」，已校作「倒」。'),
        ('二次下後隨義開(二)', '底本 X0727 標「(三)」，其下實分「初分文、二隨釋」二科，已校作「(二)」。'),
        ('○三集僧方法(三)', '底本 X0727 標「(二)」，其下實分「初標示、二牒釋、三斥濫」三科，已校作「(三)」。'),
        ('初引病緣明開結', '底本 X0727 作「聞結」，依疏文「開結」校作「開」。'),
        ('初不牒名', '底本 X0727 作「不歸名」，依 X0728 排科及疏文「不牒名」校作「牒」。'),
        ('二注下示屈曲', '底本 X0727 作「屈齒」，依疏文「屈曲」校作「曲」。'),
        ('三第三句', '底本 X0727 作「三第一句」，依兄弟科次（初第一句、二第二句、三第三句）校作「第三句」。'),
        ('初通示綱緣', '底本 X0727 作「網緣」，依 X0728 排科「綱緣」校作「綱」。'),
        ('初明綱', '底本 X0727 作「明網」，依義校作「明綱」。'),
        ('三何下配釋(二)', '底本 X0727 作「二何下配釋」，依 X0728 排科「三配釋」及兄弟序次（初標示、二斥訛、三配釋、四結誥）校作「三」。'),
        ('二凡下正釋(三)(如文)', '底本 X0727 標「(二)」，X0728 排科「二正釋三如文」列三項，已校作「(三)」。'),
        # 以下為 X0727 原典自身疑似訛誤／缺字，底本原字不逕改，逐條存疑備考
        ('五藉緣多多', '底本 X0727 作「多多」，對照前文存根「五藉緣多少」，疑「多少」之訛，存疑備考。'),
        ('二初下隨利別釋', '底本 X0727 作「隨利」，對照全書體例「隨科別釋」，疑「科」之訛，存疑備考。'),
        ('初委湯前一', '底本 X0727／X0728 作「湯」，疑「釋」之形訛，存疑備考。'),
        ('初敘問二閛', '底本 X0727／X0728 作「閛」，疑「關／門／難」之形訛，存疑備考。'),
        ('二自下正', '底本 X0727 作「二自下正」，疑脫「釋」字，存疑備考。'),
        ('二一下列所', '底本 X0727 作「二一下列所」，疑脫「行」字（或作「列所行」），存疑備考。'),
        ('二四引本律會通', '底本 X0727 起字提示「四」後疑脫「下」字，存疑備考。'),
        ('二若下斷成不', '底本 X0727 同層依序「初引教文／二義下約義說／二若下斷成不」，「二」疑「三」之訛，存疑備考。'),
        ('二余下舉事難', '底本 X0727 同層依序「初／二／二／四／五」，「二」疑「三」之訛，存疑備考。'),
        ('二又下釋非法', '底本 X0727 同層依序「初釋割截／二所下明長短／二又下釋非法」，「二」疑「三」之訛，存疑備考。'),
    ],
    'xingshichao': [
        ('八導俗化方篇第三十四', '底本 X0738 即作「第三十四」，依篇次實為「第二十四」，存疑備考。'),
        ('十二諸雜要行篇第二十七', '底本夾在「十」與「十二」之間，疑為「十一」，存疑備考。'),
        ('二列篇明', '底本作「明」，疑為「名」之訛，存疑備考。'),
        ('初遮性往分', '底本與《四分律刪繁補闕行事鈔》原作「遮性往分」，與下句「二開制往徵」對偶工整，字無訛；「往」謂就遮性之別以分判，不改作「性分」。'),
        ('初順戒住住', '底本重出「住」字，疑為「初順戒住法」，存疑備考。'),
        ('列標舉', '底本欠「初」字，疑為「初標舉」，體例不一。'),
        ('初正時', '底本作「初正時」，疑為「初正明」，存疑備考。'),
        ('初正明(三)', '底本標「(三)」，其下僅 2 項，子科數不符。'),
        # 2027-01-02 補：X0738 子科數不符／漏標（依實有子科數校顯示，底本原字由此註保留）
        ('三是非(二)', '底本 X0738 標「(二)」，其下實有 3 科，已校顯示為「(三)」。'),
        ('初僧制是非(四)', '底本 X0738 標「(四)」，其下實有 2 科，已校顯示為「(二)」。'),
        ('二云下明上品(二)', '底本 X0738 標「(二)」，其下實有 3 科，已校顯示為「(三)」。'),
        ('二差法正式(二)', '底本 X0738 標「(二)」，其下實有 3 科，已校顯示為「(三)」。'),
        ('初釋第三(三)', '底本 X0738 標「(三)」，其下實有 2 科，已校顯示為「(二)」。'),
        ('三然下勸修(四)', '底本 X0738 標「(四)」，其下實有 2 科，已校顯示為「(二)」。'),
        ('三佛下懺己行相(二)', '底本 X0738 標「(二)」，其下實有 3 科，已校顯示為「(三)」。'),
        ('三四下示乞法(二)', '底本 X0738 標「(二)」，其下實有 3 科，已校顯示為「(三)」。'),
        ('二四下正釋(二)', '底本 X0738 標「(二)」，其下實有 3 科，已校顯示為「(三)」。', 'x256/1/1/1/1/1'),
        ('二謂下正示敬護', '底本 X0738 漏標子科數，其下實有 3 科，已補顯示「(三)」。'),
        ('七大小便法', '底本 X0738 漏標子科數，其下實有 2 科，已補顯示「(二)」。'),
        ('二四下正釋(二)', '底本 X0738 漏標子科數，其下實有 2 科，已補顯示「(二)」。', 'x252/1/1/1/6/1'),
        ('初戒(二)', '底本 X0738 漏標子科數，其下實有 2 科，已補顯示「(二)」。', 'x253/1/1/1/0/1/6/1/1/1/0'),
        # 2027-01-02 補：源自 X0738 底本的疑似訛字／重出
        ('總示所詮所相', '底本 X0738 作「所相」，對照後文「總示所詮行相」，疑為「行相」之訛。'),
        ('初中今經', '底本 X0738 作「今經」，對照鈔文《中阿含經》，疑為「含經」之訛。'),
        ('初明欲法', '底本 X0738 作「初明欲法」，疑為「初明欲緣」，存疑備考。'),
        ('初文章', '底本 X0738 作「初文章」，疑為「初分章」之訛，存疑備考。'),
        ('初結正決根本', '底本 X0738 多一「結」字，對照鈔文作「初正決根本」，存疑備考。'),
        ('二法顯', '底本 X0738 作「二法顯」，對照記文「注中」，疑為「二注顯」之訛。'),
        ('四僧受初緣', '底本 X0738 作「四」，與「二比下尼受初緣」相對，疑為「初僧受初緣」之訛。'),
        ('三非當物', '底本 X0738 作「當」，對照「三非畜物」「二畜生物」，疑為「畜」之訛。'),
        ('四揚界', '底本 X0738 作「揚」，疑為「場界」之訛，存疑備考。'),
        ('初多見', '底本 X0738 作「多」，對照《善見論》，疑為「善見」之訛。'),
        ('四多下人室差別', '底本 X0738 作「人室」，疑為「入室差別」之訛。'),
        ('初翻名義', '「示罪量」下重出二條「初翻名義」，疑衍誤，存疑備考。'),
        ('六堤數長短', '底本 X0738 作「堤」，疑為「隄／提」之訛，存疑備考。'),
        ('初正明登周法', '底本 X0738 作「登周法」，疑為「登廁法」之訛，存疑備考。'),
        ('二善下持髑', '底本 X0738 作「持髑」，疑為「持觸」之訛，存疑備考。'),
        ('初淨杽護巾', '底本 X0738 作「淨杽護巾」，疑有訛字，存疑備考。'),
        ('初委釋盛行', '底本 X0738 作「盛行」，疑為「成行」之訛，存疑備考。'),
        ('初言人戒', '底本 X0738 作「言人戒」，疑有訛字，存疑備考。'),
    ],
    'nicao': [
        ('初示尊𢍉呼召', '底本作「𢍉」（U+22349），弘一大師修治本正作「尊卑呼召」，實為「卑」之訛字，顯示層已正規化為「卑」。'),
        ('四十四食䔉戒', '底本作「䔉」，正作「蒜」，顯示層已正規化。'),
        ('五十五椎胷哭', '底本作「胷」，正作「胸」，顯示層已正規化。'),
        ('初殺戒委明', '底本 X0723 即印作「殺」，但其下 13 科皆論盜戒，疑為「盜」之誤，存疑備考。'),
        ('四單提', '#n23 處底本印作「四單提奪(二)」，疑訛或衍，存疑備考。'),
        ('五迴僧僧', '底本重出「僧」字，疑為「迴僧物」，存疑備考。'),
        ('初通列二部人數', '底本標「(二)」，其下實有 3 項，子科數不符。'),
        ('二隨章別釋(二)', '底本標「(二)」，其下實有 5 項，子科數不符。'),
        ('二略辨二三(二)', '底本標「(二)」，其下實有 3 項，子科數不符。'),
        ('二別列(二)', '底本標「(二)」，其下實有 10 項，子科數不符。'),
        ('二示開緣(二)', '底本標「(二)」，其下實有 4 項，子科數不符。'),
        ('○十三受鉢篇', '科本 X0723 作「受鉢篇」，正文底本 X0724 作「受盋」（盋為鉢之異體字，可用工具列「底本異體字」切換）。'),
        ('○三十雜篇', '科本 X0723 作「雜篇」，正文底本 X0724 篇題作「雜要篇第三十」。'),
        ('初示通別二說(第七)', '底本標「(第二)」，尼鈔正文卷上之下〈十戒篇第七〉作「第七說戒者，通別有二」，依正文校作「(第七)」。'),
    ],
    'yichao': [
        ('七殺父母', '底本 X0746 於「六殺父母」後重出「七殺父母」，十三難應分「殺父」「殺母」，存疑備考。'),
        ('四問獨安自言', '底本作「安」，大妄語段疑為「妄」之訛，存疑備考。'),
        ('初先分遮往', '底本作「往」，疑為「性」之訛，存疑備考。'),
        ('二釋通(二)', '底本標「(二)」，其下實有 3 項，子科數不符。'),
        ('二約義以答(二)', '底本標「(二)」，其下實有 3 項，子科數不符。'),
        ('四妄(二)', '底本標「(二)」，其下實有 3 項，子科數不符。'),
        ('二躡前伸難(二)', '底本標「(二)」，其下實有 3 項，子科數不符。'),
        ('四問下釋疑(二)', '底本標「(二)」，其下實有 3 項，子科數不符。'),
    ],
}

# 底本 X0713/X0727 與 X0714/X0728 互校後確認的顯示校字／誤刻科數（只改顯示，不改底本原字）。
# 以「(書, 樹路徑, 原標題)」精確定位，避免同名科判被誤改；校勘依據分別見 KP_NOTES 與疏記正文。
KP_TITLE_CORRIGES = {
    ('jieshu', 'j02/0/1/3/1/0/1/1/0', '初敘門'): '初敘問',
    ('jieshu', 'j02/0/1/3/1/0/1/2/1', '二就下隨釋(二)'): '二就下隨釋(八)',
    ('jieshu', 'j02/0/1/3/1/0/1/2/1/0/0/1', '二為下刖配(四)'): '二為下別配(四)',
    ('jieshu', 'j02/0/1/3/1/0/1/2/1/0/1/0', '初難三義下具'): '初難三義不具',
    ('jieshu', 'j02/0/1/3/1/0/1/2/1/0/1/1', '二今下用而意以定'): '二今下用兩意以定',
    ('jieshu', 'j02/0/1/3/1/0/1/2/1/3/1/1', '二者下無重犯(二)'): '二餘下無重犯(二)',
    ('jieshu', 'j02/0/1/3/1/0/1/2/1/4/1/2/1/0/2', '三後師依衣有無'): '三後師依文有無',
    ('jieshu', 'j02/0/1/3/1/0/1/2/1/7/1', '二末下隨釋(二)'): '二未下隨釋(二)',
    ('jieshu', 'j02/0/1/4/1/0/1/0/1/1', '二名下正明(二)'): '二有下正明(二)',
    ('yeshu', 'y04/1/1/1/1/0/1/1/1/1/1/0/1/0/0/1/1', '二稱分'): '二稱名',
    ('yeshu', 'y04/1/1/1/1/0/1/1/1/1/1/0/1/0/0/1/3/1/1', '二人示下親問'): '二余下親問',
    ('yeshu', 'y04/2/1/0/1/0/1/1/0/0', '初通示兩位(三)'): '初通示兩位(二)',
    # 2027-01-02 尼鈔 (第X) 節次校字：底本作(第二)，正文作「第七說戒者」
    ('nicao', 'n06/1/1/6/0', '初示通別二說(第二)'): '初示通別二說(第七)',
    ('yeshu', 'y04/3/1/1/1/1/1/0/0/0/1/1', '二善五德(二)'): '二差五德(二)',
    ('yeshu', 'y04/3/1/1/1/1/1/0/2', '三一人正念法'): '三一人心念法',
    # 2027-01-02 業疏 X0727 科名互校／標數補正（只改顯示，底本原字保留）
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/0/1/0/1/1/1/0/5/1/1/1/2/1/0/1/0', '初引被所執'): '初引彼所執',
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/0/1/0/1/1/1/0/5/1/1/1/2/1/1/1/0', '初迷意通標'): '初述意通標',
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/0/1/0/1/1/1/0/6/1/1/1/1/1/0', '初受巳是非(二)'): '初受已是非(二)',
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/0/1/0/1/1/1/0/6/1/1/1/1/1/0/0/0/0/1/0/1/2', '三離上二人相乖失(二)'): '三離等三人相乖失(二)',
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/0/1/0/1/1/1/0/7/1/1/1/0', '初造情治法(二)'): '初違情治法(二)',
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/0/1/0/1/1/1/1/1/0/0', '初約四緣統隨'): '初約四緣統攝',
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/1/1/1/0/1/0/0/1/3/1/1/0/1/1/1/1/1/0', '初間相如可足'): '初問相如可足',
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/1/1/1/0/1/0/0/1/3/1/1/1/1/1/1/1', '二例作非'): '二倒作非',
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/0/1/0/1/1/1/0/0/1/1/1', '二次下後隨義開(三)'): '二次下後隨義開(二)',
    ('yeshu', 'y01/0/1/1/1/0/1/1/1/1/1/1/1/0/1/0/1/1/1/0/2', '○三集僧方法(二)'): '○三集僧方法(三)',
    ('yeshu', 'y02/0/1/1/0/0/1/1/0/1/0/1/2/1/0/2/0', '初引病緣明聞結'): '初引病緣明開結',
    ('yeshu', 'y02/0/1/1/0/0/1/1/0/1/1/1/0/1/0/1/0/1/6/1/1/1/3/1/1/1/1/0', '初不歸名'): '初不牒名',
    ('yeshu', 'y02/0/1/1/0/0/1/1/0/1/1/1/0/1/0/1/0/1/6/1/1/1/3/1/1/1/1/1', '二注下示屈齒'): '二注下示屈曲',
    ('yeshu', 'y02/0/1/1/0/0/1/1/0/1/1/1/0/1/0/1/0/1/6/1/1/1/4/1/1/1/1/0/1/0/1/2', '三第一句'): '三第三句',
    ('yeshu', 'y02/0/1/1/0/0/1/1/0/1/1/1/0/1/0/1/0/1/6/1/1/1/4/1/1/1/1/1/1/1/1/1/0', '初通示網緣'): '初通示綱緣',
    ('yeshu', 'y02/0/1/1/0/0/1/1/0/1/1/1/0/1/0/1/0/1/6/1/1/1/4/1/1/1/1/1/1/3/1/0', '初明網'): '初明綱',
    ('yeshu', 'y02/0/1/1/0/0/1/1/0/1/1/1/0/1/0/1/0/1/6/1/1/1/4/1/1/1/1/1/1/1/1/1/1/2', '二何下配釋(二)'): '三何下配釋(二)',
    ('yeshu', 'y02/0/1/1/0/0/1/1/0/1/1/1/2/1/2/1', '二凡下正釋(二)(如文)'): '二凡下正釋(三)(如文)',
    # 行事鈔 X0738 原刻子科數不符／漏標（依 actual 子科數校作顯示，底本原字仍見校勘註）
    ('xingshichao', 'x019/1/1/1/1/2', '三是非(二)'): '三是非(三)',
    ('xingshichao', 'x028/1/0', '初僧制是非(四)'): '初僧制是非(二)',
    ('xingshichao', 'x033/1/1/1/1/1/1/1/1', '二云下明上品(二)'): '二云下明上品(三)',
    ('xingshichao', 'x050/1/0/1/1/1/1/0/0/1/1/1/1', '二差法正式(二)'): '二差法正式(三)',
    ('xingshichao', 'x087/1/0/1/1/0/1/1/1/0', '初釋第三(三)'): '初釋第三(二)',
    ('xingshichao', 'x215/1/0/1/1/0/2', '三然下勸修(四)'): '三然下勸修(二)',
    ('xingshichao', 'x215/1/0/1/1/1/0/1/0/1/1/1/1/1/0/2', '三佛下懺己行相(二)'): '三佛下懺己行相(三)',
    ('xingshichao', 'x245/1/1/1/1/1/1/1/2/2', '三四下示乞法(二)'): '三四下示乞法(三)',
    ('xingshichao', 'x256/1/1/1/1/1', '二四下正釋(二)'): '二四下正釋(三)',
    ('xingshichao', 'x249/1/1/1/2/1/1/1/1', '二謂下正示敬護'): '二謂下正示敬護(三)',
    ('xingshichao', 'x252/1/1/1/6', '七大小便法'): '七大小便法(二)',
    ('xingshichao', 'x252/1/1/1/6/1', '二四下正釋'): '二四下正釋(二)',
    ('xingshichao', 'x253/1/1/1/0/1/6/1/1/1/0', '初戒'): '初戒(二)',
}
# X0713/X0727 標「○」的略指跨段提要行（非本段科名），正文不另印科名行；
# 其全科判總表連結由 tree_links 退回最近已渲染祖先，避免失效錨點。
KP_OMIT_TITLES = {
    '二後隨相釋○', '二行罵戒至九十佛衣等量戒○',
    '二離衣戒至三十回僧物戒○', '二受日法○',
}


def count(nodes):
    return sum(1 + count(n['c']) for n in nodes)


def strip_tag(t, start, end):
    while True:
        i = t.find(start)
        if i < 0:
            return t
        if end == '</details>':
            depth, j = 0, -1
            for m in re.finditer(r'<details\b|</details>', t[i:]):
                depth += 1 if m.group(0).startswith('<details') else -1
                if depth == 0:
                    j = i + m.start()
                    break
            if j < 0:
                return t
            t = t[:i] + t[j + len(end):]
        else:
            j = t.find(end, i)
            if j < 0:
                return t
            t = t[:i] + t[j + len(end):]


def strip_inline(t):
    """平衡移除含巢狀 span 的 `.kp-inline` 標記。"""
    out, i = [], 0
    while True:
        j = t.find('<span class="kp-inline"', i)
        if j < 0:
            out.append(t[i:])
            break
        out.append(t[i:j])
        depth, k = 0, j
        while k < len(t):
            m = re.search(r'<span\b|</span>', t[k:])
            if not m:
                break
            depth += 1 if m.group(0).startswith('<span') else -1
            k += m.end()
            if depth == 0:
                break
        i = k
    return ''.join(out)


def strip_balanced_div(t, marker):
    """平衡移除含巢狀 div 的區塊。"""
    while True:
        i = t.find(marker)
        if i < 0:
            return t
        depth, j = 0, -1
        for m in re.finditer(r'<div\b|</div>', t[i:]):
            depth += 1 if m.group(0).startswith('<div') else -1
            if depth == 0:
                j = i + m.end()
                break
        if j < 0:
            return t
        t = t[:i] + t[j:]


def strip_local(t):
    """移除前次插入的科判行、段內嵌科、篇頁說明、抽屜工具列與腳本（冪等）。"""
    t = strip_inline(t)
    t = strip_tag(t, KP_BOX, '</details>')
    t = strip_balanced_div(t, '<div class="kp-group"')
    t = strip_balanced_div(t, '<div class="kp-pagebar"')
    t = strip_tag(t, '<div class="kp-drawer-backdrop"', '</div>')
    t = strip_tag(t, '<aside class="kp-drawer"', '</aside>')
    t = strip_tag(t, '<script>\n(function(){\n  var bar=document.getElementById(\'kp-pagebar\');', '</script>\n')
    while True:
        i = t.find(KP_HEAD)
        if i < 0:
            break
        j = t.find('</div>', i)
        if j < 0:
            break
        t = t[:i] + t[j + 6:]
    while True:
        i = t.find(KP_ENTRY)
        if i < 0:
            break
        j = t.find('</p>', i)
        if j < 0:
            break
        t = t[:i] + t[j + 4:]
    return t


XIA_TAG_RE = re.compile(r'^(注?[一-鿿]?下)(?=[一-鿿])')
TAIL_CIRC_RE = re.compile(r'([○〇]+)$')
# 子科數：純中文／阿拉伯數字（含 廿四、卅三 等省寫）
TAIL_CNT_RE = re.compile(
    r'(\((?:[一二三四五六七八九十廿卅\d]+|如文)\)|（(?:[一二三四五六七八九十廿卅\d]+|如文)）)+$')
TAIL_PAREN_RE = re.compile(r'([\(（][^\)）]{1,4}[\)）])$')
# 尼鈔底本對正文「第X者」節次的標註（如「初示通別二說(第二)」），非科名主幹
ORD_REF_RE = re.compile(r'[（(]第([一二三四五六七八九十百]+)[）)]')
# 括號內容是否「純數字」——是者為子科數，否者（僧祇／此律／義云十…）為起字或異文提示。
# 舊版以「末字是否數字」判斷，導致「(義云十)」被誤當子科數而留在科名裡。
PURE_NUM_RE = re.compile(r'^(?:[一二三四五六七八九十廿卅百〇零\d]+|如文)$')


def is_count_paren(content):
    """括號內容是否為「子科數」：純數字且落在合理科數範圍（1–50）。
    「(五百)」「(百一)」等為《五百問》《百一羯磨》出處提示，非子科數，不得當計數剝除。"""
    if not PURE_NUM_RE.match(content):
        return False
    v = cn_num_val(content)
    return v is not None and 1 <= v <= 50


def split_label(t, is_paren_cue=False, expect=None):
    """科名唯一解析器：parse_kp_label（資料）與 node_label_html（顯示）共用同一份切分，
    避免兩套正則分叉。切出 lead(○▲)／num(序號)／title／count(子科數)／ord_ref(經文節次)／
    cue(起字)／ruwen／tail_c。expect＝兄弟序證據給出的預期序號（長序數優先，僅在長切法
    與兄弟序矛盾時改取等值短切，見 fit_ordinal）。"""
    raw = t or ''
    s = raw.strip()
    lead = ''
    while s and s[0] in '○〇▲':
        lead += s[0]
        s = s[1:]
    tail_c = ''
    m = TAIL_CIRC_RE.search(s)
    if m:
        tail_c = m.group(1)
        s = s[:m.start()]
    ord_ref = ''
    m = ORD_REF_RE.search(s)
    if m:
        ord_ref = m.group(1)
        s = (s[:m.start()] + s[m.end():]).strip()
    ruwen = bool(re.search(r'[（(]如文[）)]', s))
    s = re.sub(r'[（(]如文[）)]', '', s).strip()
    count, count_raw, fen = None, '', False
    while True:
        m = TAIL_CNT_RE.search(s)
        if not m:
            break
        nums = re.findall(r'[（(]([^）)]+)[）)]', m.group(0))
        if not nums or not is_count_paren(nums[-1]):
            break
        count_raw = m.group(0) + count_raw
        count = cn_num_val(nums[-1])
        base = s[:m.start()].strip()
        # 「集僧篇第二分(二)」的「分」是「分為二科」的動詞，移除 (二) 後不可黏在篇名後
        # 誤讀成「第二分」；移入子科數徽章顯示「分2科」。仅限含「篇」且以「分」收尾者，
        # 不誤傷「初四分(六)」（四分律）／「二明下處分(三)」（處分）。
        if '篇' in base and base.endswith('分'):
            base = base[:-1].strip()
            fen = True
        s = base
    if '篇' in s and re.search(r'篇第[一二三四五六七八九十]+分$', s):
        s = s[:-1].strip()
        fen = True
    cue, cue_tail = '', False
    if is_paren_cue:
        m = TAIL_PAREN_RE.search(s)
        if m and not is_count_paren(m.group(1)[1:-1]):
            cue, cue_tail = m.group(1)[1:-1].strip(), True
            s = s[:m.start()].strip()
    num = ''
    if s.startswith('十二不定'):
        num, s = '十', s[1:]
    else:
        m = re.match(r'^(' + ORD_KP + r')', s)
        if m and len(s) > m.end():
            v = m.group(1)
            if expect is not None:
                v, s = fit_ordinal(v, s[m.end():], expect)
            else:
                s = s[m.end():]
            num = v
    if is_paren_cue:
        pass
    elif num:
        m = XIA_TAG_RE.match(s)
        if m:
            cue, s = m.group(1), s[m.end():].strip()
    if s.endswith('分分'):
        s = s[:-1]
    return {'lead': lead, 'num': num, 'title': s or raw.strip(), 'count': count,
            'count_raw': count_raw, 'fen': fen, 'cue': cue, 'cue_tail': cue_tail,
            'ord_ref': ord_ref, 'ruwen': ruwen, 'tail_c': tail_c, 'orig': raw}


def fit_ordinal(v, rest, expect):
    """長序數優先；僅當兄弟序證據（expect）顯示長切法不合時，改取等值的短序數前綴。
    如「二十八法」在兄弟序為二時改切「二」＋「十八法」；「二十下…」改切「二」＋「十下…」；
    兄弟序本即連續（九→十→十一）時長切法自帶證據，絕不改切。"""
    if cn_num_val(v) == expect:
        return v, rest
    for k in range(len(v) - 1, 0, -1):
        if cn_num_val(v[:k]) == expect:
            return v[:k], v[k:] + rest
    return v, rest


def _kp_core_title(s):
    """科名配對用核心：去 ○▲、括號子科數／起字提示、起字「X下」與空白。"""
    s = re.sub(r'[（(][^）)]*[）)]', '', s or '')
    s = s.strip('○〇▲ ')
    s = re.sub(r'^[一二三四五六七八九十]+下', '', s)
    return re.sub(r'[○〇▲\s]', '', s)


def derive_root_attachments(roots, rows, path2crumb):
    """根源修復：X0738 單科分塊（tree=[]）的 path=block、depth=0 沒有邏輯父科，
    在正文會淪為無上層路徑的 lv2 孤兒。由科文自動配對其在前面科分中的「尾綴 ○
    預告／懸科」節點，把展開處接回原邏輯父科；不逐案手標，改由科名核心相似度
    與科分先後順序推導，回傳 {aid: (path, depth, crumb)}。
    """
    nodes = []
    for rt in roots:
        def walk(ns, p=''):
            for i, n in enumerate(ns):
                pp = '%s/%d' % (p, i) if p else str(i)
                core = _kp_core_title(n['t'])
                if core:
                    nodes.append({'path': pp, 'core': core,
                                  'tail_o': n['t'].rstrip().endswith('○'),
                                  'block': pp.split('/')[0]})
                walk(n['c'], pp)
        walk(rt['c'], rt['id'])
    block_order = {rt['id']: i for i, rt in enumerate(roots)}
    out = {}
    for r in rows:
        if not (r.get('path') == r.get('block') and int(r.get('depth') or 0) == 0):
            continue
        core = _kp_core_title(r['t'])
        if not core:
            continue
        bidx = block_order.get(r['block'], 999)
        best, best_sc = None, -1
        for nd in nodes:
            nidx = block_order.get(nd['block'], 999)
            if nidx > bidx:
                continue
            c = nd['core']
            dist = bidx - nidx
            if c == core:
                sc = 1000 + (200 if nd['tail_o'] else 0) + min(20, dist)
            else:
                # 容許起字／一字異文（如「二餘下略示餘三大界」↔「二略示餘三大界」、
                # 「八七滅諍法」↔「八七滅諍篇」）：須同首字且核心重疊 ≥65%
                common = len(set(core) & set(c))
                sc = int(100 * common / max(len(core), len(c)))
                if not (c.startswith(core[:1]) and sc >= 65):
                    continue
                if nd['tail_o']:
                    sc += 20
                sc += min(10, dist)
            if sc > best_sc:
                best, best_sc = nd, sc
        if best is not None and best_sc >= 80:
            p = best['path']
            out[r['_aid']] = (p, p.count('/'), path2crumb.get(p, r['t']))
    return out


def apply_display_corriges(book, roots):
    """套用 KP_TITLE_CORRIGES（只改顯示科名／校字，不動樹結構與路徑）。"""
    def rec(ns, path=''):
        for i, n in enumerate(ns):
            p = '%s/%d' % (path, i)
            key = (book, p, n['t'])
            if key in KP_TITLE_CORRIGES:
                n['t'] = KP_TITLE_CORRIGES[key]
            rec(n['c'], p)
    for rt in roots:
        rec(rt['c'], rt['id'])


def resolve_tree_ordinals(roots, is_paren_cue=False):
    """由兄弟序證據解析每個樹節點的預期序號（path → int）。
    科名起首序號本即兄弟序（初、二、三…），故以「前一兄弟序＋1」「後一兄弟序－1」
    為證據：長序數自帶證據、或落在前後兄弟之間者一律保留長切；僅在長切與兄弟序
    矛盾（且短切恰等於預期序）時才改短切（見 fit_ordinal）。"""
    out = {}

    def walk(pairs):
        longs = []
        for p, n in pairs:
            num = split_label(n['t'], is_paren_cue=is_paren_cue)['num'].lstrip('○〇▲')
            longs.append(cn_num_val(num) if num else None)
        res = []
        for i, L in enumerate(longs):
            if L is None:
                res.append(None)
                continue
            prev = res[i - 1] if i > 0 else None
            nxt = longs[i + 1] if i + 1 < len(longs) else None
            keep = ((prev is not None and prev + 1 == L)
                    or (nxt is not None and nxt - 1 == L)
                    or (prev is not None and nxt is not None and prev < L < nxt))
            if keep:
                res.append(L)
            else:
                cand = (prev + 1) if prev is not None else ((nxt - 1) if nxt is not None else None)
                res.append(cand if (cand is not None and cand < L) else L)
        for i, (p, n) in enumerate(pairs):
            if res[i] is not None:
                out[p] = res[i]
            walk([('%s/%d' % (p, k), ch) for k, ch in enumerate(n['c'])])

    walk([(r['id'], r) for r in roots])
    return out


def node_label_html(raw_t, is_paren_cue=False, expect=None, actual_ch=None):
    """結構化渲染科判樹節點標籤（保留 100% 原字、○ 與 data-orig 異體字）：
    <b class="kn">序號</b><em class="kc">X下起字</em>標題<em class="kc">(起字)</em><i class="kq">(二)</i>。
    actual_ch＝樹上實際子科數；與底本所標子科數不符時標記 kp-count-warn（不改底本數字）。"""
    p = split_label(raw_t, is_paren_cue=is_paren_cue, expect=expect)
    parts = []
    if p['lead'] or p['num']:
        parts.append('<b class="kn">%s</b>' % circle(p['lead'] + p['num']))
    if p['cue'] and not p['cue_tail']:
        parts.append('<em class="kc">%s</em>' % esc(p['cue']))
    if p['title']:
        parts.append(circle(p['title']))
    if p['cue'] and p['cue_tail']:
        parts.append('<em class="kc">%s</em>' % circle('(%s)' % p['cue']))
    if p['ord_ref']:
        parts.append('<span class="kp-ord" title="底本標註：對應正文第%s節">(第%s)</span>'
                     % (esc(p['ord_ref']), esc(p['ord_ref'])))
    if p['ruwen']:
        parts.append('<span class="kp-ruwen">如文</span>')
    if p['count_raw']:
        warn = (actual_ch is not None and not p['ruwen'] and actual_ch != p['count'])
        fen = '分' if p.get('fen') else ''
        if warn:
            parts.append('<i class="kq kp-count-warn" title="底本標 %d 科，其下實有 %d 科">%s%s</i>'
                         % (p['count'], actual_ch, fen, esc(p['count_raw'])))
        else:
            parts.append('<i class="kq">%s%s</i>' % (fen, esc(p['count_raw'])))
    if p['tail_c']:
        parts.append(circle(p['tail_c']))
    return ''.join(parts)


def short_pill(t):
    s = (t or '').strip().lstrip('○〇▲').rstrip('○〇').strip()
    s = re.sub(r'[（(](?:[一二三四五六七八九十\d]+|如文)[）)]$', '', s).strip()
    s = re.sub(r'分$', '', s) if len(s) > 4 else s
    return s


def major_vol(vols):
    v = vols[0] if vols else ''
    m = re.match(r'^卷([上中下一二三四])', v)
    if not m:
        return v or '全書'
    c = m.group(1)
    if c in '1234':
        c = '一二三四'[int(c) - 1]
    return '卷' + c


def tree_html(nodes, links, path2aid, cbeta, path='', fallback='', open_depth=3, depth=0,
              path2text=None, is_paren_cue=False, path2ord=None):
    """科判總表階層樹（已還原 ○ 折行的完整邏輯樹）；每條連到「原文｜白話」對應科名行。"""
    if not nodes:
        return ''
    out = ['<ul class="kp-tree kp-lv%d">' % min(depth, 10)]
    for i, n in enumerate(nodes):
        p = '%s/%d' % (path, i)
        has_ch = bool(n['c'])
        d0 = depth + 1
        open_attr = ' open' if (d0 < open_depth and has_ch) else ''
        url = links.get(p) or fallback
        if not url:
            q = p
            while '/' in q:
                q = q.rsplit('/', 1)[0]
                if q in links:
                    url = links[q]
                    break
        aid = path2aid.get(p)
        id_attr = (' id="%s"' % aid) if aid else ''
        cb_attr = (' data-cbeta="%s"' % cbeta[p]) if cbeta.get(p) else ''
        wrap_attr = ' data-wrap="1"' if n.get('wrap') else ''
        crumb = esc((path2text or {}).get(p, ''))
        text = node_label_html(n['t'], is_paren_cue=is_paren_cue,
                               expect=(path2ord or {}).get(p), actual_ch=len(n['c']))
        if n.get('wrap'):
            text = '<span class="kp-wrap" title="原典 ○ 折行續前">↳ 續前</span>' + text
        if has_ch:
            # 父科文字留給展開／收合，右側獨立 ↗ 連結跳往正文對應段
            if url:
                text = ('<span class="kp-t">%s</span>'
                        '<a class="kp-a kp-go" href="%s" title="前往正文對應段" aria-label="前往正文">↗</a>'
                        % (text, url))
            else:
                text = '<span class="kp-t">%s</span>' % text
            out.append('<li class="kp-item has-ch lv%d"%s%s%s data-crumb="%s">'
                       '<details data-depth="%d"%s><summary>%s</summary>%s</details></li>'
                       % (min(d0, 10), id_attr, cb_attr, wrap_attr, crumb, d0, open_attr,
                          text,
                          tree_html(n['c'], links, path2aid, cbeta, p, fallback,
                                    open_depth, d0, path2text, is_paren_cue=is_paren_cue,
                                    path2ord=path2ord)))
        else:
            if url:
                text = '<a class="kp-a" href="%s">%s</a>' % (url, text)
            else:
                text = '<span class="kp-t">%s</span>' % text
            out.append('<li class="kp-item lv%d"%s%s%s data-crumb="%s">%s</li>'
                       % (min(d0, 10), id_attr, cb_attr, wrap_attr, crumb, text))
    out.append('</ul>')
    return ''.join(out)


def block_box(root, links, path2aid, cbeta, first_target, open_first, item_unit,
              open_depth=3, path2text=None, is_leaf_ptr=False, is_paren_cue=False,
              subindex_html='', path2ord=None):
    n = count(root['c'])
    ch_link = ('<a class="kp-ch" href="%s">正文 ↗</a>' % first_target) if first_target else ''
    root_lbl = node_label_html(root['t'], is_paren_cue=is_paren_cue,
                               expect=(path2ord or {}).get(root['id']), actual_ch=len(root['c']))
    if n == 0:
        sc = ('欠科' if '欠科' in root['t']
              else ('原典無子科（正文略提）' if is_leaf_ptr else '單科'))
        return ('<section class="kp-block kp-block-leaf" id="%s">'
                '<div class="kp-sec kp-sec-leaf"><span class="kp-st">%s</span>'
                '<span class="kp-sc">%s</span>%s</div></section>'
                % (esc(root['id']), root_lbl, sc, ch_link))
    sc = '%s %s' % (fmt(n), item_unit)
    open_attr = ' open' if open_first else ''
    return ('<section class="kp-block" id="%s">'
            '<details class="kp-sec" data-depth="0"%s><summary><span class="kp-st">%s</span>'
            '<span class="kp-sc">%s</span>%s</summary>%s%s</details></section>'
            % (esc(root['id']), open_attr, root_lbl,
               sc, ch_link, subindex_html,
               tree_html(root['c'], links, path2aid, cbeta, root['id'], first_target,
                         open_depth, 0, path2text, is_paren_cue=is_paren_cue,
                         path2ord=path2ord)))


def inline_html(rec, back_id=None, is_paren_cue=False, expect=None, actual_ch=None):
    """段內嵌科：插在原文 .o 的精確字元位置，不拆 pair、不增加搜尋索引項。"""
    p = parse_kp_label(rec['t'], is_paren_cue=is_paren_cue, expect=expect)
    target = back_id or rec['_aid']
    num = ('<span class="kp-num">%s</span>' % circle(p['num'])) if p['num'] else ''
    cnt = ''
    if p['count']:
        if actual_ch is not None and not p['ruwen'] and actual_ch != p['count']:
            cnt = ('<span class="kp-count kp-count-warn" title="底本標 %d 科，其下實有 %d 科">%d科'
                   '<i aria-hidden="true">?</i></span>' % (p['count'], actual_ch, p['count']))
        else:
            cnt = '<span class="kp-count">%d科</span>' % p['count']
    ordh = ('<span class="kp-ord" title="底本標註：對應正文第%s節">(第%s)</span>'
            % (esc(p['ord_ref']), esc(p['ord_ref']))) if p.get('ord_ref') else ''
    tip = p['orig'] + (('（%s）' % cue_tip_text(p['cue'])) if p['cue'] else '')
    return ('<span class="kp-inline" id="%s" title="%s">%s'
            '<span class="kp-title">%s</span>%s%s'
            '<button type="button" class="kp-locate" data-aid="%s" data-tn="%s" '
            'title="在側欄科判樹定位" aria-label="定位科判">↗</button></span>'
            % (rec['_aid'], esc(tip), num, circle(p['title']), ordh, cnt, rec['_aid'], target))


OPEN_PUNCT = '《「『〔（〈【'
SENT_END = '。！？\n'
CLOSE_QUOTE = '」』》'
QUOTE_PAIRS = [('《', '》'), ('「', '」'), ('『', '』'), ('〔', '〕'), ('（', '）')]


def in_open_span(plain, idx):
    for op, cl in QUOTE_PAIRS:
        if plain.rfind(op, 0, idx) > plain.rfind(cl, 0, idx):
            return True
    return False


def snap_sentence_start(chars, t, shift):
    """將段內嵌科位置退回最近的句號／段落開頭，不切斷序數、冒號、逗號、分號、引號與書名。"""
    plain = ''.join(ch for _hp, ch in chars)
    while t > shift:
        prev = plain[t - 1]
        if prev in SENT_END and not in_open_span(plain, t):
            break
        if prev in CLOSE_QUOTE and t - 2 >= shift and plain[t - 2] in '。！？' and not in_open_span(plain, t):
            break
        t -= 1
    while t > shift and plain[t - 1] in OPEN_PUNCT:
        t -= 1
    return t


def parse_o_chars(o_html):
    """將原文 HTML 轉為 (inner, base, tail, shift, chars, cnt) 供句首退回與段內插科共用。"""
    i = o_html.find('class="seg-prose"')
    if i >= 0:
        j = o_html.find('>', i) + 1
        k = o_html.find('</div>', j)
        if k < 0:
            return None
        inner, base, tail = o_html[j:k], o_html[:j], o_html[k:]
    else:
        inner, base, tail = o_html, '', ''
    mlab = re.match(r'^【[^】]+】', inner)
    shift = len(mlab.group(0)) if mlab and not inner.startswith('<') else 0
    chars, cnt = [], 0
    for m in re.finditer(r'<[^>]+>|[^<]+', inner):
        if m.group(0).startswith('<'):
            continue
        hpos = m.start()
        for ch in m.group(0):
            chars.append((hpos, ch))
            hpos += 1
        cnt += len(m.group(0))
    return inner, base, tail, shift, chars, cnt


def snapped_is_para_start(o_html, off):
    """判斷原本 off>0 的科判經 snap_sentence_start 退回後，是否落在段首（t == shift）。"""
    parsed = parse_o_chars(o_html)
    if parsed is None:
        return False
    _inner, _base, _tail, shift, chars, cnt = parsed
    t = max(0, min(off + shift, cnt))
    return snap_sentence_start(chars, t, shift) == shift


def insert_inline(o_html, markers):
    """一次插入同段所有 `.kp-inline`，不破壞既有標籤、不逆序、不劈開書名／引號。

    markers: [(off, marker_html), ...]，依科判順序（父→子）傳入。
    兼容兩種原文結構：尼鈔／義鈔 `<div class="seg-prose">…</div>`，
    以及合編行事鈔 `<div class="o">【鈔文】…</div>`（無 seg-prose，且需扣除標籤前綴）。
    """
    parsed = parse_o_chars(o_html)
    if parsed is None:
        return o_html
    inner, base, tail, shift, chars, cnt = parsed
    by_pos = {}
    for off, marker in markers:
        t = max(0, min(off + shift, cnt))
        # 一律退回最近的句號／段落開頭，不切開序數、冒號、逗號、分號、書名或引號
        t = snap_sentence_start(chars, t, shift)
        hp = chars[t][0] if t < len(chars) else len(inner)
        by_pos.setdefault(hp, []).append(marker)
    for hp in sorted(by_pos, reverse=True):
        inner = inner[:hp] + ''.join(by_pos[hp]) + inner[hp:]
    return base + inner + tail


CN_DIGITS = '一二三四五六七八九'
CN_NUM = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7,
          '八': 8, '九': 9, '十': 10}


def cn_num_val(v):
    """中文科號／子科數轉整數；支援 初、十一～十九、二十～九十九、一百、百一。"""
    if v is None:
        return None
    v = str(v).strip()
    if v.isdigit():
        return int(v)
    if v.startswith('第'):
        v = v[1:]
    if v == '初':
        return 1
    if v == '十':
        return 10
    if v.startswith('廿'):
        return 20 + (CN_DIGITS.index(v[1]) + 1 if len(v) > 1 and v[1] in CN_DIGITS else 0)
    if v.startswith('卅'):
        return 30 + (CN_DIGITS.index(v[1]) + 1 if len(v) > 1 and v[1] in CN_DIGITS else 0)
    if v.startswith('一百') or v.startswith('百'):
        rest = v[2:] if v.startswith('一百') else v[1:]
        return 100 + (CN_DIGITS.index(rest[0]) + 1 if rest and rest[0] in CN_DIGITS else 0)
    if '十' in v:
        a, b = v.split('十', 1)
        return ((CN_DIGITS.index(a) + 1) if a else 1) * 10 + \
               ((CN_DIGITS.index(b) + 1) if b else 0)
    return CN_NUM.get(v)


# 由長到短匹配：一百／百一 → 二十～九十九 → 十一～十九 → 初／一～十，
# 避免「二十致敬篇」拆成「二＋十致敬篇」、「九十九呪活命」拆成「九＋十九呪活命」；
# 並以否定前行排除科名以數字起首的實詞（十誦／十住／十輪／十方／十戒／十三僧殘／十五出界／六聚／三下）。
ORD_G2 = r'(?!(?:住|誦|輪|方|戒|聚|僧殘|出界))'
ORD_G1 = r'(?!(?:住|誦|輪|方|戒|三僧殘|五出界))'
ORD_CORE = ('初|一百[〇零]?[一二三四五六七八九]?|百[〇零]?[一二三四五六七八九]|'
            '[二三四五六七八九]十(?:[一二三四五六七八九]' + ORD_G2 + r')?' + ORD_G1 + r'|'
            '十(?:[一二三四五六七八九]' + ORD_G2 + r')?' + ORD_G1 + r'|'
            '[一二三四五六七八九]')
ORD_KP = r'(?:第)?(?:' + ORD_CORE + r')'
ORD_TAG_RE = re.compile(r'^(第?(?:' + ORD_CORE + r'))')


def cue_tip_text(cue):
    if not cue:
        return ''
    return ('起「%s」以下' % cue[:-1]) if cue.endswith('下') else ('正文起首「%s」' % cue.strip('()（）'))


def parse_kp_label(t, is_paren_cue=False, expect=None):
    """科名解析（與 node_label_html 共用 split_label，單一真相來源）。"""
    p = split_label(t, is_paren_cue=is_paren_cue, expect=expect)
    lead = p['lead']
    p['num'] = ('○' if ('○' in lead or '〇' in lead) else '') + p['num']
    return p


def leaf_label(t):
    """排科原串未對上樹節點時，截取最末一段科名（避免多層黏連或借用鄰科標題造成重複）。"""
    s = (t or '').strip()
    parts = list(re.finditer(r'(?:○)?(?:初|[二三四五六七八九十])(?![一二三四五六七八九十下])', s))
    # 只在確定存在前導母科時切割（避免把「二問答」「三標」等短名切掉序號）
    if len(parts) >= 2 and parts[-1].start() > 0:
        prev_ch = s[parts[-1].start() - 1]
        if prev_ch in '二三四五六七八九十○' or parts[-1].start() >= 2:
            tail = s[parts[-1].start():]
            if len(tail) >= 2:
                return tail
    return s


def norm_kp_match(s):
    s = re.sub(r'[○▲]|（[^）]*）|\([^)]*\)|〔[^〕]*〕|．.*', '', s or '')
    s = re.sub(r'^(?:初|[二三四五六七八九十]+)下', '', s)
    return re.sub(r'[^一-鿿]', '', s)


def next_elem_id(base, seen):
    """同一段前渲染多個同源節點時，產生 aid／aid-2／aid-3 …的唯一元素 ID。"""
    if base not in seen:
        return base
    n = 2
    while ('%s-%d' % (base, n)) in seen:
        n += 1
    return '%s-%d' % (base, n)


# 功能性科名（結構過渡科／問答科）：與科判總表 page_script 的判定一致，建置期就標 class，
# 精簡模式才能只靠 CSS 隱藏（不必等 JS 掃描，避免閃動）。判定僅收斂到確定詞，避免誤傷實質科名。
STRUCT_TITLE_RE = re.compile(
    r'^(?:初|二|三|四|五|六|七|八|九|十)*(?:標章|標名|標舉|標示|標列|標分|牒章|結略|結指|結示|結勸|結告|總結|雙結)$')
QA_TITLE_RE = re.compile(
    r'^(?:問|答|問答|敘問|答釋|通問|別答|釋疑|釋難|釋妨)|[問答]$|(?:以難|轉難)$')
QA_EXCL_RE = re.compile(
    r'(?:不應答|對答|問答|答法|無答|出問|問難|問遮|問和|問師|問僧|問年|問乞|問成|問體|問法|問名|問數)')


def head_html(rec, short=None, back_id=None, depth=None, full_path='', struct=False,
              css_lv=None, indent_d=None, elem_id=None, is_paren_cue=False, expect=None,
              actual_ch=None):
    """結構化科判行：序號／科名／N科／側欄定位紐，依深度分級（lv1–lv8）。"""
    raw_lbl = short or rec['t']
    p = parse_kp_label(raw_lbl, is_paren_cue=is_paren_cue, expect=expect)
    lv = max(1, min(css_lv if css_lv is not None else (depth if depth is not None else rec['depth']), 8))
    aid = elem_id or rec['_aid']
    target = back_id or aid
    src = 'X0727 科文（結構母科）' if struct and rec.get('_book') == 'yeshu' else (
        'X0713 科文（結構母科）' if struct and rec.get('_book') == 'jieshu' else (
            'X0727 科文／X0728 原書排科' if rec.get('_book') == 'yeshu' else (
                'X0713 科文／X0714 原書排科' if rec.get('_book') == 'jieshu' else '底本原科判')))
    tip = '%s：%s' % (src, raw_lbl if struct else rec['t'])
    ctip = cue_tip_text(p['cue'])
    if ctip:
        tip += '（%s）' % ctip
    title_attr = (' title="%s"' % esc(tip))
    num_html = ('<span class="kp-num">%s</span>' % circle(p['num'])) if p['num'] else ''
    cue_html = ('<span class="kp-cue">%s</span>' % esc(p['cue'])) if p['cue'] else ''
    cnt_html = ''
    if p.get('fen') and not p['count'] and actual_ch:
        p['count'] = actual_ch
    if p['count']:
        fen = '分' if p.get('fen') else ''
        if actual_ch is not None and not p['ruwen'] and actual_ch != p['count']:
            cnt_html = ('<span class="kp-count kp-count-warn" title="底本標 %d 科，其下實有 %d 科">%s%d科'
                        '<i aria-hidden="true">?</i></span>'
                        % (p['count'], actual_ch, fen, p['count']))
        else:
            cnt_html = ('<span class="kp-count" title="下分 %d 科">%s%d科</span>'
                        % (p['count'], fen, p['count']))
    ruwen_html = '<span class="kp-ruwen">如文</span>' if p['ruwen'] else ''
    ord_html = ('<span class="kp-ord" title="底本標註：對應正文第%s節">(第%s)</span>'
                % (esc(p['ord_ref']), esc(p['ord_ref']))) if p.get('ord_ref') else ''
    cb_attr = (' data-cbeta="%s"' % rec['note']) if rec.get('note') and not struct else ''
    path_attr = (' data-path="%s"' % esc(full_path)) if full_path else ''
    st_cls = ' kp-struct' if struct else ''
    tt = (p['title'] or '').strip()
    role_cls = ''
    if STRUCT_TITLE_RE.match(tt):
        role_cls = ' kp-role-mark'
    elif (actual_ch is None or actual_ch == 0) and QA_TITLE_RE.search(tt) and not QA_EXCL_RE.search(tt):
        role_cls = ' kp-role-qa'
    st_style = (' style="--d:%d"' % max(1, min(indent_d, 8))) if indent_d is not None else ''
    # 頁面已有 h1（篇題）與 h2（篇節）；科判深度 lv1/lv2 對應語意 h3/h4，
    # 讓長篇科判具可導覽的標題層級與既有 id 錨點，而不另增標籤破壞版面／索引。
    return ('<div class="kp-head lv%d%s%s" data-depth="%d" id="%s"%s%s%s%s'
            ' role="heading" aria-level="%d">'
            '%s%s<span class="kp-title">%s</span>%s%s%s'
            '<button type="button" class="kp-locate" data-aid="%s" data-tn="%s" '
            'title="定位科判（側欄樹）" aria-label="定位科判">↗</button>'
            '</div>'
            % (lv, st_cls, role_cls, lv, aid, cb_attr, path_attr, st_style, title_attr,
               min(lv + 2, 6),
               num_html, cue_html, circle(p['title']), ord_html, cnt_html, ruwen_html,
               aid, target))


def tools_html(has_notes=False, has_triangle=False, is_native=False):
    """科判頁專屬工具列：頁內篩選、展開收合、記號／行號／異體字／校勘、複製連結。"""
    anchor_note = ('<li><b>[科NN]</b>：CBETA 排科本原書錨點，可點「CBETA 行號」顯示以便學術核對。</li>'
                   if is_native else
                   '<li><b>頁檔:段落</b>：對應正文分頁與段落錨點（順序編號 <code>kp-*</code>），'
                   '可點「對照錨點」顯示以便核對。</li>')
    return (
        '<div class="kp-tools" role="group" aria-label="科判頁工具">'
        '<label class="kp-filter"><span>篩選科名</span>'
        '<input id="kp-filter" type="search" placeholder="輸入關鍵字，保留母科路徑…" autocomplete="off"></label>'
        '<button type="button" data-kp="depth2">展開至 2 層</button>'
        '<button type="button" data-kp="depth3">展開至 3 層</button>'
        '<button type="button" data-kp="expand">全部展開</button>'
        '<button type="button" data-kp="collapse">全部收合</button>'
        '<button type="button" data-kp="circle" aria-pressed="false">隱藏 ○ 記號</button>'
        '<button type="button" data-kp="cbeta" aria-pressed="false">%s</button>'
        % ('CBETA 行號' if is_native else '對照錨點') +
        '<button type="button" data-kp="variant" aria-pressed="false">底本異體字</button>'
        + ('<button type="button" data-kp="collation" aria-pressed="false">隱藏校勘註</button>' if has_notes else '') +
        '<button type="button" data-kp="copy">複製本頁連結</button>'
        '<span class="kp-count" id="kp-count" aria-live="polite"></span>'
        '</div>'
        '<div class="kp-breadcrumb" id="kp-breadcrumb" aria-live="polite">科判總覽</div>'
        '<details class="kp-guide"><summary>如何閱讀科判</summary><div class="kp-guide-body">'
        '<p>點葉節點科名、母科右側「↗」或「正文 ↗」可直達正文中該科名行與其下方的原文｜白話對照段；'
        '母科標題本身用於展開／收合；正文科名行的「↗」可定位側欄科判樹（Alt+點擊開啟本頁）。'
        '上方路徑列（麵包屑）每一段都可點，直接跳回該層母科；太長時自動省略前段，只保留末幾層。</p>'
        '<p class="kp-legend" aria-label="科名標記圖例">'
        '<b>圖例</b>'
        '<span><i class="kp-num">二</i> 序號（初、二、三…）</span>'
        '<span><i class="kp-cue">光下</i> 起字（所牒正文的起首字）</span>'
        '<span><i class="kp-ord">(第二)</i> 底本標註的節次</span>'
        '<span><i class="kp-count">3科</i> 底下再分幾科</span>'
        '<span><i class="kp-count kp-count-warn">2科<i aria-hidden="true">?</i></i> 底本標數與實有科數不符</span>'
        '<span><i class="kp-ruwen">如文</i> 細目見正文，不另別科</span>'
        '<span><i class="kp-cue">○</i> 原典折行記號／<i class="kp-cue">↳ 續前</i> 折行接回（部分典籍適用）</span>'
        '<span class="kp-legend-struct">淡色＝結構過渡科（標章、結略等）或問答科（問、答、釋疑等），「精簡」模式只留實質科名</span>'
        '</p>'
        '<ul><li><b>(二)、(三)</b>：該科底下再分幾科（因原典科判比正文排科細，相鄰數科可能共用同一正文排科錨點，屬正常現象）。</li>'
        '<li><b>某下</b>：以所牒正文起首字標示科文所屬位置（如「光下」指「光師所撰…」以下）。</li>'
        '<li><b>○</b>：原典紙本折行另起一列的記號；已於建置期還原為完整邏輯樹，'
        '「↳ 續前」標示由折行接回的科目（部分典籍適用），可點「隱藏 ○ 記號」切換原典折行標記顯示。</li>'
        '<li><b>(如文)</b>：細目見正文，不另別科。</li>'
        + anchor_note
        + ('<li><b>▲</b>：原典分卷／大科分界標記（如「▲中卷分」），非科名序號。</li>'
           '<li><b>○十二不定</b>：應讀作「十、二不定」，非「第十二」。</li>' if has_triangle else '') +
        '</ul></div></details>'
    )


def page_script():
    """頁內專屬互動：篩選（保留母科路徑）、展開收合、記號／行號切換、捲動路徑。"""
    return """<script>
(function(){
  var box=document.getElementById('kp-main'); if(!box) return;
  var input=document.getElementById('kp-filter'), cnt=document.getElementById('kp-count');
  var crumb=document.getElementById('kp-breadcrumb');
  var blocks=[].slice.call(box.querySelectorAll('.kp-block'));
  // 功能性科名極淡視覺區分：只讀本節點 .kp-t，排除起字提示 .kc／子科數 .kq，
  // 並收斂到確定結構詞，避免誤傷「結界／結夏／結犯／結罪／竪標／不應答法」等實質科名。
  function selfHeadOf(li){
    return li.querySelector(':scope > details > summary')||li.querySelector(':scope > a.kp-a');
  }
  function titleText(head){
    var t=head&&head.querySelector('.kp-t'); if(!t) return '';
    var s='';
    for(var n=0;n<t.childNodes.length;n++){
      var c=t.childNodes[n];
      if(c.nodeType===1&&(c.classList.contains('kc')||c.classList.contains('kq'))) continue;
      s+=c.textContent||'';
    }
    return s.replace(/[○↗]/g,'').trim();
  }
  var allItems=box.querySelectorAll('.kp-item');
  for(var k=0;k<allItems.length;k++){
    var sh=selfHeadOf(allItems[k]), t=titleText(sh);
    // 把 data-cbeta 複製到標題本身，避免 ::after 落到整棵子樹最底下
    if(sh&&allItems[k].getAttribute('data-cbeta'))
      sh.setAttribute('data-cbeta',allItems[k].getAttribute('data-cbeta'));
    if(/^(?:初|二|三|四|五|六|七|八|九|十)*(?:標章|標名|標舉|標示|標列|標分|牒章|結略|結指|結示|結勸|結告|總結|雙結)$/.test(t))
      allItems[k].classList.add('kp-role-mark');
    else if(!allItems[k].classList.contains('has-ch')&&__QA_RE__.test(t)&&!__QA_EXCL__.test(t))
      allItems[k].classList.add('kp-role-qa');
  }
  var VARMAP=__VARMAP__;
  function normVar(s){ return (s||'').replace(/[__VARCHARS__]/gu,function(c){return VARMAP[c]||c;}); }
  var HASH_RE=/^#(kp-|tn-|chap-|vol-|vtoc-|n\\d+$|x\\d+$|k\\d+$|y\\d+$|j\\d+$)/;
  var chaps=[].slice.call(box.querySelectorAll('details.kp-chap-group'));
  var vols=[].slice.call(box.querySelectorAll('.kp-vol-group'));
  function setDepth(n){
    if(n>=1){
      for(var c=0;c<chaps.length;c++) chaps[c].open=true;
    }
    var ds=box.querySelectorAll('details[data-depth]');
    for(var i=0;i<ds.length;i++) ds[i].open=(Number(ds[i].getAttribute('data-depth'))<n);
  }
  function openTo(id,doScroll){
    var el=document.getElementById(id); if(!el) return;
    if(el.tagName==='DETAILS'){
      el.open=true;
    } else if(el.tagName==='SECTION'){
      var sd=el.querySelector(':scope > details.kp-sec');
      if(sd) sd.open=true;
    }
    var p=el.parentElement;
    while(p&&p!==box){
      if(p.tagName==='DETAILS') p.open=true;
      p=p.parentElement;
    }
    var sec=el.closest('.kp-block'), li=el.closest('.kp-item');
    var cg=el.closest('.kp-chap-group'), vg=el.closest('.kp-vol-group');
    if((li&&li.style.display==='none')||(sec&&sec.style.display==='none')||
       (cg&&cg.style.display==='none')||(vg&&vg.style.display==='none')){
      input.value='';
      applyFilter();
    }
    el.classList.add('kp-hl');
    setTimeout(function(){el.classList.remove('kp-hl');},2600);
    if(doScroll!==false&&el.scrollIntoView){
      // content-visibility:auto 展開後需等兩幀高度穩定再定位；讓位由 --kp-bar-h 控制
      requestAnimationFrame(function(){requestAnimationFrame(function(){
        el.scrollIntoView({block:'start',behavior:'smooth'});
      });});
    }
  }
  if(location.hash&&HASH_RE.test(location.hash)){
    setTimeout(function(){openTo(location.hash.slice(1),false);},60);
  }
  window.addEventListener('hashchange',function(){
    // 捲動由 nav.js::jumpToHash 處理，這裡只負責展開祖先，避免雙重平滑捲動
    if(HASH_RE.test(location.hash)) openTo(location.hash.slice(1),false);
  });
  function applyFilter(){
    var q=normVar((input.value||'').trim().toLowerCase()); var hits=0, chapHits=0;
    function walk(li){
      var head=li.querySelector(':scope > details > summary')||li.querySelector(':scope > a.kp-a');
      var self=!q||(head&&normVar(head.textContent.replace(/[○↗]/g,'')).toLowerCase().indexOf(q)>=0);
      var kids=[].slice.call(li.querySelectorAll(':scope > details > ul > li'));
      var any=false;
      for(var j=0;j<kids.length;j++) if(walk(kids[j])) any=true;
      var hit=self||any;
      li.style.display=hit?'':'none';
      if(q&&any){var d=li.querySelector(':scope > details'); if(d) d.open=true;}
      if(q&&self) hits++;
      return hit;
    }
    for(var i=0;i<blocks.length;i++){
      var ul=blocks[i].querySelector(':scope > details > ul');
      var st=blocks[i].querySelector('.kp-st');
      var rootSelf=!q||(st&&normVar(st.textContent.replace(/○/g,'')).toLowerCase().indexOf(q)>=0);
      if(!ul){
        blocks[i].style.display=rootSelf?'':'none';
        if(q&&rootSelf) hits++;
        continue;
      }
      var items=[].slice.call(ul.children);
      var any=false;
      for(var j=0;j<items.length;j++) if(walk(items[j])) any=true;
      var bHit=!q||rootSelf||any;
      blocks[i].style.display=bHit?'':'none';
      if(q&&bHit){
        if(rootSelf&&!any) hits++;
        var bd=blocks[i].querySelector(':scope > details.kp-sec');
        if(bd&&any) bd.open=true;
      }
      var bsub=blocks[i].querySelector(':scope > details > .kp-subindex');
      if(bsub) bsub.style.display=q?'none':'';
    }
    for(var c=0;c<chaps.length;c++){
      var cbs=chaps[c].querySelectorAll('.kp-block');
      var cAny=false;
      for(var bi2=0;bi2<cbs.length;bi2++) if(cbs[bi2].style.display!=='none'){cAny=true; break;}
      var cTitle=chaps[c].querySelector('.kp-chap-title');
      var cSelf=cTitle&&normVar(cTitle.textContent).toLowerCase().indexOf(q)>=0;
      var showC=!q||cAny||cSelf;
      chaps[c].style.display=showC?'':'none';
      if(q&&showC){chaps[c].open=true; chapHits++;}
      // 命中「篇名」但無科名命中時，展開該篇全部科分，避免出現空白篇章
      if(q&&cSelf&&!cAny){
        for(var bi3=0;bi3<cbs.length;bi3++){
          cbs[bi3].style.display='';
          var bd3=cbs[bi3].querySelector(':scope > details.kp-sec'); if(bd3) bd3.open=true;
          hits+=cbs[bi3].querySelectorAll('.kp-item').length;
        }
      }
      var sub=chaps[c].querySelector('.kp-subindex');
      if(sub) sub.style.display=q?'none':'';
    }
    for(var v=0;v<vols.length;v++){
      var vcs=vols[v].querySelectorAll('.kp-chap-group');
      var vAny=false;
      for(var ci=0;ci<vcs.length;ci++) if(vcs[ci].style.display!=='none'){vAny=true; break;}
      vols[v].style.display=(!q||vAny)?'':'none';
    }
    if(q){
      cnt.textContent=chaps.length?('符合 '+hits.toLocaleString()+' 科（'+chapHits+' 篇）'):('符合 '+hits.toLocaleString()+' 科');
    } else {
      cnt.textContent='';
    }
  }
  input.addEventListener('input',applyFilter);
  box.addEventListener('click',function(e){
    var lnk=e.target.closest('a[href^="#"]');
    if(lnk){
      var h=lnk.getAttribute('href');
      if(HASH_RE.test(h)){
        e.preventDefault(); e.stopPropagation();
        if(history.pushState) history.pushState(null,'',h); else location.hash=h;
        openTo(h.slice(1),true);
      }
    }
    var b=e.target.closest('button[data-kp]'); if(!b) return;
    var act=b.getAttribute('data-kp');
    if(act==='expand'||act==='collapse'){
      var open=(act==='expand');
      for(var c=0;c<chaps.length;c++) chaps[c].open=open;
      var ds=box.querySelectorAll('.kp-block details, .kp-tree details');
      for(var i=0;i<ds.length;i++) ds[i].open=open;
    } else if(act==='depth2'||act==='depth3'){
      setDepth(act==='depth2'?2:3);
    } else if(act==='circle'){
      var on=box.classList.toggle('kp-hide-circle');
      b.setAttribute('aria-pressed',on?'true':'false');
    } else if(act==='cbeta'){
      var on2=box.classList.toggle('kp-view-cbeta');
      b.setAttribute('aria-pressed',on2?'true':'false');
    } else if(act==='variant'){
      var on3=box.classList.toggle('kp-view-origvar');
      var vs=box.querySelectorAll('.kp-var[data-orig]');
      for(var vi=0;vi<vs.length;vi++)
        vs[vi].textContent=on3?vs[vi].getAttribute('data-orig'):vs[vi].getAttribute('data-norm');
      b.setAttribute('aria-pressed',on3?'true':'false');
    } else if(act==='collation'){
      var on4=box.classList.toggle('kp-hide-collation');
      b.setAttribute('aria-pressed',on4?'true':'false');
    } else if(act==='copy'){
      var url=location.href.split('#')[0]+(crumb.getAttribute('data-aid')?'#'+crumb.getAttribute('data-aid'):'');
      var old=b.textContent;
      function fallback(){
        var ta=document.createElement('textarea');
        ta.value=url; ta.style.cssText='position:fixed;opacity:0';
        document.body.appendChild(ta); ta.select();
        try{document.execCommand('copy');b.textContent='已複製 ✓';}
        catch(err){b.textContent='複製失敗，請手動複製';}
        ta.remove();
        setTimeout(function(){b.textContent=old;},1400);
      }
      if(navigator.clipboard&&navigator.clipboard.writeText){
        navigator.clipboard.writeText(url).then(function(){
          b.textContent='已複製 ✓';
          setTimeout(function(){b.textContent=old;},1400);
        },fallback);
      } else fallback();
    }
  });
  // 列印前展開所有 <details>（含閉合者），列印後復原原狀態
  var printState=null;
  window.addEventListener('beforeprint',function(){
    printState=[];
    var ds=box.querySelectorAll('details');
    for(var pi=0;pi<ds.length;pi++){printState.push(ds[pi].open);ds[pi].open=true;}
  });
  window.addEventListener('afterprint',function(){
    if(!printState) return;
    var ds=box.querySelectorAll('details');
    for(var pi=0;pi<ds.length&&pi<printState.length;pi++) ds[pi].open=printState[pi];
    printState=null;
  });
  var ticking=false;
  function renderCrumb(segs){
    // segs: [{id,text}]；太長時保留末 4 段並在前加「… › 」，每段可點直達
    var shown=segs.slice();
    if(shown.length>5) shown=shown.slice(shown.length-5);
    var html='';
    if(shown.length<segs.length) html+='<span class="kp-crumb-sep">… › </span>';
    for(var i=0;i<shown.length;i++){
      var it=shown[i], t=(it.text||'').replace(/</g,'&lt;');
      if(it.id) html+='<a href="#'+it.id+'">'+t+'</a>';
      else html+='<span>'+t+'</span>';
      if(i<shown.length-1) html+='<span class="kp-crumb-sep"> › </span>';
    }
    if(!html) html='<span>科判總覽</span>';
    if(crumb.innerHTML!==html) crumb.innerHTML=html;
    crumb.setAttribute('data-aid',segs.length?(segs[segs.length-1].id||''):'');
  }
  function updateCrumb(){
    var segs=[], bi=-1;
    var barEl=document.querySelector('.topbar');
    var kph=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--kp-bar-h'))||0;
    var y=(barEl?barEl.getBoundingClientRect().height:0)+kph+24;
    for(var i=0;i<blocks.length;i++){
      if(blocks[i].style.display==='none') continue;
      if(blocks[i].getBoundingClientRect().top<=y){
        bi=i;
      }
    }
    if(bi>=0){
      var cg2=blocks[bi].closest('.kp-chap-group');
      if(cg2){
        var ct=cg2.querySelector('.kp-chap-title');
        segs.push({id:cg2.id||'',text:(ct?ct.textContent:'').trim()});
      }
      var st=blocks[bi].querySelector('.kp-st');
      segs.push({id:blocks[bi].id,text:(st?st.textContent:'').trim()});
      var items=blocks[bi].querySelectorAll('.kp-item[id]');
      for(var j=0;j<items.length;j++){
        var r=items[j].getBoundingClientRect();
        if(r.top>y) break;
        if(r.bottom>0&&items[j].offsetParent!==null){
          var trail=[], el=items[j];
          while(el&&el!==blocks[bi]){
            if(el.id||el.getAttribute('data-crumb')) trail.unshift({id:el.id,t:(el.getAttribute('data-crumb')||'').replace(/○/g,'').trim()});
            el=el.parentElement;
          }
          if(trail.length){
            segs=segs.slice(0,2).concat(trail.map(function(x){return {id:x.id,text:x.t};}));
          } else {
            segs=segs.slice(0,2).concat([{id:items[j].id,text:items[j].textContent.replace(/[○↗]/g,'').trim()}]);
          }
        }
      }
    }
    renderCrumb(segs);
    ticking=false;
  }
  window.addEventListener('scroll',function(){
    if(!ticking){ticking=true;requestAnimationFrame(updateCrumb);}
  },{passive:true});
})();
</script>""".replace('__VARMAP__', json.dumps(dict(VARIANTS, **VARIANTS_JS_EXTRA),
                                            ensure_ascii=False)).replace(
    '__VARCHARS__', ''.join(dict(VARIANTS, **VARIANTS_JS_EXTRA).keys())).replace(
    '__QA_RE__', QA_TITLE_RE.pattern).replace('__QA_EXCL__', QA_EXCL_RE.pattern)


def body_tools_html(page_rows, src_id, short_by_aid=None, depth_by_aid=None, drawer_entries=None,
                    is_paren_cue=False):
    """正文頁科判工具列：顯示模式、側欄科判樹抽屜、吸頂科判路徑。"""
    short_by_aid = short_by_aid or {}
    depth_by_aid = depth_by_aid or {}
    items = []
    if drawer_entries is not None:
        for e in drawer_entries:
            p = parse_kp_label(e['label'], is_paren_cue=is_paren_cue, expect=e.get('expect'))
            num = ('<span class="kp-num">%s</span>' % circle(p['num'])) if p['num'] else ''
            cue = ('<span class="kp-cue">%s</span>' % esc(p['cue'])) if p['cue'] else ''
            ordh = ('<span class="kp-ord">(第%s)</span>' % esc(p['ord_ref'])) if p.get('ord_ref') else ''
            cls = ' class="is-struct"' if e.get('struct') else ''
            # data-dl 必須是真實邏輯深度供 buildTree() 重建巢狀樹；--dl 僅供視覺縮排上限
            dl = max(0, int(e.get('dl', 0)))
            items.append('<li id="d-%s" data-aid="%s"%s data-dl="%d" style="--dl:%d"><a href="#%s">%s%s'
                         '<span class="kp-title">%s</span>%s%s</a></li>'
                         % (e['id'], e['id'], cls, dl, min(dl, 8), e['id'],
                            num, cue, circle(p['title']), ordh,
                            ('<span class="kp-count">%d科</span>' % p['count']) if p['count'] else ''))
    else:
        min_d = min((depth_by_aid.get(r['_aid'], r['depth']) for r in page_rows), default=1)
        for r in page_rows:
            lbl = short_by_aid.get(r['_aid']) or leaf_label(r['t'])
            p = parse_kp_label(lbl, is_paren_cue=is_paren_cue, expect=r.get('_ord'))
            d_rel = max(0, depth_by_aid.get(r['_aid'], r['depth']) - min_d)
            num = ('<span class="kp-num">%s</span>' % circle(p['num'])) if p['num'] else ''
            cue = ('<span class="kp-cue">%s</span>' % esc(p['cue'])) if p['cue'] else ''
            ordh = ('<span class="kp-ord">(第%s)</span>' % esc(p['ord_ref'])) if p.get('ord_ref') else ''
            items.append('<li id="d-%s" data-aid="%s" data-dl="%d" style="--dl:%d"><a href="#%s">%s%s'
                         '<span class="kp-title">%s</span>%s%s</a></li>'
                         % (r['_aid'], r['_aid'], d_rel, min(d_rel, 8), r['_aid'], num, cue,
                            circle(p['title']), ordh,
                            ('<span class="kp-count">%d科</span>' % p['count']) if p['count'] else ''))
    ico = ('<svg class="kp-ico" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" '
           'focusable="false"><path d="M2 4h12M2 8h12M2 12h12" stroke="currentColor" '
           'stroke-width="1.6" stroke-linecap="round" fill="none"/></svg>')
    return (
        '<div class="kp-pagebar" id="kp-pagebar" role="region" aria-label="科判工具">'
        '<label>科判 <select id="kp-mode">'
        '<option value="full" selected>完整</option><option value="simple">精簡</option>'
        '<option value="hide">隱藏</option></select></label>'
        '<button type="button" id="kp-drawer-btn" aria-controls="kp-drawer" aria-expanded="false">'
        '科判樹 %s</button>'
        '<a class="kp-total-link" href="kepan.html" target="_blank" rel="noopener">全書科判總表 ↗</a>'
        '<button type="button" id="kp-copy-link" title="複製目前科判段落的直達連結">複製科判連結</button>'
        '<nav class="kp-crumb" id="kp-crumb" aria-label="目前科判路徑">科判路徑</nav>'
        '</div>'
        '<div class="kp-drawer-backdrop" id="kp-drawer-backdrop" hidden></div>'
        '<aside class="kp-drawer" id="kp-drawer" role="dialog" aria-modal="true" '
        'aria-label="本頁科判樹" hidden>'
        '<div class="kp-drawer-head"><b>本頁科判樹</b>'
        '<a href="kepan.html" target="_blank" rel="noopener">全書科判總表 ↗</a>'
        '<button type="button" id="kp-drawer-close" aria-label="關閉科判樹">✕</button></div>'
        '<div class="kp-drawer-nav"><button type="button" id="kp-prev">上一科</button>'
        '<button type="button" id="kp-next">下一科</button>'
        '<button type="button" id="kp-expand-all" aria-pressed="false">全部展開</button></div>'
        '<ul class="kp-drawer-list">%s</ul></aside>'
        % (ico, ''.join(items)))


def body_page_script():
    """正文頁互動：顯示模式（head 預先標記免閃動）、可點路徑、巢狀可摺疊抽屜、
    scroll-spy 同步、統一跳轉、Esc／背景關閉、複製科判連結。"""
    return """<script>
(function(){
  var bar=document.getElementById('kp-pagebar'); if(!bar) return;
  var root=document.documentElement;
  var mode=document.getElementById('kp-mode'), drawer=document.getElementById('kp-drawer');
  var backdrop=document.getElementById('kp-drawer-backdrop');
  var dbtn=document.getElementById('kp-drawer-btn');
  var crumb=document.getElementById('kp-crumb');
  var heads=[].slice.call(document.querySelectorAll('.kp-head'));
  var curIdx=0, lastAid='';
  var MODES=['full','simple','hide'];
  function setMode(m){
    for(var i=0;i<MODES.length;i++){
      document.body.classList.remove('kp-mode-'+MODES[i]);
      root.classList.remove('kp-mode-'+MODES[i]);
    }
    document.body.classList.add('kp-mode-'+m);
    root.classList.add('kp-mode-'+m);
  }
  function applyMode(){
    var v=MODES.indexOf(mode.value)>=0?mode.value:'full';
    setMode(v);
    try{localStorage.setItem('kp_mode',v);}catch(e){}
    updateCrumb();
  }
  try{var m0=localStorage.getItem('kp_mode'); if(m0&&MODES.indexOf(m0)>=0) mode.value=m0;}catch(e){}
  setMode(mode.value); mode.addEventListener('change',applyMode);

  /* ── 抽屜：把扁平清單（data-dl）重建成可摺疊巢狀樹 ── */
  var list=drawer.querySelector('.kp-drawer-list');
  (function buildTree(){
    var items=[].slice.call(list.querySelectorAll(':scope > li'));
    if(!items.length) return;
    var stack=[];
    for(var i=0;i<items.length;i++){
      var li=items[i], dl=parseInt(li.getAttribute('data-dl')||'0',10);
      while(stack.length&&stack[stack.length-1].dl>=dl) stack.pop();
      if(stack.length){
        var par=stack[stack.length-1];
        var sub=par.li.querySelector(':scope > ul.kp-sub');
        if(!sub){sub=document.createElement('ul');sub.className='kp-sub';sub.hidden=true;par.li.appendChild(sub);}
        sub.appendChild(li);
        par.li.classList.add('has-ch');
      } else {
        list.appendChild(li);
      }
      stack.push({dl:dl,li:li});
    }
    var pars=list.querySelectorAll('li.has-ch');
    for(var k=0;k<pars.length;k++){
      var b=document.createElement('button');
      b.type='button'; b.className='kp-tw'; b.setAttribute('aria-expanded','false');
      b.setAttribute('aria-label','展開子科'); b.textContent='▸';
      pars[k].insertBefore(b,pars[k].firstChild);
    }
  })();
  /* 由建好的巢狀抽屜樹建立 aid → 真實祖先鏈，供麵包屑使用（不再靠同組 .kp-head 猜父子） */
  var ancestorMap={};
  (function buildAncestors(){
    var lis=list.querySelectorAll('li[data-aid]');
    for(var i=0;i<lis.length;i++){
      var li=lis[i], chain=[], p=li.parentElement;
      while(p&&p!==list){
        if(p.tagName==='LI'&&p.getAttribute('data-aid')){
          var a=p.querySelector(':scope > a'), t=a?a.querySelector('.kp-title'):null;
          chain.unshift({id:p.getAttribute('data-aid'),label:t?t.textContent.trim():''});
        }
        p=p.parentElement;
      }
      ancestorMap[li.getAttribute('data-aid')]=chain;
    }
  })();
  function expandLi(li){
    var p=li;
    while(p&&p!==list){
      if(p.tagName==='LI'&&p.classList.contains('has-ch')){
        var sub=p.querySelector(':scope > ul.kp-sub');
        if(sub) sub.hidden=false;
        var tw=p.querySelector(':scope > .kp-tw');
        if(tw){tw.setAttribute('aria-expanded','true');tw.textContent='▾';}
      }
      p=p.parentElement;
    }
  }
  function markOn(aid){
    var items=list.querySelectorAll('li');
    for(var i=0;i<items.length;i++){
      var on=items[i].getAttribute('data-aid')===aid;
      items[i].classList.toggle('on',on);
      if(on) expandLi(items[i]);
    }
  }
  function openDrawer(id){
    drawer.hidden=false; if(backdrop) backdrop.hidden=false;
    dbtn.setAttribute('aria-expanded','true');
    if(id){markOn(id); var li=document.getElementById('d-'+id);
      if(li&&li.scrollIntoView) li.scrollIntoView({block:'center'});}
    var cl=document.getElementById('kp-drawer-close');
    if(cl&&cl.focus) cl.focus();
  }
  function closeDrawer(){
    if(drawer.hidden) return;
    drawer.hidden=true; if(backdrop) backdrop.hidden=true;
    dbtn.setAttribute('aria-expanded','false');
    if(dbtn&&dbtn.focus) dbtn.focus();
  }
  dbtn.addEventListener('click',function(){openDrawer(heads[curIdx]?heads[curIdx].id:'');});
  document.getElementById('kp-drawer-close').addEventListener('click',closeDrawer);
  if(backdrop) backdrop.addEventListener('click',closeDrawer);
  document.addEventListener('keydown',function(e){
    if((e.key==='Escape'||e.keyCode===27)&&!drawer.hidden) closeDrawer();
  });
  drawer.addEventListener('click',function(e){
    var tw=e.target.closest('.kp-tw');
    if(tw){
      var li=tw.parentElement, sub=li.querySelector(':scope > ul.kp-sub');
      if(sub){var open=sub.hidden; sub.hidden=!open;
        tw.setAttribute('aria-expanded',open?'true':'false'); tw.textContent=open?'▾':'▸';}
      return;
    }
    var a=e.target.closest('.kp-drawer-list a'); if(!a) return;
    var href=a.getAttribute('href')||'';
    if(href.charAt(0)!=='#'||href.length<2) return;
    e.preventDefault();
    var id=href.slice(1);
    if(history.pushState) history.pushState(null,'',href); else location.hash=href;
    jumpTo(id);
    if(window.innerWidth<900) closeDrawer();
  });
  document.getElementById('kp-expand-all').addEventListener('click',function(){
    var b=this, all=b.getAttribute('aria-pressed')!=='true';
    var subs=list.querySelectorAll('ul.kp-sub'); for(var i=0;i<subs.length;i++) subs[i].hidden=!all;
    var tws=list.querySelectorAll('.kp-tw');
    for(var j=0;j<tws.length;j++){tws[j].setAttribute('aria-expanded',all?'true':'false');tws[j].textContent=all?'▾':'▸';}
    b.setAttribute('aria-pressed',all?'true':'false');
    b.textContent=all?'全部收合':'全部展開';
  });
  function jumpTo(id){
    var h=document.getElementById(id); if(!h) return;
    h.classList.add('kp-hl'); setTimeout(function(){h.classList.remove('kp-hl');},2400);
    if(h.scrollIntoView) h.scrollIntoView({block:'center',behavior:'smooth'});
  }
  document.addEventListener('click',function(e){
    var b=e.target.closest('.kp-locate'); if(!b) return;
    var aid=b.getAttribute('data-aid')||b.getAttribute('data-tn');
    var tn=b.getAttribute('data-tn')||aid;
    if(e.altKey){window.open('kepan.html#'+tn,'_blank');return;}
    openDrawer(aid);
    jumpTo(aid);
  });
  /* ── 可點路徑（目前科判的祖先鏈）── */
  function headTitle(h){
    var t=h.querySelector('.kp-title'); return t?t.textContent.trim():'';
  }
  function headNum(h){
    var n=h.querySelector('.kp-num'); return n?n.textContent.replace(/[○〇▲\\s]/g,''):'';
  }
  function renderCrumb(trail){
    // trail: [{id,label}]；太長時保留末 3 段並在前加「…」
    var shown=trail.slice();
    if(shown.length>4) shown=shown.slice(shown.length-4);
    var html='';
    if(shown.length<trail.length) html+='<span class="kp-crumb-sep">… › </span>';
    for(var i=0;i<shown.length;i++){
      var it=shown[i];
      var label=(i===shown.length-1)?(it.num?it.num+' ':'')+it.label:it.label;
      html+=it.id
        ? '<a href="#'+it.id+'" data-aid="'+it.id+'">'+label.replace(/</g,'&lt;')+'</a>'
        : '<span>'+label.replace(/</g,'&lt;')+'</span>';
      if(i<shown.length-1) html+='<span class="kp-crumb-sep"> › </span>';
    }
    if(crumb.innerHTML!==html) crumb.innerHTML=html;
    crumb.setAttribute('data-aid',shown.length?shown[shown.length-1].id:'');
  }
  crumb.addEventListener('click',function(e){
    var show=e.target.closest('.kp-crumb-show');
    if(show){mode.value='simple'; applyMode(); return;}
    var a=e.target.closest('a[href^="#"]');
    if(a){
      e.preventDefault();
      var id=a.getAttribute('href').slice(1);
      if(history.pushState) history.pushState(null,'',a.getAttribute('href'));
      jumpTo(id);
    }
  });
  function updateCrumb(){
    if(mode.value==='hide'||document.body.classList.contains('kp-mode-hide')){
      var hh='<span class="kp-crumb-hint">科判已隱藏</span><button type="button" class="kp-crumb-show">顯示精簡</button>';
      if(crumb.innerHTML!==hh) crumb.innerHTML=hh;
      return;
    }
    if(!heads.length) return;
    var tb=document.querySelector('.topbar');
    var kph=parseFloat(getComputedStyle(root).getPropertyValue('--kp-bar-h'))||0;
    var y=(tb?tb.getBoundingClientRect().height:0)+kph+24, found=-1;
    for(var i=0;i<heads.length;i++){
      if(heads[i].offsetParent===null) continue;
      var r=heads[i].getBoundingClientRect();
      if(r.top<=y) found=i; else if(found>=0) break;
    }
    if(found<0){
      for(var k=0;k<heads.length;k++){ if(heads[k].offsetParent!==null){ found=k; break; } }
      if(found<0) return;
    }
    curIdx=found;
    var cur=heads[found], trail=[];
    var chain=ancestorMap[cur.id];
    if(chain&&chain.length){
      trail=chain.slice();
    } else {
      // 未在抽屜樹中的補充路徑：依 .kp-head 的 data-path 逐段還原祖先並配回可點 id
      var dp=(cur.getAttribute('data-path')||'').split(' › '), acc=[];
      for(var s=0;s<dp.length;s++){
        if(!dp[s]) continue;
        acc.push(dp[s]);
        var pref=acc.join(' › '), hid='';
        for(var h=0;h<heads.length;h++){
          if((heads[h].getAttribute('data-path')||'')===pref){hid=heads[h].id;break;}
        }
        trail.push({id:hid,label:dp[s],num:''});
      }
    }
    trail.push({id:cur.id,label:headTitle(cur),num:headNum(cur)});
    renderCrumb(trail);
    lastAid=cur.id;
    if(!drawer.hidden) markOn(cur.id);
  }
  var ticking=false;
  window.addEventListener('scroll',function(){
    if(!ticking){ticking=true;requestAnimationFrame(function(){ticking=false;updateCrumb();});}
  },{passive:true});
  window.addEventListener('hashchange',function(){
    if(location.hash&&location.hash.length>1){
      var id=location.hash.slice(1);
      var h=document.getElementById(id);
      if(h&&h.classList.contains('kp-head')) jumpTo(id);
    }
  });
  document.getElementById('kp-copy-link').addEventListener('click',function(){
    var b=this, old='複製科判連結';
    var aid=crumb.getAttribute('data-aid')||lastAid;
    var url=location.href.split('#')[0]+(aid?'#'+aid:'');
    function ok(){b.textContent='已複製 ✓'; setTimeout(function(){b.textContent=old;},1400);}
    function fallback(){
      var ta=document.createElement('textarea');
      ta.value=url; ta.style.cssText='position:fixed;opacity:0';
      document.body.appendChild(ta); ta.select();
      try{document.execCommand('copy');ok();}catch(err){b.textContent='複製失敗';setTimeout(function(){b.textContent=old;},1400);}
      ta.remove();
    }
    if(navigator.clipboard&&navigator.clipboard.writeText){
      navigator.clipboard.writeText(url).then(ok,fallback);
    } else fallback();
  });
  updateCrumb();
  function step(d){
    var n=curIdx+d;
    while(n>=0&&n<heads.length&&heads[n].offsetParent===null) n+=d;
    if(n<0||n>=heads.length) return;
    jumpTo(heads[n].id);
  }
  document.getElementById('kp-prev').addEventListener('click',function(){step(-1);});
  document.getElementById('kp-next').addEventListener('click',function(){step(1);});
})();
</script>"""

PAIR_ID_RE = re.compile(r'<div class="pair[^"]*" id="([^"]+)"')


def normalize_row_ord(ydir, rows, cache=None):
    """以穩定 pair id 重算 ord。

    三鈔的 align 存的是「頁面第幾個 pair」（ord）＋該 pair 的 id。頁面之後若重新切段
    （併段／拆段，常見於套用回覆），後面的 pair 索引會整體漂移，舊 ord 就會指向別的段落，
    科判便插錯位置（開章前偏移、插進母科枚舉句）。pair id（u<key>／u<key>-n／uGAP…）
    不隨切段變動，才是真正的錨點：載入時一律以 id 重算 ord，並回報對不到的 id。
    回傳 (改動列數, 對不到 id 的 _aid 清單)。
    """
    cache = {} if cache is None else cache
    drift, missing = 0, []
    for r in rows:
        stem, rid = r.get('stem'), r.get('id')
        if not stem or not rid:
            continue
        ids = cache.get(stem)
        if ids is None:
            p = os.path.join(ydir, stem + '.html')
            ids = PAIR_ID_RE.findall(read(p)) if os.path.exists(p) else []
            cache[stem] = ids
        if rid in ids:
            i = ids.index(rid)
            if i != r['ord']:
                r['ord'] = i
                drift += 1
        else:
            missing.append(r.get('_aid') or rid)
    return drift, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    ap.add_argument('--fix-ord', action='store_true',
                    help='只把 align 的 ord 依 pair id 校正後寫回（不重建頁面）')
    a = ap.parse_args()
    book = a.book
    cfg = BOOKS[book]
    ydir = os.path.join(DOCS, cfg.get('dir', book))
    nav_out = cfg.get('dir', book)
    d = json.load(io.open(os.path.join(B, '定稿', book + '_kepan.json'), encoding='utf-8'))
    # CBETA 校注錨點對照（attach_kepan_notes.py 由原典 HTML 抽出的 [A#] Definition 與定位）
    # 替換舊版只留末卷的 A<n> 定義，保留非 A 開頭的本地校勘註（如 0745001）。
    np = os.path.join(B, '定稿', book + '_kepan_notes.json')
    if os.path.exists(np):
        nj = json.load(io.open(np, encoding='utf-8'))
        d['notes'] = {k: v for k, v in d.get('notes', {}).items()
                      if not re.match(r'^A\d+(?:-\d+)?$', k)}
        d['notes'].update(nj['notes'])
        by_id = {rt['id']: rt for rt in d['roots']}
        for label, path in nj['paths'].items():
            parts = path.split('/')
            rt = by_id.get(parts[0])
            if not rt:
                continue
            nd = rt
            for idx_p in parts[1:]:
                if not nd.get('c') or int(idx_p) >= len(nd['c']):
                    nd = None
                    break
                nd = nd['c'][int(idx_p)]
            if nd is not None:
                prev = nd.get('note')
                if prev and prev != label:
                    nd['note'] = ([prev, label] if isinstance(prev, str)
                                  else list(prev) + [label])
                else:
                    nd['note'] = label
    rows = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_align.json'), encoding='utf-8'))
    if a.fix_ord:
        import datetime
        import shutil
        n_drift, miss = normalize_row_ord(ydir, rows)
        print('%s：依 pair id 校正 ord %d 列；對不到 id %d 列%s'
              % (book, n_drift, len(miss), ('（%s）' % ', '.join(miss[:6])) if miss else ''))
        if not n_drift:
            return
        ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        bak = os.path.join(B, '科判ord校正備份_%s_%s' % (book, ts))
        os.makedirs(bak, exist_ok=True)
        apath = os.path.join(B, '定稿', book + '_kepan_align.json')
        shutil.copy2(apath, os.path.join(bak, book + '_kepan_align.json'))
        with io.open(apath, 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(rows, ensure_ascii=False, indent=1) + '\n')
        print('已寫回 %s（備份 %s）' % (os.path.relpath(apath, B), os.path.relpath(bak, B)))
        return
    trows = (json.load(io.open(os.path.join(B, '定稿', book + '_kepan_tree_align.json'),
                               encoding='utf-8')) if cfg.get('native') else None)
    if not cfg.get('native'):
        # 頁面重切段會讓 ord 漂移，一律以穩定 pair id 重算（見 normalize_row_ord）
        _drift, _miss = normalize_row_ord(ydir, rows)
        if _drift:
            print('  [ord] %s 依 pair id 校正 %d 列' % (book, _drift))
        if _miss:
            print('  [ord] %s %d 列對位 id 不在頁面：%s'
                  % (book, len(_miss), ', '.join(_miss[:6])), file=sys.stderr)
    src, st = d['source'], d['stats']
    roots = d['roots']
    # 載入層套用互校確定的顯示校字／誤刻科數（結構與路徑不變，只改 n['t'] 顯示文字）
    apply_display_corriges(book, roots)
    path2ord = resolve_tree_ordinals(roots, is_paren_cue=(book == 'nicao'))
    path2cnt = {}

    def _idx_cnt(ns, path=''):
        for i, nd in enumerate(ns):
            p = '%s/%d' % (path, i)
            path2cnt[p] = len(nd['c'])
            _idx_cnt(nd['c'], p)

    for rt in roots:
        path2cnt[rt['id']] = len(rt['c'])
        _idx_cnt(rt['c'], rt['id'])
    nav = json.load(io.open(os.path.join(DOCS, 'nav.json'), encoding='utf-8'))

    # 建立 path → 科名（供 Sticky Breadcrumb、正文 data-path 與校勘註定位）
    path2raw, path2text, path2crumb = {}, {}, {}
    def idx_text(ns, path='', trail=()):
        for i, n in enumerate(ns):
            p = '%s/%d' % (path, i)
            short_t = norm_var_text(re.sub(r'\([^)]*\)', '', n['t']).strip('○〇▲ ')[:40])
            if short_t.endswith('分分'):
                short_t = short_t[:-1]
            path2raw[p] = n['t']
            path2text[p] = short_t
            cur_trail = trail + (short_t,)
            path2crumb[p] = ' › '.join(cur_trail[-4:])
            idx_text(n['c'], p, cur_trail)
    for r in roots:
        rt = norm_var_text(r['t'].strip('○〇▲ ')[:40])
        if rt.endswith('分分'):
            rt = rt[:-1]
        path2raw[r['id']] = r['t']
        path2text[r['id']] = rt
        path2crumb[r['id']] = rt
        idx_text(r['c'], r['id'], (rt,))

    # 原生排科書（業疏／戒疏）：科判樹取 X0727／X0713 的 <ul> 層級，
    # 正文落點取 X0728／X0714 的 [科NN] 錨點，由 tree_align 單調對齊。
    tree_links, tree_path2aid, tree_cbeta, aid2tn, short_by_aid = {}, {}, {}, {}, {}
    depth_by_aid, crumb_by_aid, aid_score = {}, {}, {}
    if trows:
        for i, tr in enumerate(trows):
            tid = 'tn-%d' % i
            tree_path2aid[tr['path']] = tid
            aid = tr['_aid']
            if aid:
                tree_links[tr['path']] = '%s.html#%s' % (tr['stem'], aid)
                tree_cbeta[tr['path']] = tr['note']
                # 多個樹科共用同一原書合併排科錨點（如「二別明傳授二初敘古本二初列示三本三初覺明本」）時，
                # 一律取最深層的精確對位節點，LCA 展開才能完整顯示全部父子層級（絕不可取最淺母科丟掉子孫）。
                sc = (1 if tr.get('exact') else 0, tr['path'].count('/'))
                if aid not in aid_score or sc >= aid_score[aid]:
                    aid_score[aid] = sc
                    aid2tn[aid] = tid
                    short_by_aid[aid] = tr['tree_t']
                    depth_by_aid[aid] = tr['path'].count('/')
                    if tr['path'] in path2crumb:
                        crumb_by_aid[aid] = path2crumb[tr['path']]
        # 結構守門：防止扁平 X0714/X0728 誤覆寫 X0713/X0727 嵌套樹造成整卷錨點塌陷
        missing_paths = []
        def verify_paths(ns, path=''):
            for idx_n, nd in enumerate(ns):
                p = '%s/%d' % (path, idx_n)
                if p not in tree_path2aid:
                    missing_paths.append(p)
                verify_paths(nd['c'], p)
        for root in roots:
            verify_paths(root['c'], root['id'])
        tree_n = sum(count(r['c']) for r in roots)
        if missing_paths or tree_n != len(trows):
            raise SystemExit(
                '%s 科判樹與 tree_align 不一致：樹節點 %d、tree_align %d、缺路徑 %d（例：%s）；'
                '請檢查 定稿/%s_kepan.json 是否為 %s 嵌套樹'
                % (book, tree_n, len(trows), len(missing_paths),
                   ','.join(missing_paths[:5]), book, src['id']))
        # 未在 tree_align 直接對上的排科落點：僅供側欄定位（aid2tn）取最近樹節點，
        # 絕不借用鄰科標題覆寫 short_by_aid（避免正文出現重複假科名），改用自身最末科名。
        block_tree = {}
        for i, tr in enumerate(trows):
            block_tree.setdefault(tr['block'], []).append(
                (tr['stem'], tr['ord'], 'tn-%d' % i, tr['path']))
        for lst in block_tree.values():
            lst.sort(key=lambda x: (x[0], x[1]))
        for r in rows:
            if r['_aid'] not in short_by_aid:
                short_by_aid[r['_aid']] = leaf_label(r['t'])
            if r['_aid'] in aid2tn:
                continue
            lst = block_tree.get(r['block'], [])
            if not lst:
                continue
            best = min(lst, key=lambda x: (10000 if x[0] != r['stem'] else 0)
                       + abs(x[1] - r['ord']))
            dist = (10000 if best[0] != r['stem'] else 0) + abs(best[1] - r['ord'])
            if dist <= 5:
                aid2tn[r['_aid']] = best[2]
                depth_by_aid.setdefault(r['_aid'], best[3].count('/') + 1)
                p_par = best[3].rsplit('/', 1)[0]
                if p_par in path2crumb:
                    crumb_by_aid.setdefault(r['_aid'], path2crumb[p_par] + ' › ' + leaf_label(r['t']))
            else:
                aid2tn[r['_aid']] = r['block']
    else:
        for r in rows:
            depth_by_aid[r['_aid']] = r['depth']
            if r['path'] in path2crumb:
                crumb_by_aid[r['_aid']] = path2crumb[r['path']]
            # 0 子科葉根在 kepan.html 的 ID 為 block（如 x011），非 kp-book-root-x011
            if r['path'] == r['block']:
                aid2tn[r['_aid']] = r['block']

    # 排印→邏輯父科自動還原（根治單科分塊的 lv2 孤兒，取代逐案手標）
    root_attach = derive_root_attachments(roots, rows, path2crumb) if book == 'xingshichao' else {}
    for r in rows:
        att = root_attach.get(r['_aid'])
        if att:
            att_path, att_depth, att_crumb = att
            r['path'], r['depth'] = att_path, att_depth
            depth_by_aid[r['_aid']] = att_depth
            crumb_by_aid[r['_aid']] = att_crumb
            aid2tn[r['_aid']] = att_path
    if root_attach:
        print('  [root] %s 自動接回邏輯父科 %d 個單科分塊' % (book, len(root_attach)))

    idx = strip_local(read(os.path.join(ydir, 'index.html')))
    i0 = idx.find(MAIN_OPEN)
    i1 = idx.find(MAIN_CLOSE, i0)

    # 每條科判 → 白話對照正文直達 URL；每篇／每科分的第一個錨點
    links, first_anchor, first_target, by_page = {}, {}, {}, {}
    path2aid, cbeta = {}, {}
    for r in rows:
        r['_book'] = book
        url = '%s.html#%s' % (r['stem'], r['_aid'])
        links[r['path']] = url
        path2aid.setdefault(r['path'], r['_aid'])
        if r.get('note'):
            cbeta[r['path']] = r['note']
        first_target.setdefault(r['block'], url)
        if r['stem'] not in first_anchor:
            first_anchor[r['stem']] = r['_aid']
        by_page.setdefault(r['stem'], {}).setdefault(r['ord'], []).append(r)
    # 無子項的科分（單科／○續科）優先走明確的母科存根指標（如尼鈔 n24–n27 → n20 存根）
    for bid, target_path in (cfg.get('block_pointers') or {}).items():
        if target_path in links:
            first_target[bid] = links[target_path]
    # 無子項的科分（0 科目）本身不佔對位列，補上相鄰科分的首個正文錨點，避免空項無連結
    rows_by_block = {}
    for r in rows:
        rows_by_block.setdefault(r['block'], []).append(r)
    order = [r['id'] for r in roots]
    for k, rid in enumerate(order):
        if first_target.get(rid):
            continue
        for j in range(k + 1, len(order)):
            rs = rows_by_block.get(order[j])
            if rs:
                first_target[rid] = '%s.html#%s' % (rs[0]['stem'], rs[0]['_aid'])
                break
        if not first_target.get(rid):
            for j in range(k - 1, -1, -1):
                rs = rows_by_block.get(order[j])
                if rs:
                    first_target[rid] = '%s.html#%s' % (rs[-1]['stem'], rs[-1]['_aid'])
                    break
    # 總目指針 → 各篇首個內嵌科名（或指定科分首個錨點）
    for path, target in cfg['pointers']:
        if target in first_target:
            links[path] = first_target[target]
        elif target in first_anchor:
            links[path] = '%s.html#%s' % (target, first_anchor[target])
    # 非排科書：母科若無直屬對位列（如尼鈔 n00 的二本文／初序分／二正宗／初勸學篇），
    # 由底而上承接首個已有連結的子孫科，避免全部退回卷首第一科。
    if not trows:
        def fill_parent_links(ns, path=''):
            first_u = ''
            for idx_n, nd in enumerate(ns):
                p = '%s/%d' % (path, idx_n)
                child_u = fill_parent_links(nd['c'], p)
                if p not in links and child_u:
                    links[p] = child_u
                if not first_u and links.get(p):
                    first_u = links[p]
            return first_u
        for root in roots:
            fill_parent_links(root['c'], root['id'])

    # 義鈔 X0746 科文卷首的「科分」清單（尾綴 ○，如 二起戒差別○、三十三難○）是目錄列，
    # 不是正文落點（鈔文沒有這串字）：不嵌正文，連結改指同名科分（k03…）首個錨點；
    # 否則 15 列會全擠在同一段句內，成為句中的雜訊標籤。
    kp_outline_alias = {}
    if book == 'yichao':
        def _outline_norm(s):
            s = re.sub(r'^[○〇▲\s]+', '', s or '')
            s = re.sub(r'[○\s]+$', '', s)
            return re.sub(r'\([^)]*\)', '', s).strip()
        root_url_by_norm = {}
        for rt in roots:
            u = links.get(rt['id']) or first_target.get(rt['id'])
            if u and _outline_norm(rt['t']):
                root_url_by_norm.setdefault(_outline_norm(rt['t']), u)
        for r in rows:
            if not r['t'].rstrip().endswith('○'):
                continue
            u = root_url_by_norm.get(_outline_norm(r['t']))
            if not u:
                continue
            links[r['path']] = u
            if '#' in u:
                kp_outline_alias[r['_aid']] = u.split('#', 1)[1]

    # 建立原生排科書 LCA 祖先展開所需索引（X0727／X0713 樹結構）
    tree_children, tree_node_t, tree_trow = {}, {}, {}
    primary_path_by_aid = {}
    paths_by_aid = {}
    path_eid = {}
    if trows:
        def idx_children(ns, path=''):
            for i, n in enumerate(ns):
                p = '%s/%d' % (path, i)
                tree_node_t[p] = n['t']
                tree_children[p] = ['%s/%d' % (p, k) for k in range(len(n['c']))]
                idx_children(n['c'], p)
        for root in roots:
            tree_node_t[root['id']] = root['t']
            tree_children[root['id']] = ['%s/%d' % (root['id'], k) for k in range(len(root['c']))]
            idx_children(root['c'], root['id'])
        prim_score = {}
        for i, tr in enumerate(trows):
            tr_copy = dict(tr)
            tr_copy['_tid'] = 'tn-%d' % i
            tree_trow[tr['path']] = tr_copy
            aid = tr.get('_aid')
            if aid:
                # 同一排科錨點常承載多層連寫的多個樹節點（X0714/X0728 一個 [科NN] 串含父＋初＋二…）；
                # trows 為樹前序，append 順序即父子順序，正文渲染須全部輸出，絕不可只留 winner。
                paths_by_aid.setdefault(aid, []).append(tr['path'])
                sc = (1 if tr.get('exact') else 0, tr['path'].count('/'))
                if aid not in prim_score or sc >= prim_score[aid]:
                    prim_score[aid] = sc
                    primary_path_by_aid[aid] = tr['path']

    def anc_chain(p):
        """由卷根之下到 p 的完整祖先路徑清單（不含卷根 y01/j01）。"""
        parts = p.split('/')
        return ['/'.join(parts[:k]) for k in range(2, len(parts) + 1)]

    def page_start_idx(cur_anc, stem):
        """跨分支/篇首起點：避免帶入卷一『大科分』等無關外層，同時完整保留『○…篇』『○二對首法』等本篇母科。"""
        k_stem = next((idx_a for idx_a, a in enumerate(cur_anc)
                       if tree_trow.get(a, {}).get('stem') == stem), None)
        if k_stem is None:
            return max(0, len(cur_anc) - 2)
        if k_stem > 0:
            par_t = tree_node_t.get(cur_anc[k_stem - 1], '')
            if ('篇第' in par_t or par_t.lstrip().startswith('○')) and '依位別釋' not in par_t and '正宗分' not in par_t:
                return k_stem - 1
        return k_stem

    # 1) 逐科插入對照正文（原生排科書採 X0727/X0713 LCA diff 展開全部新開啟上層母科；
    #    三鈔書於每頁首次進入新科分 root 時補上 1 列 kp-struct 科分母科橫幅，避免「初標名」無標題）
    root_title_by_id = {rt['id']: rt['t'] for rt in roots}
    total_ins = 0
    aid_alias = {}
    for stem, groups in sorted(by_page.items()):
        p = os.path.join(ydir, stem + '.html')
        t = strip_local(read(p))
        i0 = t.find(MAIN_OPEN)
        i1 = t.find(MAIN_CLOSE, i0)
        main = t[i0 + len(MAIN_OPEN):i1]
        chunks = main.split('<div class="pair')
        new = [chunks[0]]
        last_head_key, last_head_aid = None, None
        prev_anc, branch_base = [], 0
        seen_elem_ids = set()
        seen_blocks = set()
        rendered_paths = set()  # 本頁已渲染的樹路徑（含 LCA 結構母科），避免同母科重複展開
        root_banner_before = {}
        drawer_entries = [] if trows else None
        for j, c in enumerate(chunks[1:]):
            rs = groups.get(j, [])
            if book == 'xingshichao':
                # X0738 原書尾綴 ○ 為「預告／懸科」重複節點，真正展開在後面獨立科分；
                # 不嵌入正文（否則劈開鈔記、往後頁傾倒），URL 別名指回前一科維持總表有效。
                body_rs = [r for r in rs if not r['t'].rstrip().endswith('○')]
                for r in rs:
                    if r not in body_rs and last_head_aid:
                        aid_alias[r['_aid']] = last_head_aid
                rs = body_rs
            if kp_outline_alias:
                kept_rs = []
                for r in rs:
                    tgt = kp_outline_alias.get(r['_aid'])
                    if tgt:
                        aid_alias[r['_aid']] = tgt
                    else:
                        kept_rs.append(r)
                rs = kept_rs
            mo_o = (re.search(r'(<div class="o[^"]*">)(.*?)(</div><div class="t">)', c, re.S)
                    if rs else None)
            head_rows, inl_rows = [], []
            for r in rs:
                if not r.get('off'):
                    head_rows.append(r)
                elif mo_o and snapped_is_para_start(mo_o.group(2), r['off']):
                    # 退回句首後已落在段首的科判，提升為段前 .kp-head（受精簡／隱藏模式控管，不黏貼在首句頭上）
                    head_rows.append(r)
                else:
                    inl_rows.append(r)
            head_parts = []
            for r in head_rows:
                if trows:
                    # 同一排科錨點（X0714/X0728 一個 [科NN] 串）常承載 X0713/X0727 樹的多個
                    # 節點（父＋初＋二…）：依樹前序全部渲染，絕不可只留 winner 漏掉「初」子科。
                    cur_ps = paths_by_aid.get(r['_aid'])
                    if not cur_ps and prev_anc:
                        # 未直接對上的排科列：嘗試對齊目前祖先層內的同名子科
                        target_norm = norm_kp_match(leaf_label(r['t']))
                        if len(target_norm) >= 2:
                            for par in reversed(prev_anc[-3:]):
                                matched_ch = next(
                                    (ch for ch in tree_children.get(par, ())
                                     if norm_kp_match(tree_node_t.get(ch, '')) == target_norm),
                                    None)
                                if matched_ch:
                                    cur_ps = [matched_ch]
                                    break
                    if cur_ps:
                        rendered_any = False
                        for cur_p in cur_ps:
                            if tree_node_t.get(cur_p, '') in KP_OMIT_TITLES:
                                continue  # 略指跨段提要行，非本段科名
                            cur_anc = anc_chain(cur_p)
                            lca = 0
                            while lca < len(prev_anc) and lca < len(cur_anc) and prev_anc[lca] == cur_anc[lca]:
                                lca += 1
                            if lca == 0:
                                start_idx = page_start_idx(cur_anc, stem)
                                branch_base = start_idx
                            else:
                                start_idx = lca
                            # 先展開所有新開啟的上層結構母科（確保 ○一/初 緣(四)/二本文 等父層完整出現）
                            for idx_a in range(start_idx, len(cur_anc) - 1):
                                ap = cur_anc[idx_a]
                                if ap in rendered_paths:
                                    continue  # 本頁已渲染（含先前以正文科名行出現者），不再重複展開
                                at = tree_node_t.get(ap, '')
                                tr_a = tree_trow.get(ap, {})
                                tid_a = tr_a.get('_tid', ap.replace('/', '-'))
                                sid = next_elem_id('s-' + tid_a, seen_elem_ids)
                                seen_elem_ids.add(sid)
                                rendered_paths.add(ap)
                                path_eid.setdefault(ap, (stem, sid))
                                rel_d = max(1, (idx_a - branch_base) + 1)
                                head_parts.append(head_html(
                                    r, at, tid_a, css_lv=rel_d, indent_d=rel_d,
                                    full_path=path2crumb.get(ap, ''), struct=True, elem_id=sid,
                                    is_paren_cue=(book == 'nicao'), expect=path2ord.get(ap),
                                    actual_ch=path2cnt.get(ap)))
                                drawer_entries.append({'id': sid, 'label': at, 'dl': rel_d - 1,
                                                       'struct': True, 'expect': path2ord.get(ap)})
                            rel_d = max(1, (len(cur_anc) - 1 - branch_base) + 1)
                            lbl = tree_node_t.get(cur_p, short_by_aid.get(r['_aid']) or leaf_label(r['t']))
                            tid_cur = tree_trow.get(cur_p, {}).get('_tid', aid2tn.get(r['_aid'], r['_aid']))
                            key = (lbl, tid_cur)
                            prev_anc = cur_anc
                            rendered_paths.add(cur_p)
                            if key == last_head_key:
                                continue  # 與上一行完全重複的節點不重複渲染
                            last_head_key = key
                            last_head_aid = r['_aid']
                            eid = next_elem_id(r['_aid'], seen_elem_ids)
                            seen_elem_ids.add(eid)
                            path_eid.setdefault(cur_p, (stem, eid))
                            head_parts.append(head_html(
                                r, lbl, tid_cur, css_lv=rel_d, indent_d=rel_d,
                                full_path=path2crumb.get(cur_p, ''), elem_id=eid,
                                is_paren_cue=(book == 'nicao'), expect=path2ord.get(cur_p),
                                actual_ch=path2cnt.get(cur_p)))
                            drawer_entries.append({'id': eid, 'label': lbl, 'dl': rel_d - 1,
                                                   'struct': False, 'expect': path2ord.get(cur_p)})
                            rendered_any = True
                        if not rendered_any:
                            # 整個錨點的節點都與上一行重複：URL 別名指到上一行，保持錨點有效
                            aid_alias[r['_aid']] = last_head_aid
                    else:
                        # 單一主幹：X0728/X0714 排科列只作定位錨點，沒有 X0727/X0713 樹節點
                        # 對應時不另印原生科名（舊版會在此另起一條，與前一錨點的樹科形成重複＋錯位）。
                        if last_head_aid:
                            aid_alias[r['_aid']] = last_head_aid
                else:
                    rid = r['block']
                    if (rid not in seen_blocks and rid in root_title_by_id
                            and r['_aid'] not in root_attach):
                        seen_blocks.add(rid)
                        rendered_paths.add(rid)
                        if r['path'] != rid:
                            sid = 's-' + rid
                            if sid in seen_elem_ids:
                                n_dup = 2
                                while ('%s-%d' % (sid, n_dup)) in seen_elem_ids:
                                    n_dup += 1
                                sid = '%s-%d' % (sid, n_dup)
                            seen_elem_ids.add(sid)
                            head_parts.append(head_html(
                                r, root_title_by_id[rid], rid, css_lv=1, indent_d=1,
                                full_path=path2crumb.get(rid, ''), struct=True, elem_id=sid,
                                is_paren_cue=(book == 'nicao'), expect=path2ord.get(rid),
                                actual_ch=path2cnt.get(rid)))
                            root_banner_before[r['_aid']] = (sid, root_title_by_id[rid])
                    if trows and r['_aid'] not in paths_by_aid:
                        # 同上：行中排科錨點若無樹節點，只作定位，不另印原生科名
                        if last_head_aid:
                            aid_alias[r['_aid']] = last_head_aid
                        continue
                    key = (short_by_aid.get(r['_aid']) or r['t'], aid2tn.get(r['_aid']))
                    if key == last_head_key:
                        aid_alias[r['_aid']] = last_head_aid
                        continue
                    last_head_key = key
                    last_head_aid = r['_aid']
                    rel_d = min(max(2, (depth_by_aid.get(r['_aid'], r['depth']) or 1) + 1), 8)
                    head_parts.append(head_html(
                        r, short_by_aid.get(r['_aid']), aid2tn.get(r['_aid']),
                        css_lv=rel_d, indent_d=rel_d,
                        full_path=crumb_by_aid.get(r['_aid'], ''),
                        is_paren_cue=(book == 'nicao'), expect=path2ord.get(r['path']),
                        actual_ch=path2cnt.get(r['path'])))
            heads = ''.join(head_parts)
            inlines, seen_in = [], {}
            for r in inl_rows:
                key = (r['off'], r['t'], aid2tn.get(r['_aid']))
                if key in seen_in:
                    aid_alias[r['_aid']] = seen_in[key]
                    continue
                seen_in[key] = r['_aid']
                inlines.append(r)
            total_ins += len(rs)
            if inlines and mo_o:
                # 同段全部一次插入：同位置依科判順序合併，避免反覆前插造成逆序
                markers = [(r['off'], inline_html(r, aid2tn.get(r['_aid']),
                                                  is_paren_cue=(book == 'nicao'),
                                                  expect=path2ord.get(r['path']),
                                                  actual_ch=path2cnt.get(r['path'])))
                           for r in inlines]
                o_html = insert_inline(mo_o.group(2), markers)
                c = c[:mo_o.start(2)] + o_html + c[mo_o.end(2):]
            if heads:
                # 緊貼對應段落輸出，不可跨段累積延後至下個無科段落（曾導致 16 條堆疊於後段）
                new.append('<div class="kp-group" role="region" aria-label="科判階層">%s</div>'
                           % heads)
            new.append('<div class="pair' + c)
        # 展示層歸位：若科判群組緊接在連續【羯磨文】之後（而無【疏文】間隔），
        # 上移至該段【羯磨文】之前，形成「科判 → 【羯磨文】 → 【疏文】 → 【記文】」
        for i in range(1, len(new)):
            if new[i].startswith('<div class="kp-group"'):
                j = i
                while j > 1 and new[j-1].startswith('<div class="pair'):
                    if '【羯磨文】' in new[j-1][:400] and '【疏文】' not in new[j-1][:400]:
                        new[j-1], new[j] = new[j], new[j-1]
                        j -= 1
                    else:
                        break
        main = ''.join(new)
        k = main.find('<h2 class="sec"')
        k2 = main.find('</h2>', k) + 5
        if cfg.get('native'):
            note = ('%s科名依%s標示於對應疏文之前；'
                    '<a href="kepan.html">查看科判總表 →</a></p>'
                    % (KP_ENTRY, esc(cfg['source'])))
        else:
            note = ('%s科名依%s逐科對位嵌入正文；'
                    '<a href="kepan.html">查看科判總表 →</a></p>'
                    % (KP_ENTRY, esc(cfg['source'])))
        main = main[:k2] + note + main[k2:]
        page_rows = sorted((r for g in groups.values() for r in g if r['_aid'] not in aid_alias),
                           key=lambda x: (x['ord'], x.get('off', 0)))
        if not trows and root_banner_before:
            de = []
            for pr in page_rows:
                rb = root_banner_before.get(pr['_aid'])
                if rb:
                    de.append({'id': rb[0], 'label': rb[1], 'dl': 0, 'struct': True,
                               'expect': path2ord.get(pr['block'])})
                # 側欄直接沿用正文 head_html() 所用的原始科名 pr['t']；
                # 不可再跑 leaf_label()（它會把括號內子科數／起字當成新科號，
                # 把「二依篇釋(二)」切成「二)」、「初標鈔題(四分)」切成「四分)」）
                lbl = short_by_aid.get(pr['_aid']) or pr['t']
                d_rel = max(1, (depth_by_aid.get(pr['_aid'], pr['depth']) or 1))
                de.append({'id': pr['_aid'], 'label': lbl, 'dl': d_rel, 'struct': False,
                           'expect': path2ord.get(pr['path'])})
            drawer_entries = de
        main += body_tools_html(page_rows, src['id'], short_by_aid, depth_by_aid, drawer_entries,
                                is_paren_cue=(book == 'nicao'))
        out_html = t[:i0 + len(MAIN_OPEN)] + main + t[i1:]
        out_html = out_html.replace('</body>', body_page_script() + '\n</body>')
        write(p, out_html)

    # 套用去重別名，確保所有 URL 與錨點都指向實際存在於正文 HTML 的 ID
    def canon_aid(aid):
        seen = set()
        while aid in aid_alias and aid not in seen:
            seen.add(aid)
            aid = aid_alias[aid]
        return aid

    def canon_url(u):
        if u and '#' in u:
            base, frag = u.split('#', 1)
            return '%s#%s' % (base, canon_aid(frag))
        return u

    if aid_alias:
        links = {k: canon_url(v) for k, v in links.items()}
        tree_links = {k: canon_url(v) for k, v in tree_links.items()}
        first_target = {k: canon_url(v) for k, v in first_target.items()}
        first_anchor = {k: canon_aid(v) for k, v in first_anchor.items()}

    # 2) 全科判總表頁（統一「卷 → 篇 → 科分 → 科樹」導覽，消除重複清單與扁平雜亂）
    # 同一錨點多節點時，樹節點連結改指該節點實際渲染的元素 ID（aid／aid-2／s-tn-x…），
    # 讓「初五戒不同」等共用錨點的子科也能直達自己的科名行。
    # 僅在元素確實渲染在該節點所屬頁時才覆寫；跨頁（對齊偏差遺留）時保留原錨點連結，避免失效目標。
    if trows and path_eid:
        for tr in trows:
            if not tr.get('_aid'):
                continue
            pe = path_eid.get(tr['path'])
            if pe and pe[0] == tr['stem']:
                tree_links[tr['path']] = '%s.html#%s' % (tr['stem'], pe[1])
                continue
            # 略指存目等未渲染節點：退回最近已渲染祖先（同頁），避免失效錨點
            ap = tr['path']
            while '/' in ap:
                ap = ap.rsplit('/', 1)[0]
                pa = path_eid.get(ap)
                if pa and pa[0] == tr['stem']:
                    tree_links[tr['path']] = '%s.html#%s' % (tr['stem'], pa[1])
                    break
    use_links = tree_links if trows else links
    use_ids = tree_path2aid if trows else path2aid
    use_cbeta = dict(tree_cbeta if trows else cbeta)
    if book == 'jieshu':  # X0714 跨 X39／X40 兩冊，錨點標示冊號便於學術引用
        # X0713 卷三（X39）末段與卷四（X40）開頭同落在 X0714 p005；卷界在 j03 的第 4 個
        # 科分块（j03/3「○十二汙家擯謗戒」，原典 note 由 0898k01 重置為 0001k01）。
        stem_of_path = {tr['path']: tr['stem'] for tr in (trows or [])}
        def _jieshu_vol(p):
            if p.startswith('j03/'):
                try:
                    if int(p.split('/')[1]) >= 3:
                        return 'X40'
                except ValueError:
                    pass
            return 'X39' if stem_of_path.get(p, '') <= 'p005' else 'X40'
        for p, v in list(use_cbeta.items()):
            if v:
                use_cbeta[p] = _jieshu_vol(p) + '·' + v
    elif not trows:
        for r in rows:
            if r.get('id') and r['path'] not in use_cbeta:
                use_cbeta[r['path']] = '%s:%s' % (r['stem'], r['id'])
    pvm = json.load(io.open(os.path.join(DOCS, 'pian_volume_map.json'), encoding='utf-8')).get(nav_out, [])
    chap_skip = cfg.get('chap_skip') or set()
    chap_tree_aid, chap_body_aid, chap_tree_by_root = {}, {}, {}
    if trows:
        for tr in trows:
            if tr.get('stem'):
                aid = use_ids.get(tr['path']) or ''
                chap_tree_aid.setdefault(tr['stem'], aid)
                rid0 = tr['path'].split('/')[0]
                chap_tree_by_root.setdefault((rid0, tr['stem']), aid)
    for r in rows:
        if r['block'] in chap_skip:
            continue
        if not trows:
            chap_tree_aid.setdefault(r['stem'], use_ids.get(r['path']) or path2aid.get(r['path']) or '')
        chap_body_aid.setdefault(r['stem'], canon_aid(r['_aid']))

    bptrs = cfg.get('block_pointers') or {}
    is_paren_cue = (book == 'nicao')

    def chap_label_html(e):
        lab = circle(e['label'])
        if book == 'nicao' and e['stem'] == 'p031':
            lab += '（科作「雜篇」）'
        return lab

    if trows:
        # 原生排科書（戒疏／業疏）：4 卷面板，內嵌各卷所屬篇目（樹狀跳轉＋正文 ↗）
        chaps_by_vol = {}
        for e in pvm:
            mv = major_vol(e.get('vols') or [])
            chaps_by_vol.setdefault(mv, []).append(e)
        vol_tabs, vol_cards, tree_blocks = [], [], []
        vol_n_by_root = {r['id']: '卷' + '一二三四'[int(r['id'][1:]) - 1] for r in roots}
        for vi, root in enumerate(roots, 1):
            rid = root['id']
            vn = vol_n_by_root.get(rid, root['t'])
            n_sub = count(root['c'])
            n_anc = len(rows_by_block.get(rid, ()))
            vol_chaps = chaps_by_vol.get(vn, [])
            vol_tabs.append('<a href="#%s"><b>%s</b><span>%s 科 · %d 篇</span></a>'
                            % (esc(rid), esc(vn), fmt(n_sub), len(vol_chaps)))
            chips, c_cards = [], []
            for e in vol_chaps:
                st0 = e['stem']
                tid = chap_tree_by_root.get((rid, st0)) or chap_tree_aid.get(st0, '')
                tu = ('#%s' % tid) if tid else ('#%s' % rid)
                baid = chap_body_aid.get(st0) or first_anchor.get(st0, '')
                bu = ('%s.html#%s' % (st0, baid)) if baid else (st0 + '.html')
                lab_h = chap_label_html(e)
                chips.append('<a href="%s">%s</a>' % (tu, lab_h))
                c_cards.append(
                    '<li><a href="%s">%s</a><span class="kp-tm">%s</span>'
                    '<a class="kp-ch" href="%s">正文 ↗</a></li>'
                    % (tu, lab_h, esc(st0), bu))
            vol_cards.append(
                '<div class="kp-vol-card" id="vtoc-%d">'
                '<div class="kp-vol-card-h"><a class="kp-vol-title" href="#%s">%s</a>'
                '<span class="kp-vol-meta">%s %s · %s 排科 · %d 分頁</span>'
                '<a class="kp-ch" href="#%s">看本卷科樹 ↓</a></div>'
                '<ul class="kp-toc">%s</ul></div>'
                % (vi, esc(rid), esc(vn), fmt(n_sub), cfg['item_unit'], fmt(n_anc),
                   len(vol_chaps), esc(rid), ''.join(c_cards)))
            sub_h = ('<div class="kp-subindex"><span class="kp-sub-lbl">本卷篇目：</span>%s</div>'
                     % ''.join(chips)) if chips else ''
            tree_blocks.append(block_box(
                root, use_links, use_ids, use_cbeta,
                first_target.get(rid, links.get(rid + '/0', '')),
                rid in ('j01', 'y01'), cfg['item_unit'],
                open_depth=3, path2text=path2text, is_paren_cue=False, subindex_html=sub_h,
                path2ord=path2ord))
        toc_section = (
            '<div class="kp-vol-tabs" aria-label="卷別跳轉">%s</div>'
            '<div class="kp-vol-grid">%s</div>'
            % (''.join(vol_tabs), ''.join(vol_cards)))
        blocks = ''.join(tree_blocks)
    else:
        # 非原生排科書（行事鈔／尼鈔／義鈔）：依「大卷 → 篇 → 科分 → 科樹」完全分層歸類
        # 每個 root 皆精準歸屬唯一篇（pNNN）；若為卷首存根則跟隨其首個正文錨點。
        stem_of_root = {}
        for root in roots:
            rid = root['id']
            if rid in rows_by_block:
                st0 = rows_by_block[rid][0]['stem']
            elif rid in bptrs and bptrs[rid] in links:
                st0 = links[bptrs[rid]].split('.html')[0]
            elif first_target.get(rid):
                st0 = first_target[rid].split('.html')[0]
            else:
                st0 = pvm[0]['stem'] if pvm else 'p001'
            stem_of_root[rid] = st0
        roots_by_stem = {}
        for root in roots:
            roots_by_stem.setdefault(stem_of_root[root['id']], []).append(root)

        vol_order = []
        chaps_by_vol = {}
        for e in pvm:
            mv = major_vol(e.get('vols') or [])
            if mv not in chaps_by_vol:
                vol_order.append(mv)
                chaps_by_vol[mv] = []
            chaps_by_vol[mv].append(e)

        vol_tabs, vol_tocs, vol_trees = [], [], []
        pu = cfg.get('page_unit', '篇')
        for vi, vn in enumerate(vol_order, 1):
            v_chaps = chaps_by_vol[vn]
            v_roots = sum(len(roots_by_stem.get(e['stem'], ())) for e in v_chaps)
            v_items = sum(count(r['c']) for e in v_chaps for r in roots_by_stem.get(e['stem'], ()))
            vol_tabs.append('<a href="#vol-%d"><b>%s</b><span>%d %s · %s 科</span></a>'
                            % (vi, esc(vn), len(v_chaps), pu, fmt(v_items)))
            toc_lis = []
            chap_htmls = []
            for e in v_chaps:
                st0 = e['stem']
                croots = roots_by_stem.get(st0, [])
                sub_v = '、'.join(e.get('vols') or [])
                sv_tag = ('<span class="kp-cv">%s</span>' % esc(sub_v)) if (sub_v and sub_v != vn) else ''
                c_items = sum(count(r['c']) for r in croots)
                baid = chap_body_aid.get(st0) or first_anchor.get(st0, '')
                bu = ('%s.html#%s' % (st0, baid)) if baid else (st0 + '.html')
                lab_h = chap_label_html(e)
                if croots:
                    target_u = '#chap-%s' % st0
                    meta = ('%d %s · %s %s' % (len(croots), cfg['unit'], fmt(c_items), cfg['item_unit'])
                            if len(croots) > 1 else
                            ('%s %s' % (fmt(c_items), cfg['item_unit']) if c_items else '單科'))
                else:
                    tid = (cfg.get('chap_first_override') or {}).get(st0) or chap_tree_aid.get(st0, '')
                    target_u = ('#%s' % tid) if tid else '#kp-tree'
                    meta = '見卷首科分'
                toc_lis.append(
                    '<li><a href="%s">%s</a>'
                    '<span class="kp-tm">%s%s</span>'
                    '<a class="kp-ch" href="%s">正文 ↗</a></li>'
                    % (target_u, lab_h, meta, (' · ' + esc(sub_v) if (sub_v and sub_v != vn) else ''), bu))
                if not croots:
                    continue
                # 篇內超過 2 個科分（如行事鈔隨戒釋相 44/59 條、尼鈔隨戒 8 科）加精簡索引 pill
                pills = ''
                if len(croots) >= 3:
                    pills = ('<div class="kp-subindex"><span class="kp-sub-lbl">本篇 %d %s：</span>%s</div>'
                             % (len(croots), cfg['unit'],
                                ''.join('<a href="#%s">%s</a>' % (esc(r['id']), esc(short_pill(r['t'])))
                                        for r in croots)))
                # 篇內只有 1–2 個科分時預設展開其根節點，點開該篇即可 1 次閱讀；多科分章節保持收合方便瀏覽清單
                auto_open_root = len(croots) <= 2
                inner_blocks = ''.join(
                    block_box(r, use_links, use_ids, use_cbeta,
                              first_target.get(r['id'], links.get(r['id'] + '/0', '')),
                              auto_open_root or (r['id'] in ('k01', 'k02', 'n00', 'x001')),
                              cfg['item_unit'], open_depth=3, path2text=path2text,
                              is_leaf_ptr=(r['id'] in bptrs), is_paren_cue=is_paren_cue,
                              path2ord=path2ord)
                    for r in croots)
                chap_open = ' open' if st0 == 'p001' else ''
                c_meta = ('%d %s · %s %s' % (len(croots), cfg['unit'], fmt(c_items), cfg['item_unit'])
                          if len(croots) > 1 else ('%s %s' % (fmt(c_items), cfg['item_unit'])))
                chap_htmls.append(
                    '<details class="kp-chap-group" id="chap-%s"%s>'
                    '<summary class="kp-chap-sum"><span class="kp-chap-title">%s</span>%s'
                    '<span class="kp-sc">%s</span>'
                    '<a class="kp-ch" href="%s">正文 ↗</a></summary>'
                    '<div class="kp-chap-body">%s%s</div></details>'
                    % (esc(st0), chap_open, lab_h, sv_tag, c_meta, bu, pills, inner_blocks))
            vol_tocs.append(
                '<div class="kp-vol-toc" id="vtoc-%d">'
                '<div class="kp-vol-card-h"><a class="kp-vol-title" href="#vol-%d">%s</a>'
                '<span class="kp-vol-meta">%d %s · %d %s · %s %s</span>'
                '<a class="kp-ch" href="#vol-%d">看本卷科樹 ↓</a></div>'
                '<ul class="kp-toc">%s</ul></div>'
                % (vi, vi, esc(vn), len(v_chaps), pu, v_roots, cfg['unit'], fmt(v_items),
                   cfg['item_unit'], vi, ''.join(toc_lis)))
            vol_trees.append(
                '<section class="kp-vol-group" id="vol-%d">'
                '<h3 class="kp-vol-h"><span>%s</span>'
                '<span class="kp-vol-meta">%d %s · %d %s · %s %s</span>'
                '<a class="kp-back" href="#kp-toc">↑ 回目錄</a></h3>'
                '%s</section>'
                % (vi, esc(vn), len(v_chaps), pu, v_roots, cfg['unit'], fmt(v_items),
                   cfg['item_unit'], ''.join(chap_htmls)))
        toc_section = (
            '<div class="kp-vol-tabs" aria-label="卷別跳轉">%s</div>'
            '%s'
            % (''.join(vol_tabs), ''.join(vol_tocs)))
        blocks = ''.join(vol_trees)

    # CBETA 校注 [#] 回連正文首個對應科名（X0738 原典 [A#] 錨點由 KepanTree 記於 node.note）
    note_links = {}
    def idx_notes(ns, path=''):
        for i, nd in enumerate(ns):
            p = '%s/%d' % (path, i)
            ns_note = nd.get('note')
            if ns_note and use_links.get(p):
                for lb in ([ns_note] if isinstance(ns_note, str) else ns_note):
                    note_links.setdefault(lb, use_links[p])
            idx_notes(nd['c'], p)
    for rt in roots:
        idx_notes(rt['c'], rt['id'])
    notes = ''.join('<li><b>[%s]</b>%s %s</li>'
                    % (esc(k),
                       (' <a href="%s" title="前往對應科判">↗</a>' % esc(note_links[k]))
                       if k in note_links else
                       (' <span class="kp-nolink" title="本地校勘註">（本地校勘註）</span>'
                        if not re.match(r'^A\d+', k) else
                        ' <span class="kp-nolink" title="CBETA 原典此校注未附於單一科文">（未對應單一科文）</span>'),
                       esc(re.sub(r'^\[[^\]]+\]\s*', '', v)))
                    for k, v in sorted(d['notes'].items(), key=note_sort_key))
    if book == 'xingshichao':
        # 原典各卷（X0738 八個 HTML 檔）自成校注編號 A<n>-<檔>，缺號表示原典未列定義，非抽取漏失。
        # 鍵形 A<注號>-<卷檔>（X0738 三卷各自成校注序列）
        have, max_n = set(), 0
        for k in d['notes']:
            m = re.match(r'^A(\d+)-(\d+)$', k)
            if m:
                have.add((int(m.group(1)), int(m.group(2))))
                max_n = max(max_n, int(m.group(1)))
        max_f = max((f for _, f in have), default=0)
        missing = ['A%d-%d' % (n, f) for f in range(1, max_f + 1)
                   for n in range(1, max_n + 1) if (n, f) not in have]
        if missing:
            notes += ('<li class="kp-note-info">編號說明：CBETA X0738 原典各卷自成校注序列，'
                      '其中 %s 未見定義（非跳號，亦非抽取漏失）；未附於單一科文之校注標示「未對應單一科文」。'
                      '</li>' % '、'.join('[%s]' % x for x in missing))
    collations, coll_html = [], []
    for item in KP_NOTES.get(book, []):
        frag, msg = item[0], item[1]
        exact_path = item[2] if len(item) > 2 else None
        aid = ''
        if exact_path:
            aid = use_ids.get(exact_path) or path2aid.get(exact_path) or ''
        if not aid:
            for p, raw in path2raw.items():
                if frag in raw:
                    aid = (use_ids.get(p) or path2aid.get(p)
                           or use_ids.get(p + '/0') or path2aid.get(p + '/0') or '')
                    if aid:
                        break
        if aid:
            collations.append((aid, frag, msg))
            coll_html.append('<li><a href="#%s">%s</a>：%s</li>'
                             % (aid, esc(frag), esc(msg)))
    coll_html = ''.join(coll_html)
    if cfg.get('native'):
        pair = 'X0728' if book == 'yeshu' else 'X0714'
        intro = ('本頁科判層級依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
                 ' 原書嵌套科判；正文落點取底本 <a href="https://cbetaonline.dila.edu.tw/zh-tw/%s"'
                 ' target="_blank" rel="noopener">%s</a> 每段疏文前的 [科] 排科錨點，'
                 '已依「卷 → 篇」整理。點任一科名、「↗」或「正文 ↗」直達正文對應段；'
                 '因原典科判比正文排科細，相鄰數科可能共用同一錨點，屬正常現象。'
                 % (esc(src['url']), esc(src['id']), esc(src['title']), pair, pair))
    else:
        intro = ('本頁依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
                 ' 收錄%s所撰科判全文（%s），已依「卷 → 篇 → 科分」分類整理並逐科嵌入《%s》正文；'
                 '點篇名展開科樹、點「正文 ↗」直達對應白話對照段。'
                 % (esc(src['url']), esc(src['id']), esc(src['title']),
                    esc(cfg['author']), esc(src['alt_title']), esc(d['book'])))
    # 總數一律由各卷實際節點數加總，避免 stats.items 與總覽差 4 筆
    tree_total = sum(count(r['c']) for r in roots)
    orig_note = ('（原典 %s 列）' % fmt(st['items'])) if st['items'] != tree_total else ''
    byline_extra = ('｜正文 %s 處排科' % fmt(len(rows))) if trows else ''
    head_part = (
        '<div id="kp-main" class="kp-show-circle">'
        '<h1>%s・科判</h1>'
        '<p class="byline">%s｜%s｜%d %s／%s %s%s%s</p>'
        '<p class="kp-entry">%s</p>'
        % (esc(d['book']), esc(src['byline']), esc(src['canon']), len(roots), cfg['unit'],
           fmt(tree_total), cfg['item_unit'], orig_note, byline_extra, intro)
    )
    coll_section = (
        '<div class="kp-collation">'
        '<h2 class="sec" id="kp-collation">底本疑似訛誤校勘註</h2>'
        '<ul class="kp-notes">%s</ul></div>' % coll_html
    ) if coll_html else ''
    body_part = (
        '<h2 class="sec" id="kp-toc">全書科判目錄（依卷・篇分類）</h2>'
        '%s'
        '<h2 class="sec" id="kp-tree">逐篇科判樹</h2>'
        '%s'
        '%s'
        '<h2 class="sec" id="kp-notes">CBETA 校注</h2>'
        '<ul class="kp-notes">%s</ul>'
        '</div>'
        % (toc_section, blocks, coll_section, notes)
    )
    main_html = head_part + tools_html(bool(collations), book == 'yichao', bool(cfg.get('native'))) + body_part + page_script()
    bk = next((x for x in (nav.get('books') or []) if x.get('out') == nav_out), {})
    page = SA.page(
        '%s・科判' % d['book'], main_html, prefix='../',
        current_label='科判', book_label=bk.get('title') or d['book'],
        book_short=bk.get('short') or '',
        pager=True, index_url='index.html',
        description='%s・科判（CBETA %s）' % (d['book'], src['id']),
        body_class='page-kepan', head_script=False, simple=True)
    write(os.path.join(ydir, 'kepan.html'), page)

    # 3) 書目錄 index.html 加科判入口
    if cfg.get('native'):
        how = '%d 處原書排科落點標示於各篇正文' % total_ins
    else:
        how = '%d 科逐科對位嵌入各篇正文' % total_ins
    entry = ('<p class="kp-entry">科判：%s（%s，%d %s／%s %s，%s）'
             '<a href="kepan.html">查看科判總表 →</a></p>'
             % (esc(cfg['source']), esc(src['canon']), len(roots), cfg['unit'],
                fmt(tree_total), cfg['item_unit'], how))
    i0 = idx.find(MAIN_OPEN)
    i1 = idx.find(MAIN_CLOSE, i0)
    main = idx[i0 + len(MAIN_OPEN):i1]
    k = main.find('</ul>')
    main = main[:k + 5] + entry + main[k + 5:]
    write(os.path.join(ydir, 'index.html'),
          idx[:i0 + len(MAIN_OPEN)] + main + idx[i1:])

    # 4) nav.json specials（側欄＋首頁書卡共用）
    nav.setdefault('specials', {})[nav_out] = [[cfg['nav_label'], 'kepan']]
    write(os.path.join(DOCS, 'nav.json'), json.dumps(nav, ensure_ascii=False, indent=1) + '\n')
    print('%s 科判：逐科嵌入 %s 科（%d %s）、kepan.html 總表、index 入口、nav 側欄'
          % (book, fmt(total_ins), cfg['chapters'], cfg.get('page_unit', '篇')))


if __name__ == '__main__':
    main()
