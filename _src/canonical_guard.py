# -*- coding: utf-8 -*-
"""定稿守門：所有下游產出前先執行，錯誤直接擋下，不再逐案補檔。

檢查（八書）：
  1. key 不重複
  2. han(source) == TXT_句讀校定/<book>.txt 的 [raw_start:raw_end]
  3. 列序 raw_start 單調且不重疊
  4. label / segment label 在白名單
  5. source/translation 非空；segments 與列欄位一致（容許空白差異）
  6. vol 必在該書允許清單，且不得為空
  7. 有卷號 key 前綴者，vol 必須與 key 一致（jieshu / yeshu）
  8. jieshu 另依底本 raw 卷界檢查（杜絕補漏列被塞進卷一）
  9. 每書允許的卷別都必須有列（空卷直接錯）

執行：
  python -X utf8 _src/canonical_guard.py
"""
import collections
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAN = re.compile(r'[\u4e00-\u9fff]')
han = lambda s: ''.join(HAN.findall(s or ''))
LABELS = ('疏文', '記文', '鈔文', '律文', '註文', '序文', '羯磨文', '說明', '卷題', '跋文')

ALLOWED = {
    'jieshu': ['卷首', '卷一', '卷二', '卷三', '卷四'],
    'yeshu': ['卷一', '卷二', '卷三', '卷四'],
    'xingshichao': ['卷上', '卷中', '卷下'],
    'zhichi': ['卷上', '卷中', '卷下'],
    'nicao': ['卷上', '卷中', '卷下'],
    'yichao': ['卷上', '卷中'],
    'beilan': ['全書'],  # 全書一冊，不依掃描冊界分卷
    't1895': ['全書'],   # 量處輕重儀，全書一冊
}
KEY_VOL = re.compile(r'^\d+[a-z]?_(卷[一二三四]|上|中|下)')
KEY_JY = re.compile(r'^\d+[a-z]?_卷([一二三四])')
YESHU_KEY_CHUNK = re.compile(r'^\d+[a-z]?_卷([一二三四])(之[一二三四五六])?')
JIESHU_BOUNDS = [(4860, '卷首'), (95418, '卷一'),
                 (196531, '卷二'), (304538, '卷三'), (10 ** 12, '卷四')]
# 2026-12-20 體例統一防回歸：譯文不得再出現的標籤／括號／混排
STYLE_BAD = [
    ('（（按', '雙層括號'),
    ('〔按：', '按語標籤應作（按：）'),
    ('〔校按：', '按語標籤應作（按：）'),
    ('【按', '按語標籤應作（按：）'),
    ('（註：', '按語標籤應作（按：）'),
    ('（注：', '按語標籤應作（按：）'),
    ('（原注：', '原註應統一為原註'),
    (' vs ', '中英混排應改中文'),
]
# 已知 OCR／轉檔污染的高確定性錯字，出現在即可判定（不涵蓋合法異體或上下文例外）
BAD_PATTERNS = [
    '昆尼', '捷度', '拘晱彌', '闇梨', '誰惑', '禪褲', '馬鞦', '長翰',
    '墐油', '篹橜', '蚊蛇', '痰病', '二百二十六', '彌摶', '季少',
    '通通俗者', '同意益', '稀稗', '廣成本', '闇語', '闇亂', '跋閣子',
    '眏盲', '映盲', '五種勝利', '並一併說明', '人數足三、四人',
    '從七月十六日之後', '誰諸長老同意', '雙膝著地（互跪）', '雙膝跪起（互跪）',
    '第45條', '第49條', '第192條', '毗尼止持會集',
    '大僧寬通、尼眾侷限', '字音同「碑」（今讀', '音義同「媲」', '。〕。',
    '卷下之二終', '鞭打，僧祇', '應知，當得者', '若欲更食；', '有虫壞',
    '第三、一人法者', '塗跣', '修齊', '使用人的頭髮', '《增一》云：有設供者',
    '南山五大部之四', '○第十七篇', '第三項是受日', '毗尼母論',
    '長期受人傭使', '第156條', '三業遷善', '見下方校注', '元照按：）',
    '第62則', '茶毘經', '1104-1', 'GAP72-', '四分律行事鈔資持記下四校注',
    # 行事鈔卷上 REVIEW 新增（已修淨後防復發）
    '彌搏', '彌摶', '泰言', '三位女眾', '七盤陀', '詳載錄',
    '昆婆沙', '阿昆曇', '昆奈耶', '昆跋律',
    '憤鬧', '梵罰', '鄙抽言', '僑薩羅', '界形晏方', '蒼羅樹',
    # 行事鈔卷下 REVIEW 新增（已修淨後防復發）
    '【鈔文（白話）】', '【鈔文原註】', '[校勘]',
    '六作法失不之義。六、', '詳見下方《資持記》補列',
    '今準《薩婆多》中：',
    '音 dàng', '音「蕤」ruí', '音「疊」dié', '音支 zhī',
    '「豆麨」，chǎo', '〔lián〕', '「差」音 chài',
    # 行事鈔卷中 REVIEW 新增（已修淨後防復發）
    '14 隨戒釋相篇（中一-三）', '〈眾網〉', '叉摘却牙目淨',
    '*parivāsa*', '*mānatva*', '*abbhāna*',
    '善於辨識它的六種相狀', '都依淫戒結犯（偷蘭遮）',
    '卻去遮止犯了『無餘（波羅夷）』且', '（《行事鈔》傳本作「且」，依《行宗記》',
    '如果「盜取」是為了恭敬供養', '像似寶物',
]

# 業疏（X0728）REVIEW 確定的高可信污染：只查 display_source/translation，
# source 保留底本原貌供比值；合法詞（垃圾、紗縠、名句味、誠文等）以負向環視排除。
YESHU_PATTERNS = [
    (r'垃(?!圾)', '垃→竝'),
    (r'昆尼', '昆尼→毘尼'),
    (r'紗(?!縠)', '紗→玅'),
    (r'教誠|誠勸|誠昧教|誠輕率|誠無亂者', '誡→誠'),
    (r'艸味|冥味|想無味|故云「無味」|味於即機', '昧→味'),
    (r'跋闇子|分法闇尼|分佉闇尼', '闇→闍'),
    (r'扐', '扐→剏'),
    (r'泝濫', '泝→㳂'),
    (r'稀稗|稀，音啼', '稀→稊'),
    (r'不問往止', '住→往'),
    (r'逃卦', '迍→逃'),
    (r'曲禮日', '曰→日'),
    (r'半尸迦', '半迦尸'),
    (r'鳥板反', '烏→鳥'),
    (r'出入品', '八→入'),
    (r'不丟', '去→丟'),
    (r'就事而言，此是中品', '就事是中誤譯'),
    (r'金票', '金粟'),
    (r'委胃', '委冒'),
    (r'列命中', '列名中'),
    (r'座營', '座菅'),
    (r'第冊', '第41冊'),
    (r'疑「互」為「互」', '互→亙'),
    (r'底本重出', '工作紀錄'),
    (r'前文所述', '空泛占位'),
    (r'【羯磨文】\s*【羯磨文】', '雙重標籤'),
    (r'。\*', '星號殘留'),
    (r'集法緣成篇第一。集法緣成篇第一。|諸戒受法篇第三。諸戒受法篇第三。|諸眾安居法篇第六。諸眾安居法篇第六。|懺六聚法篇第九。懺六聚法篇第九。', '重複篇題'),
    (r'解善惡。言議', '言議句讀'),
    (r'昔記謾解', '謖解'),
    (r'《業疏》前文（卷一之三）云', '校按出處'),
    (r'見本書卷四之五', '跨冊參照'),
    (r'【記文夾註】', '記文夾註前綴'),
    (r'〔疏文〕|〔記文〕', '段別冗餘標'),
    (r'潘汁', '䊩→潘'),
    (r'結淨廚淨地', '淨廚贅詞'),
    # 卷三 REVIEW 新增守門（只查顯示／譯文，不碰受保護 source）
    (r'(?<![0-9A-Za-z_])\d+[ab]_\d+(?![0-9A-Za-z_])', '內部段落ID'),
    (r'二根二道合道小', '二根斷句'),
    (r'前二戒分提，', '前二戒分提誤斷'),
    (r'顯己〔疑當作「已」〕越滅', '己已撞字註'),
    (r'去著靡', '奢靡訛字'),
    (r'思種通慧。僧錄', '通慧僧錄誤斷'),
    (r'䟦', '䟦未正規化'),
    (r'\(|\)', '半形括號'),
    (r'毗', '毗未統一為毘'),
    (r'恒', '恒未統一為恆'),
    (r'dàng', '拼音標音未統一'),
    # 卷四 REVIEW 新增守門
    (r'四分律刪補隨機羯磨卷上|四分律刪補隨機羯磨卷下|曇無德部四分律刪補隨機羯磨卷下', '卷尾誤倒底本標記'),
    (r'右道宣比丘以唐貞觀中', '卷尾誤倒跋文'),
    (r'已前略明緣集，已後辯緣成壞', '卷尾誤倒附錄'),
    (r'《薩婆多論》〔《薩婆多論》〕|《薩婆多論》（《薩婆多論》）', '重複書名括注'),
    (r'【羯磨文】五時僧得施法|【羯磨文】六非時僧得施法', '僧得施法缺頓號'),
]

# 戒疏（X0728）卷二／卷四 REVIEW 確定的高可信污染：只查 display_source/translation，
# source 保留底本座標原貌供比值；合法字（頒、橛、勑、遶、栴等）不納入。
JIESHU_PATTERNS = [
    (r'\b0[5-9][a-d]_卷二[上下]之[一二三]', '內部檔名外洩'),
    (r'(?m)^\s*卷二[上下]之[一二三]\s*$', '孤立卷標外洩'),
    (r'raw_start', '除錯欄位 raw_start'),
    (r'174082|174139', '除錯字元偏移'),
    (r'置於下條\s*\d+', '內部條號'),
    (r'（見\s*\d+\s*節）', '內部條號'),
    (r'下接\s*\d+\s*律文', '內部條號'),
    (r'下條\s*09[a-z]_\d+', '內部條號 ID'),
    (r'前條\s*09[a-z]_\d+', '內部條號 ID'),
    (r'參前條\s*09[a-z]_\d+', '內部條號 ID'),
    (r'CBETA 電子文本圖檔（GIF）未隨純文字呈現', '圖表模板按語'),
    (r'(?m)^(疏文|記文)：', '白話段別前綴'),
    (r'（※按：|〔按：|〔查證說明〕：|（註：', '校按標籤不統一'),
    (r'《行事鈔資持記》（簡稱《鈔記》）', '鈔記釋義前後不一'),
    (r'勃豔反', '勃→敕形訛'),
    (r'槶', '槶→橛形訛'),
    (r'指非作歹而過度', '漏「為」字'),
    (r'對方自己向自己說麁語', '互向說誤譯'),
    (r'後亼', '後亼形訛'),
    (r'轉想當杭', '杭→杌形訛'),
    (r'梅陀羅', '梅→旃形訛'),
    (r'「汰」名作「汰」', '汰／汏撞字'),
    (r'「役」同「役」', '役／伇撞字'),
    (r'「擯」同「擯」', '擯撞字'),
    # 卷四 REVIEW 新增
    (r'\b1[6-9][a-d]_卷四[上下]之[一二三]', '卷四內部檔名外洩'),
    (r'\b1[6-9][a-d]_\d{2,4}\b', '卷四內部段落ID'),
    (r'(?<![0-9])0{2,3}[0-9]{1,2}(?![0-9])', '卷四零補四位ID'),
    (r'・白話翻譯：', '白話標籤'),
    (r'No\.\s*714-F|編號\s*714-F', '藏經編號外洩'),
    (r'附有一張圖表|查閱前文所附的圖表', '不存在圖表指引'),
    (r'一搩手（四尺）', '搩手換算筆誤'),
    (r'並非不會招致', '雙重否定'),
    (r'（※註：|〔註：', '校按標籤不統一'),
    (r'(?m)(\*tūla\*|^\*（按：)', 'Markdown 星號'),
]

# 卷首附錄序文 JE-G01-* 專屬守門：這些詞在其他卷可能合法，故只對序文列檢查。
JUANXU_PATTERNS = [
    (r'成本前面', '成本→戒本'),
    (r'度寅', '度寅→庚寅'),
    (r'棲惶', '棲惶→悽惶'),
    (r'示秘', '秘→祕'),
    (r'勝密深妙法術', '法術→法要'),
    (r'繼而召集大眾', '大眾→僧眾'),
    (r'闡明序分由致', '由致→緣由旨趣'),
    (r'白氎布', '白氎布→夢氎'),
    (r'金杖分折', '分折→折分'),
    (r'各立部結', '文結誤譯'),
    (r'誣濫', '誣濫→誣蔑曲解'),
    (r'遮止與開許', '制開誤譯'),
    (r'十二年為一紀', '紀年誤算'),
    (r'依情理會通', '本據誤譯'),
    (r'具備三種持律的功行', '三品持律誤譯'),
    (r'普遍開列明白', '通班誤譯'),
]

# 拾毗尼義鈔 X0747 REVIEW 確定的高可信污染：yichao 的 source 不受底本座標保護，
# 故 source／display_source／translation 與 segments 全數檢查。
YICHAO_PATTERNS = [
    (r'若過令燒', '逼／過形訛'),
    (r'不贏', '羸／贏形訛'),
    (r'曇摩麴多|曇摩鞠多', '毱多形訛'),
    (r'弟子說廣，彼表', '衍「彼」字'),
    (r'偏覽', '徧／偏形訛'),
    (r'遺信出罪', '遣／遺形訛'),
    (r'得在已', '己／已形訛'),
    (r'逢者婆樂', '耆婆著樂脫誤'),
    (r'第五個月', '半月誤譯為月'),
    (r'由大僧戒師', '漏「作」字'),
    (r'闇王', '闍／闇形訛'),
    (r'根頓', '輭／頓形訛'),
    (r'欲顯已得聖', '己／已形訛'),
    (r'盜得已衣', '己／已形訛'),
    (r'不說已作衣', '己／已形訛'),
    (r'孔雀制', '問／制形訛'),
    (r'五戒」與「競', '竟／競形訛'),
    (r'No\.\s*747-A[：:]\s*校對勘正', '編目題記誤譯'),
    # 新增兩輪 REVIEW（yf100/yf101）
    (r'垃(?!圾)', '竝→垃'),
    (r'未受具成人', '未受具戒人'),
    (r'尼悉厚重', '惑→悉'),
    (r'其他食', '共→其'),
    (r'得作地數|不得作地數', '敷→數'),
    (r'往徵僧者名言', '徹→徵'),
    (r'伏待御狀', '侍→待'),
    (r'樹椿', '樁→椿'),
    (r'無諍珍|正珍於諍', '殄→珍'),
    (r'不撲坐具|六年不撲|不制其撲|貼撲', '揲→撲'),
    (r'尼薩者', '耆→者'),
    (r'嚮賺帳慢', '㡘幔誤植'),
    (r'四分之[：:]若前十五日|四分之[：:]若前十日五日', '四分分之脫字'),
    (r'線餅|綿擇', '綿絣誤植'),
    (r'染辯毛|辦理羊毛', '擗→辯'),
    (r'過量衣服', '房→服'),
    (r'閻王信心', '闍王形訛'),
    (r'案：', '按語用字'),
    (r'\(云云\)', '半形括號'),
    (r'南山五大部之四', '義鈔五大部序次'),
    (r'No\.\s*747-B[：:]', '附錄標題誤譯'),
    (r'方減罪諍|未即減罪|遠有減義|懺悔減諍|即未減罪|治人減罪諍|'
     r'能減於諍|而減於諍|以減於諍|難可從減|能減名毗尼|減諍名為毗尼|方得減諍|'
     r'第四、減罪諍|減得不究竟故|同言未減|謂皆減諍|諍復未減|諍亦未減|諍情未息減|'
     r'但以減不究竟故|第五、減人多少者|擬減諍|言諍以幾藥減|以一減滅|是名一減滅|'
     r'諍事已減|諍事減|覓諍以幾減滅|此四減滅|用二減滅|以二減滅|以現前減不|'
     r'以幾減滅|此三減滅|以一切減滅|以現前、多人減|用憶念等三減|以自言、艸覆減|唯一現前減',
     '滅→減'),
]

INTERNAL_RESIDUE = [
    (r'第\s*\d+\s*則', '第N則'),
    (r'(?<![0-9])1[0-9]{4}(?![0-9])', '五位數內部ID'),
    (r'\d{2}[a-z]_[上中下]', '分卷切片代碼'),
    (r'```', '程式碼圍欄'),
    (r'合併還原圖表|全表詳見|卷上二始', '圖表合併占位'),
]
MD_RESIDUE = [('**', '粗體語法'), ('###', '標題語法'), ('> ', '引言語法')]


def jieshu_vol(raw):
    for b, v in JIESHU_BOUNDS:
        if raw < b:
            return v
    return '卷四'


def errors_of(book):
    errs = []
    p = os.path.join(B, '定稿', book + '.jsonl')
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    base = han(io.open(os.path.join(B, 'TXT_句讀校定', book + '.txt'), encoding='utf-8').read())

    keys = collections.Counter(r['key'] for r in rows)
    dup = [k for k, n in keys.items() if n > 1]
    if dup:
        errs.append('key 重複 %d：%s' % (len(dup), dup[:5]))

    for r in rows:
        k = r['key']
        # 底本座標只對兩大部有定義；其餘書的 raw 座標属另一套底本，不在此強制。
        if book in ('jieshu', 'yeshu', 'beilan', 't1895'):
            if han(r.get('source', '')) != base[r['raw_start']:r['raw_end']]:
                errs.append('%s 原文與底本切片不符' % k)
        if not (r.get('source') or '').strip():
            errs.append('%s 原文為空' % k)
        # beilan（備覽略編）整本尚未翻譯，空譯文為既定政策（網站顯示「（本段尚未白話）」），不計錯
        if book != 'beilan' and not (r.get('translation') or '').strip():
            errs.append('%s 譯文為空' % k)
        if re.match(r'^\s*【(疏文|記文|鈔文|律文|註文|序文|羯磨文|說明)】', r.get('translation') or ''):
            errs.append('%s 譯文開頭殘留段別標籤' % k)
        t_all = r.get('translation') or ''
        t_all += '\n' + '\n'.join(s.get('translation') or '' for s in (r.get('segments') or []))
        # 2026-12-20 體例統一防回歸（雙層括號、按語標籤、注音、中英混排）
        for bad, name in STYLE_BAD:
            if bad in t_all:
                errs.append('%s 體例未統一：%s' % (k, name))
        if re.search(r'[\u3105-\u3129\u02C7\u02C9\u02CA\u02CB\u02D9]+\s*[／/]\s*[a-zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]{2,}', t_all) \
           or re.search(r'[a-zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]{2,}\s*[／/]\s*[\u3105-\u3129\u02C7\u02C9\u02CA\u02CB\u02D9]+', t_all):
            errs.append('%s 譯文殘留拼音並列' % k)
        # Markdown 殘留與合編專屬錯字只在合編兩書檢查；
        # 戒疏／業疏既有表格型條列（- 開頭）是合法內容。
        if book in ('xingshichao', 'zhichi'):
            for tok, name in MD_RESIDUE:
                if tok in t_all:
                    errs.append('%s 譯文殘留 Markdown %s' % (k, name))
            if re.search(r'(?m)^\s*-\s', t_all) or re.search(r'(?m)^\s*[）〕]\s*$', t_all) \
               or re.search(r'(?m)^\s*\*\s', t_all):
                errs.append('%s 譯文殘留條列符號或孤立括號' % k)
            for pat, name in INTERNAL_RESIDUE:
                if re.search(pat, t_all) or re.search(pat, r.get('source') or ''):
                    errs.append('%s 殘留內部資訊：%s' % (k, name))
            if re.match(r'^\d+\s+釋', r.get('source') or ''):
                errs.append('%s 原文殘留人為篇號' % k)
            if re.match(r'^\d+\s+\S+篇（[上中下][一二三四]）', (r.get('source') or '').strip()):
                errs.append('%s 原文殘留來源檔名篇題' % k)
            for bad in BAD_PATTERNS:
                if bad in (r.get('source') or '') or bad in t_all:
                    errs.append('%s 殘留已知錯字：%s' % (k, bad))
            if book == 'xingshichao':
                if '恒' in (r.get('source') or '') or '恒' in t_all:
                    errs.append('%s 恒未統一為恆' % k)
                if '磔手' in (r.get('source') or '') or '磔手' in t_all:
                    errs.append('%s 磔手未統一為搩手' % k)
                if '婬' in t_all:
                    errs.append('%s 譯文婬未統一為淫' % k)
                if k == '531' and '並非一般受十戒的小沙彌' not in t_all:
                    errs.append('%s 學悔沙彌首見缺簡註' % k)
                # yf111：原書〈結界圖〉缺圖，改以文字示意補入
                if k == '287' and '【〈結界圖〉文字示意】' not in t_all:
                    errs.append('%s 缺〈結界圖〉文字示意' % k)
        if book == 'zhichi':
            if k == '13967' and '維摩詰所說經' not in t_all:
                errs.append('%s 首楞嚴公案缺出處按語' % k)
            if k == '10523' and '圖式從略' in t_all:
                errs.append('%s 界圖按語仍作圖式從略' % k)
        if book == 'nicao':
            if k == '47' and '【〈戒場大界圖〉文字示意】' not in t_all:
                errs.append('%s 缺〈戒場大界圖〉文字示意' % k)
            if k == '47' and '（原圖闕）' in t_all:
                errs.append('%s 原圖闕占位未補' % k)
        if book == 'yeshu':
            dsp = r.get('display_source') or ''
            dsp += '\n' + '\n'.join(s.get('display_source') or '' for s in (r.get('segments') or []))
            for pat, name in YESHU_PATTERNS:
                if re.search(pat, dsp) or re.search(pat, t_all):
                    errs.append('%s 殘留業疏已知錯字：%s' % (k, name))
            # 前面二十幾輪 REVIEW 明確要求補入的按語，防止重建時丟失
            YESHU_NOTES = {
                '18a_卷四之一_0030': ('與通行五邪命', '五邪命與通說不同按語'),
                '18b_卷四之一_0068': ('仍曾託商客寄《虛空藏經》至涼州', '佛陀耶舍下落按語'),
                '10a_卷二之四_0027': ('判實唯殺父一逆', '阿闍世二逆按語'),
            }
            if k in YESHU_NOTES and YESHU_NOTES[k][0] not in t_all:
                errs.append('%s 缺失%s' % (k, YESHU_NOTES[k][1]))
            # yf111：REVIEW 列出的缺圖／比較表補繪，防止重建時遺失
            if k == '21b_卷四之四_0036' and '【科判圖：檀越施】' not in t_all:
                errs.append('%s 缺科判圖補繪' % k)
            if k == '16a_卷三之五_0021' and (
                    '【三宗戒體比較簡表】' not in t_all
                    or '【三誓・三聚・三行・三脫・三身・三德對照表】' not in t_all):
                errs.append('%s 缺三宗戒體比較表' % k)
        if book == 'jieshu':
            dsp = r.get('display_source') or ''
            dsp += '\n' + '\n'.join(s.get('display_source') or '' for s in (r.get('segments') or []))
            for pat, name in JIESHU_PATTERNS:
                if re.search(pat, dsp) or re.search(pat, t_all):
                    errs.append('%s 殘留戒疏已知錯字：%s' % (k, name))
            if k.startswith('JE-G01-'):
                for pat, name in JUANXU_PATTERNS:
                    if re.search(pat, dsp) or re.search(pat, t_all):
                        errs.append('%s 殘留卷首序文錯字：%s' % (k, name))
            if k == '05a_卷二上之一_0001' and r.get('label') != '序文':
                errs.append('%s 元照題署 label 應為序文' % k)
            if k.startswith('JE-G01-') and r.get('label') != '序文':
                errs.append('%s 卷首附錄序文 label 應為序文' % k)
            # 前面二十幾輪 REVIEW 明確要求補入的按語，防止重建時丟失
            JIESHU_NOTES = {
                '09a_卷二下之二_0025': ('淫 26＋盜 16＋殺 11＋妄 40＝93', '九十三戒算術按語'),
                '15a_卷三下之三_0033': ('迦提月有新舊譯之別', '迦提月新舊譯按語'),
                '15d_卷三下之三_0023': ('以結夏安居例從四月十六日為始', '閏四月用衣按語'),
            }
            if k in JIESHU_NOTES and JIESHU_NOTES[k][0] not in t_all:
                errs.append('%s 缺失%s' % (k, JIESHU_NOTES[k][1]))
            # yf111：可學九句三品圖相與七日藥展轉圖的補足
            if k == '04c_卷一下之二_0039' and '【可學九句三品表】' not in t_all:
                errs.append('%s 缺可學九句三品表' % k)
            if k == '15c_卷三下之三_0060' and ('| :---' in t_all or '【附表說明】' not in t_all):
                errs.append('%s 七日藥展轉表格式異常' % k)
            mj = re.match(r'^(\d+[a-z]?_卷[一二三四]之[一二三四])_', k)
            if mj and (r.get('chunk') or '') != mj.group(1):
                errs.append('%s chunk 應為 %s，實為 %s' % (k, mj.group(1), r.get('chunk')))
        if book == 'yichao':
            segs_y = r.get('segments') or []
            y_all = r.get('source') or ''
            y_all += '\n' + (r.get('display_source') or '') + '\n' + t_all
            y_all += '\n' + '\n'.join(
                (s.get('source') or '') + '\n' + (s.get('display_source') or '') + '\n' + (s.get('translation') or '')
                for s in segs_y)
            for pat, name in YICHAO_PATTERNS:
                if re.search(pat, y_all):
                    errs.append('%s 殘留義鈔已知錯字：%s' % (k, name))
            dsp_y = r.get('display_source') or ''
            dsp_y += '\n' + '\n'.join(s.get('display_source') or '' for s in segs_y)
            if '四分律拾毗尼義鈔卷上之一' in dsp_y and (r.get('chunk') or '') != '卷上之一':
                errs.append('%s 卷上之一標題 chunk 應為卷上之一，實為 %s' % (k, r.get('chunk')))
            if '四分律拾毗尼義鈔卷上之二' in dsp_y and (r.get('chunk') or '') != '卷上之二':
                errs.append('%s 卷上之二標題 chunk 應為卷上之二，實為 %s' % (k, r.get('chunk')))
            if k == '3' and (r.get('label') or '') != '說明':
                errs.append('%s No.747-A 編目題記 label 應為說明' % k)
            if k == '185' and (r.get('label') or '') != '跋文':
                errs.append('%s No.747-B 附錄書信 label 應為跋文' % k)
            if k == '189' and (r.get('label') or '') != '說明':
                errs.append('%s 法寶律師批附錄 label 應為說明' % k)
            if k == '2' and ('校勘體例' not in t_all or '異體字' not in t_all):
                errs.append('%s 凡例未含校勘體例與異體字說明' % k)
            if k == '82' and '綿[打-丁+迸]' not in (r.get('source') or ''):
                errs.append('%s source 應保留 CBETA 組字式' % k)
            if k == '187' and '底本以龜甲括號校補之人名' not in t_all:
                errs.append('%s 〔自相〕未按底本龜甲括號人名說明' % k)
            # display_source 不得殘留組字式；translation 的（按：）說明保留原組字式是允許的。
            if re.search(r'\[月\*\(臣-巨\)\*辛\]', dsp_y):
                errs.append('%s 顯示層殘留 CBETA 組字式' % k)
        if (r.get('label') or '') not in LABELS:
            errs.append('%s label 異常：%s' % (k, r.get('label')))
        segs = r.get('segments') or []
        if segs:
            # 戒疏 108 列、業疏 2 列的 segments 前面多一段律文引文（設計如此）；
            # 故只要求列原文能在 segments 原文中找到，不要求完全相等。
            if book in ('jieshu', 'yeshu'):
                S = han(''.join(s.get('source', '') for s in segs))
                R = han(r.get('source', ''))
                if R not in S:
                    errs.append('%s segments 原文未包含列原文' % k)
            for s in segs:
                if (s.get('label') or '') not in LABELS:
                    errs.append('%s segment label 異常：%s' % (k, s.get('label')))
        v = r.get('vol') or ''
        if not v:
            errs.append('%s vol 為空' % k)
        elif v not in ALLOWED[book]:
            errs.append('%s vol 不在允許清單：%s' % (k, v))
        if book in ('jieshu', 'yeshu'):
            m = KEY_JY.match(k)
            if m and v != '卷' + m.group(1):
                errs.append('%s key 卷別(%s) 與 vol(%s) 不符' % (k, m.group(1), v))
        if book == 'yeshu':
            mc = YESHU_KEY_CHUNK.match(k)
            if mc:
                want_chunk = '卷' + mc.group(1) + (mc.group(2) or '')
                if (r.get('chunk') or '') != want_chunk:
                    errs.append('%s chunk 應為 %s，實為 %s' % (k, want_chunk, r.get('chunk')))
            elif k.startswith('00_卷首') and (r.get('chunk') or '') != '卷首':
                errs.append('%s 卷首列 chunk 應為卷首' % k)
        if book == 'jieshu' and v and v != jieshu_vol(r['raw_start']):
            errs.append('%s raw=%d 應屬 %s，實為 %s' % (k, r['raw_start'], jieshu_vol(r['raw_start']), v))

    if book == 'xingshichao':
        if not any('卷上四終' in (r.get('source') or '') for r in rows):
            errs.append('xingshichao 缺卷上卷終題記')

    if book in ('jieshu', 'yeshu', 'beilan'):
        for i in range(1, len(rows)):
            if rows[i]['raw_start'] < rows[i - 1]['raw_end']:
                errs.append('%s 與前列重疊' % rows[i]['key'])

    for i in range(1, len(rows)):
        if rows[i]['source'] == rows[i - 1]['source'] and \
           rows[i]['translation'] == rows[i - 1]['translation']:
            errs.append('%s 與前列完全重複' % rows[i]['key'])

    cnt = collections.Counter(r.get('vol') or '' for r in rows)
    for v in ALLOWED[book]:
        if cnt.get(v, 0) == 0:
            errs.append('%s 沒有任何列（空卷）' % v)
    return errs, len(rows), dict(cnt)


# 三鈔科判人工對位寫入權唯一性（§0 根源原則：拆寫入路徑，不用 lock／跳過開關）
MANUAL_ALIGN_BOOKS = ('nicao', 'yichao', 'xingshichao')
DP_SCRIPTS = ('align_kepan.py', 'align_xia_dp.py')


def align_source_guard():
    """擋下「DP 草稿與人工對位共用寫入路徑」這類回歸。

    定稿/<book>_kepan_align.json 只由 apply_kepan_split_match.py 驗收寫回；
    DP 腳本只寫 .dp.json 草稿；build_all.py 只讀不跑 DP；不准有 lock 檔。
    """
    errs = []
    src = os.path.join(B, '_src')
    def code_only(path):
        return '\n'.join(ln for ln in io.open(path, encoding='utf-8').read().splitlines()
                         if not ln.lstrip().startswith('#'))
    for fn in DP_SCRIPTS:
        t = code_only(os.path.join(src, fn))
        for bk in MANUAL_ALIGN_BOOKS:
            if ('定稿/%s_kepan_align.json' % bk) in t:
                errs.append('%s 指向人工對位權威檔 定稿/%s_kepan_align.json（應只寫 .dp.json）'
                            % (fn, bk))
        if '_kepan_align.lock' in t:
            errs.append('%s 殘留 lock 判斷' % fn)
    bcode = code_only(os.path.join(src, 'build_all.py'))
    for fn in DP_SCRIPTS:
        if fn in bcode:
            errs.append('build_all.py 不得呼叫 %s（人工對位為唯一權威，直接讀取）' % fn)
    for bk in MANUAL_ALIGN_BOOKS:
        if os.path.exists(os.path.join(B, '定稿', bk + '_kepan_align.lock')):
            errs.append('定稿/%s_kepan_align.lock 不得存在（已改路徑分離，無需 lock）' % bk)
    return errs


def validate_all(verbose=True):
    all_errs = align_source_guard()
    for e in all_errs:
        print('  ! [對位寫入權]', e)
    for book in ALLOWED:
        errs, n, cnt = errors_of(book)
        if verbose:
            print('%-12s %5d 列  %s' % (book, n, cnt))
        for e in errs[:8]:
            print('  !', e)
        if len(errs) > 8:
            print('  ! ...另有 %d 錯' % (len(errs) - 8))
        all_errs += ['%s：%s' % (book, e) for e in errs]
    if all_errs:
        print('定稿守門失敗：%d 錯' % len(all_errs))
        return False
    print('定稿守門通過：%d 本、0 錯' % len(ALLOWED))
    return True


if __name__ == '__main__':
    sys.exit(0 if validate_all() else 1)
