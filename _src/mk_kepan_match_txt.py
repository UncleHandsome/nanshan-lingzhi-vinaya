# -*- coding: utf-8 -*-
"""產生三鈔「科判配對＋雙欄同步拆段」四欄制材料檔與 manifest.json（每篇一檔版）。

2027-01-01 定案（依使用者指示）：**每篇（stem）一個材料檔，不再切批**。
  * 不使用任何比例內插、字數切批或 DP 猜測。科→篇歸屬採用
    定稿/<book>_kepan_align.json 的逐科 stem（科書提示詞錨點定錨＋樹狀結構），
    另以定稿/<book>_kepan_overrides.json 的 `stem` 鍵做人工覆核歸正（如行事鈔
    kp-223~231 歸回卷首）；產生器只做硬驗證，任一項不過即中止，絕不猜測、絕不硬切：
      1) 每個 block 的逐科 stem 唯一；義鈔 k02／尼鈔 n00／行事鈔 x013 三個跨篇
         block 例外，但必須恰跨相鄰兩篇、樹序先 A 後 B（單一轉換點）；
      2) 科判樹序逐科 stem 單調不倒退；
      3) 覆蓋全書每一篇（p001..pNNN 無缺漏）。
  * 【待配科判】以科判樹 DFS 為準、**樹完整**：kepan_align 缺列的結構母科
    （2027-01-01 查明：義鈔 18、尼鈔 40、行事鈔 247，全部是無獨立正文的母科，
    含 `○…` 續接科）以 `kp-<book>-syn-NNNN` 合成代號補列，stem 繼承首個對齊子孫；
    `…○` 結尾且無子之指廣佔位葉科（含合成者）仍排除，記入 excluded_aids。
  * 【正文段落】由 docs/<dir>/<stem>.html 的 .pair 精確映射定稿 jsonl segment
    （0 未對應強制中止）；P 編號即該篇 0 起算真實段號（＝原 HTML 篇內 ord）。
  * 版本資訊段（p001 的 P0000/P0001）與人工覆核的題記／署號段（NO_MATCH_PARAS）
    標「（…，無對應科判）」；底本訛字、引字重出等判讀提醒以「⚠」附於該科行尾。
  * manifest.json 與 apply_kepan_split_match.py 完全相容（每篇一個 batch；
    合成代號照常列入 aids，回覆照四欄規則與首個子科同列即可）。

用法：
  python -X utf8 _src/mk_kepan_match_txt.py --book yichao --dry-run
  python -X utf8 _src/mk_kepan_match_txt.py --book yichao --out 科判配對拆段材料_yichao_20270101
  python -X utf8 _src/mk_kepan_match_txt.py --book nicao --only p022 --out 科判配對拆段材料_nicao_p022
"""
import argparse
import datetime
import hashlib
import html
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_kepan as SK  # noqa: E402
import align_xia_dp as AX  # noqa: E402

BOOKS = {
    'yichao': {'dir': 'yichao', 'chapters': 17, 'stream': 'all',
               'title': '四分律拾毗尼義鈔', 'mixed_ok': {'k02'}},
    'nicao': {'dir': 'nicao', 'chapters': 31, 'stream': 'all',
              'title': '四分比丘尼鈔', 'mixed_ok': {'n00'}},
    'xingshichao': {'dir': 'hebian', 'chapters': 34, 'stream': 'chao',
                    'title': '四分律刪繁補闕行事鈔', 'mixed_ok': {'x013'}},
}

PROMPT_HEADER = """請將下方【待配科判】逐條對齊到【正文段落】（含原文與白話），並在需要處標出「原文與白話同步拆段切點」，反覆確認語義無誤直到沒有問題為止，嚴格照下方格式輸出。

本檔為《%s》%s 整篇材料：【待配科判】為該篇全部科判（依科判樹順序），【正文段落】為該篇全部段落，兩者即該篇完整內容，逐科對齊即可。

輸出規則：
1. 每行一科，不可增刪、合併、拆分或更改 [代號]。
2. 格式固定為四欄：代號 | P段號 | 原文起首片語 | 白話起首片語
   - 段號：直接照抄下方【正文段落】的 P 編號（0 起算，例如 P0000、P0001）。
   - 落在段首（不拆段）：後兩欄皆填 HEAD（例：%s | P0000 | HEAD | HEAD）。
   - 落在段中（需要拆段，使該科變成獨立新段）：
     * 原文起首片語：抄該科開始處原文的 4～10 個連續字（以漢字計，不含標點引號；保留原字，不可改寫，不可切在《》或「」中間）；若切點至段尾不足 4 個漢字，可縮短至實際字數，但至少 2 個漢字。
     * 白話起首片語：抄右欄白話中對應同一句開頭的 4～10 個連續字（保留原字，必須從句首開始；冒號、分號之後的新句起點也算句首；不可從句中、標點或括號註記中間起抄）；若切點至段尾不足 4 個漢字，同樣可縮短至至少 2 個漢字。
   - 多條連續母科／子科落在同一句起點時，全部填寫完全相同的 P段號、原文起首片語與白話起首片語（程式只切 1 刀，絕不產生空段）。
   - 若該科為純結構母科且無獨立文字，與其第一個實際子科填完全相同四欄。
   - 若段中白話因倒裝／意譯確實無法切出對應句界，第 4 欄填 NO_SPLIT（仍須填第 3 欄原文起首片語）。
   - 須依科判樹順序逐條輸出；段落應隨文義遞進，若原典與科文順序交錯，得依語義回指前段，不得為湊單調而錯配或重複配對同一段。
   - 材料中的「(跨枝例外…)」僅供判讀參考，輸出仍固定四欄，不得加第五欄或任何說明文字，由後端自行辨識。
   - 標註「（…，無對應科判）」的段落不是正文，不得把任何科配到該段。
   - 科判行尾「⚠」為底本訛字、引字重出或歸屬提醒，僅供判讀參考，輸出仍固定四欄。
3. 若發現材料本身有問題，仍須照常輸出該科四欄，並可另起一行以 `#` 開頭記錄，格式：`# 代號：問題說明`（後端會忽略 `#` 行）。
4. 除 `#` 行外，只輸出結果行，不加其他說明文字。

範例輸出：
%s | P0000 | HEAD | HEAD
%s | P0001 | 初中有三：一制意 | 「初」這一科裡分三點
%s | P0001 | 初中有三：一制意 | 「初」這一科裡分三點
%s | P0001 | 初中有三：一制意 | 「初」這一科裡分三點
# kp-xxx-000：材料問題說明
"""

VERSION_INFO_MARK_STEM = 'p001'
VERSION_INFO_MARK_ORDS = (0, 1)

# 行事鈔卷首續接科顯示層級校正（2027-01-01 審閱回報後根治）。
# CBETA X0738 HTML 在「科文展開處」重開頂層 <ul>，使 ○ 續接科分被轉樹程式拉平為
# 根層 block；依原書父子關係只校正「材料縮排」（aid／path／align／kepan.html 全不動，
# DFS 順序也不變）：○第二門～○第十門 → 「二第下分門別示(十)」子科（與第一門同層，
# 深度 5）；○三此下總結指廣 → 「二至下統括諸篇大綱(三)」第 3 子（深度 4）；
# ○三夫下總示所詮行相(三) → 「二序文(三)」末子（深度 3）；
# ○二正列諸篇(三) → 「鈔文分為(三)」第 2 子（深度 1）。子樹隨母節點整體下移。
DEPTH_OVERRIDES = {
    'xingshichao': {
        'x002': 5, 'x003': 5, 'x004': 5, 'x005': 5, 'x006': 5,
        'x007': 5, 'x008': 5, 'x009': 5, 'x010': 5,
        'x011': 4,
        'x012': 3,
        'x013': 1,
    },
}

# 人工覆核的「無對應科判」段落：(book, stem, ord) → 標記
NO_MATCH_PARAS = {
    ('yichao', 'p004', 67): '（卷尾題記，無對應科判）',
    ('nicao', 'p001', 18): '（卷末署號，無對應科判）',
}

# 逐科「⚠」判讀提醒（皆已逐條核對正文段落；底本訛字保留原文、不逕改）
NOTES = {
    'yichao': {
        'kp-yichao-0': '⚠本科含撰號（P0002–P0003 未另拆），與卷末 59「初題號(二)」拆「標題／撰號」不一致，底本科文如此',
        'kp-yichao-15': '⚠底本科文作「誡證」，正文作「試引誠證」（P0009）',
        'kp-yichao-42': '⚠科名「後古本」多一「後」字（正文作「後得古本」）',
        'kp-yichao-71': '⚠底本科文「反實」疑為「反質」之訛（正文以「若不爾者……應成無義」反詰證成）',
        'kp-yichao-116': '⚠「(七)」指 P0026–P0031 七條「又(大集)云」引文（六部律＋末段總結），非六部之數',
        'kp-yichao-147': '⚠正文 P0001 作「序名」，科名作「標章」（科文用語，義同）',
        'kp-yichao-162': '⚠底本科文「二事」如此，正文實問「三事」（P0016）',
        'kp-yichao-177': '⚠底本作「比下」，正文作「此言不通者」（P0025）',
        'kp-yichao-190': '⚠提示字「故」不在正文句首；本科引證起於 P0033「如律中言」，至 P0035「……乃至有四部眾等。」止',
        'kp-yichao-191': '⚠本科自 P0035 段中「北方是難地」起；P0035 前半「十誦亦爾……四部眾等」屬上一科 190',
        'kp-yichao-210': '⚠底本計數作「(二)」，實際下轄三科（211／212／213）',
        'kp-yichao-212': '⚠提示字「今」在 P0052（屬上一科 211「今更解」句）；本科正文自 P0054「依善見云」起',
        'kp-yichao-233': '⚠底本計數作「(二)」，實際下轄三科（234／235／238）',
        'kp-yichao-283': '⚠cue「問下」對應 P0103：原文作「問：」（與科文合）；白話改譯作「答：」（按：原文此處當為「答」之誤）',
        'kp-yichao-295': '⚠本科自 P0112「問：若一時得三種戒者」起；P0110／P0111（僧祇律、真諦疏）非問語，屬 292「初通示五受」',
        'kp-yichao-305': '⚠底本科文作「標釋」，全書同類皆作「標章／標示／標舉」，疑訛',
        'kp-yichao-319': '⚠底本科文作「三歸」，本篇他處與正文（P0128）皆作「三語」',
        'kp-yichao-320': '⚠底本科文「八敬」如此，正文實為「其八戒者」（P0128）',
        'kp-yichao-351': '⚠提示字「十下」落在 P0145 末「十誦云：與無和尚人受戒」（語義屬上一科 350）；本科正文自 P0146「婆論云：先請和尚……不現前」起',
        'kp-yichao-356': '⚠底本作「不知」，正文作「和僧」（P0150）',
        'kp-yichao-372': '⚠底本科文「一義」疑為「以義／正義」之異（正文 P0002 作「今正論邊體」）',
        'kp-yichao-411': '⚠「六殺父母」「七殺父母」底本並存兩組，正文同為 P0021：411/412（六）與 414/415（七）填 HEAD；413/416 於段中「善見云」處切',
        'kp-yichao-413': '⚠本科自 P0021 段中「善見云」起；段首「第六第七殺父母難者」屬 411/412',
        'kp-yichao-416': '⚠本科自 P0021 段中「善見云」起（與 413 同切點）；段首「第六第七殺父母難者」屬 414/415',
        'kp-yichao-495': '⚠提示字「一下」底本如此，正文作「十一中」（P0063）',
        'kp-yichao-509': '⚠本科疑脫字：正文 P0002–P0003 以「漸（先後心起）」破「頓（兼犯二罪）」',
        'kp-yichao-512': '⚠提示字「此」在句中（第8字）；本科自 P0005 段首起',
        'kp-yichao-520': '⚠P0008 末句「法謂造房乞處分等是」無獨立子科，併入本科',
    },
    'nicao': {
        'kp-nicao-6': '⚠底本科名作「寫冶」，正文 P0004 作「窯冶」（寫為窯之訛）',
        'kp-nicao-10': '⚠cue「蓋大」異體失配：正文 P0005 作「葢大聖玄鑒」（葢＝蓋之異體），勿因字面不同而錯配',
        'kp-nicao-11': '⚠cue「阿難」在 P0006 段中；段首「正法理合千年度尼減其五百」十二字屬上一科 10（如來鑑機恐陷正法），本科自「阿難」起切',
        'kp-nicao-12': '⚠底本科名作「訛善」，正文 P0007 作「漸將訛替」（善為替之訛）',
        'kp-nicao-17': '⚠「篇目」標題行即 P0011；本科自 P0011 起（勿從 P0012 才起算）',
        'kp-nicao-36': '⚠「佛告」於 P0015～P0020 重出；本科（二明戒分）自 P0016 提舍尼戒起',
        'kp-nicao-52': '⚠P0011 段首「若廢體談名，名則有別。」為本科（52／53）總起句，應自 P0011 HEAD 起；勿只從 54 cue「言毗」處切而把總起句留給上一科',
        'kp-nicao-73': '⚠cue「言止」重出：P0020「所言止持者」（屬 72「初示二持」）與 P0022「言止犯者」；本科自 P0022 起',
        'kp-nicao-86': '⚠「第二」重出；本科指 P0005「第二立相者」',
        'kp-nicao-97': '⚠底本計數作「(二)」，實際下轄五節（初竪標～五解界）',
        'kp-nicao-104': '⚠底本科文作「唱相」，正文作「唱結」（P0020／P0030）',
        'kp-nicao-107': '⚠「上座問」重出（P0017/0032/0040/0044/0047）；本科在 P0032（結戒場羯磨）',
        'kp-nicao-110': '⚠「上座問」重出；本科在 P0040（結大界羯磨）',
        'kp-nicao-120': '⚠底本科文作「鳴稚」，正文作「鳴穉」（異體，P0001／P0002／P0006）',
        'kp-nicao-126': '⚠cue「(第二)」重出：本科指 P0007 段首「第二集僧者」；段中「第二、若自然界」屬 127/128',
        'kp-nicao-128': '⚠cue「(第二)」重出；此處指 P0007 段中「第二、若自然界……」，非段首「第二集僧者」（屬 126）',
        'kp-nicao-137': '⚠底本科文作「釋眾」，正文作「擇眾」（P0001／P0002）',
        'kp-nicao-138': '⚠底本計數作「(二)」，實際下轄三科（139／140／141）',
        'kp-nicao-141': '⚠cue「和尚」重出（P0004《僧祇》「和尚足十」）；本科自 P0005 末「和尚一人，不足受戒羯磨」起',
        'kp-nicao-167': '⚠cue「對眾」重出（P0002「對眾而說」）；本科正文為 P0007 段末短句「對眾法。」僅 3 漢字，起首片語可不足 4 字',
        'kp-nicao-170': '⚠底本科名「多坐多立」疑為「欲多坐少」之訛（正文 P0013 問「欲人多、坐人少」）；cue「(問欲)」與 162 重出，此處在 P0013',
        'kp-nicao-syn-0003': '⚠「(三)」第 3 子科「三流通○」為指廣佔位（已排除），本篇僅見 2 子科',
        'kp-nicao-syn-0005': '⚠「(二)」第 2 子科「二隨篇別解(三十)」在第 1 篇（syn-0006），本篇僅見初子科',
    },
    'xingshichao': {
        'kp-xingshichao-42': '⚠樹序雖在 43/44 前，本科正文（三十篇篇名，P0084 起）在 44「初敘意生起」（P0083「至於統其大綱……」）之後，依語義回指即可',
        'kp-xingshichao-44': '⚠正文（P0083「至於統其大綱……」）在 42 的篇名列舉（P0084 起）之前，樹序與正文順序交錯',
        'kp-xingshichao-65': '⚠底本科名「二一下位分別釋」之「位」可疑（對應 P0132「所以約開制……」、P0134「一以遮性往分」），底本如此',
        'kp-xingshichao-70': '⚠底本計數作「(三)」，實際下轄二科（71／72）',
        'kp-xingshichao-76': '⚠底本科名「二故下引分示」疑脫字（當作「引文分示」之類），底本如此',
        'kp-xingshichao-158': '⚠底本科名作「初正時」，與 159「二故下引證」對舉，應作「初正明／初正示」，底本如此',
        'kp-xingshichao-180': '⚠正文無「文」字；本科對應 P0286 起「所以更分者」',
        'kp-xingshichao-205': '⚠底本科名作「列標舉」，位於(三)之首，應作「初標舉」，底本如此',
        'kp-xingshichao-231': '⚠底本科名作「二列篇明」，應作「二列篇名」，底本如此',
        'kp-xingshichao-234': '⚠「初篇目」為篇題，篇題行在卷首 P0356「標宗顯德篇第一」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-268': '⚠底本科名作「初順戒住住」，與 322「二違戒滅法」對舉，應作「初順戒住法」，底本如此',
        'kp-xingshichao-334': '⚠底本科名作「初中今經」，正文 P0103 作「《中含》云」，應作「初中含經」，底本如此',
        'kp-xingshichao-349': '⚠「初篇目」為篇題，篇題行在卷首 P0357「集僧通局篇第二」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-407': '⚠底本提示字「簡下」如此；正文 P0060 起為「蘭若一界」',
        'kp-xingshichao-460': '⚠「初篇目」為篇題，篇題行在卷首 P0358「足數眾相篇第三」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-466': '⚠底本計數作「(二)」，實際下轄四科（467／507／524／534，對應正文「就中例四」）',
        'kp-xingshichao-573': '⚠「初篇目」為篇題，篇題行在卷首 P0359「受欲是非篇第四」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-578': '⚠底本科名作「初文章」，對應 P0001 標列三科，應作「初標章」，底本如此',
        'kp-xingshichao-612': '⚠P0034 末「《」與 P0036 首「五分》：」書名號跨段斷裂；切點不可切在《》中間',
        'kp-xingshichao-654': '⚠本科名「初古釋」與正文不符（P0080 為道宣正面依律答問，無引古說），底本如此',
        'kp-xingshichao-659': '⚠本科名「僧祗」用示旁，與同層 657「僧祇」（衤旁）不統一，底本如此',
        'kp-xingshichao-674': '⚠「初篇目」為篇題，篇題行在卷首 P0360「通辨羯磨篇第五」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-834': '⚠「初篇目」為篇題，篇題行在卷首 P0361「結界方法篇第六」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-1034': '⚠「初篇目」為篇題，篇題行在卷首 P0362「僧網大綱篇第七」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-1267': '⚠「初篇目」為篇題，篇題行在卷首 P0363「受戒緣集篇第八」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-1590': '⚠「初篇目」為篇題，篇題行在卷首 P0364「師資相攝篇第九」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-1769': '⚠「初篇目」為篇題，篇題行在卷首 P0365「說戒正儀篇第十」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-1934': '⚠「初篇目」為篇題，篇題行在卷首 P0366「安居策修篇第十一」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-2156': '⚠「初篇目」為篇題，篇題行在卷首 P0367「自恣宗要篇第十二」，本篇無對應段；與次科同列 P0001 起點即可',
        'kp-xingshichao-577': '⚠底本科名與 588 重名；正文 P0001 實為「初明其緣」',
        'kp-xingshichao-229': '⚠「(三)」第 3 子科（三隨篇釋）在第 1 篇，本篇僅見初標卷題、二列篇名',
        'kp-xingshichao-232': '⚠「(二)」第 2 子科（○二下十一篇別約四緣）在第 2 篇，本篇僅見初（標宗一篇）',
        'kp-xingshichao-syn-0001': '⚠「(三)」第 3 子科（三批記時處）在全書末篇，本篇僅見初、二兩子',
        'kp-xingshichao-syn-0012': '⚠「(三)」二中卷、三下卷子科在後面各篇，本篇僅見初上卷子科',
        'kp-xingshichao-syn-0013': '⚠「(四)」四子科跨篇（初集僧下三篇在本篇，餘三科在第 5～12 篇）',
        'kp-xingshichao-347': '⚠「(三)」第 2、3 子科分別是第 3 篇、第 4 篇的續接科分，本篇僅見初子科',
    },
}


def han_only(s):
    return re.sub(r'[^\u4e00-\u9fff]', '', s or '')


def han_count(s):
    return len(re.findall(r'[\u4e00-\u9fff]', s or ''))


def sha1(s):
    return hashlib.sha1((s or '').encode('utf-8')).hexdigest()


def strip_html_text(inner):
    s = SK.strip_inline(inner)
    s = re.sub(r'<br\s*/?>', '\n', s)
    return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def load_jsonl_segments(book):
    """回傳 han_index；seg_idx=0 表原本無 segments 欄位之單列。"""
    path = os.path.join(B, '定稿', book + '.jsonl')
    han_index = {}
    with io.open(path, encoding='utf-8') as f:
        for r_idx, line in enumerate(f):
            if not line.strip():
                continue
            r = json.loads(line)
            k = str(r['key'])
            segs = r.get('segments')
            if not segs:
                src = r.get('source') or ''
                dsp = r.get('display_source') or src
                tr = r.get('translation') or ''
                rec = {'row_order': r_idx, 'row_key': k, 'seg_idx': 0,
                       'source': src, 'display_source': dsp, 'translation': tr}
                han_index.setdefault(han_only(dsp), []).append(rec)
                if han_only(src) != han_only(dsp):
                    han_index.setdefault(han_only(src), []).append(rec)
            else:
                for si, s in enumerate(segs, 1):
                    src = s.get('source') or ''
                    dsp = s.get('display_source') or src
                    tr = s.get('translation') or ''
                    rec = {'row_order': r_idx, 'row_key': k, 'seg_idx': si,
                           'source': src, 'display_source': dsp, 'translation': tr}
                    han_index.setdefault(han_only(dsp), []).append(rec)
                    if han_only(src) != han_only(dsp):
                        han_index.setdefault(han_only(src), []).append(rec)
    return han_index


def load_chapter_pairs(book, cfg, stem, han_index, last_pos_ref):
    """讀單篇 HTML `.pair`（行事鈔以 `^ j\\b` 排除記文），精確映射至 jsonl segment。"""
    p = os.path.join(DOCS, cfg['dir'], stem + '.html')
    t = io.open(p, encoding='utf-8').read()
    i0 = t.find('<main id="main"')
    i1 = t.find('<div class="kp-pagebar"', i0)
    if i1 < 0:
        i1 = t.find('</main>', i0)
    body = t[i0:i1]
    out = []
    unmatched = []
    for ord_, c in enumerate(body.split('<div class="pair')[1:]):
        if cfg['stream'] == 'chao' and re.match(r'^ j\b', c[:16]):
            continue
        o = AX.first_div(c, 'o')
        if o is None:
            continue
        raw_o = re.sub(r'^【[^】]+】', '', strip_html_text(o)).strip()
        h = han_only(raw_o)
        idm = re.search(r'\bid="([^"]+)"', c[:140])
        html_id = idm.group(1) if idm else ''
        cands = han_index.get(h, [])
        chosen = None
        if len(cands) == 1:
            chosen = cands[0]
        elif len(cands) > 1:
            after = [x for x in cands if (x['row_order'], x['seg_idx']) >= last_pos_ref[0]]
            chosen = after[0] if after else cands[0]
        if chosen is None:
            unmatched.append((stem, ord_, html_id, raw_o[:40]))
            continue
        last_pos_ref[0] = (chosen['row_order'], chosen['seg_idx'])
        out.append({
            'stem': stem, 'ord': ord_, 'html_ord': ord_, 'html_id': html_id,
            'row_key': chosen['row_key'], 'seg_idx': chosen['seg_idx'],
            'source': chosen['source'], 'display_source': chosen['display_source'],
            'translation': chosen['translation'],
            'src_sha1': sha1(chosen['source']),
            'tr_sha1': sha1(chosen['translation']),
            'han': han_count(chosen['source']) + han_count(chosen['translation']),
        })
    return out, unmatched


def flatten_kepan_tree(book, kepan_json, align_rows, overrides):
    """依原典科判樹 DFS 展開全部節點（樹完整），回傳 (kp_rows, excluded, n_syn)。

    - 對得上 align 列者：`_aid`/`stem` 原樣取自 align_rows；
    - 對不上者（kepan_align 未列的結構母科，含 `○…` 續接科）：合成代號
      `kp-<book>-syn-NNNN`（DFS 序，穩定），stem 繼承首個對齊子孫；
    - `…○` 結尾且無子之「指廣佔位」葉科排除出配對清單並記入 excluded
      （原資料與 kepan.html 的 _aid 全保留）；
    - overrides 的 `stem` 鍵為人工覆核歸正，最後套用。
    """
    by_path = {r['path']: r for r in align_rows}
    rows, excluded = [], {}
    syn_n = [0]
    ov = DEPTH_OVERRIDES.get(book, {})

    def dfs(ns, parent_path, depth):
        for i, n in enumerate(ns):
            p = ('%s/%d' % (parent_path, i)) if parent_path else n['id']
            dd = depth + ov.get(p, 0)
            t = n.get('t', '')
            has_ch = bool(n.get('c'))
            ar = by_path.get(p)
            if ar is not None:
                rows.append({'_aid': ar['_aid'], 'path': p, 't': t, 'depth': dd,
                             'stem': ar['stem'], 'has_ch': has_ch, 'syn': False})
            else:
                syn_n[0] += 1
                rows.append({'_aid': 'kp-%s-syn-%04d' % (book, syn_n[0]), 'path': p, 't': t,
                             'depth': dd, 'stem': None, 'has_ch': has_ch, 'syn': True})
            dfs(n.get('c') or [], p, dd + 1)

    dfs(kepan_json['roots'], '', 0)

    final = []
    for r in rows:
        if (r['t'] or '').rstrip().endswith('○') and not r['has_ch']:
            excluded[r['_aid']] = r['t']
        else:
            final.append(r)

    unresolved = []
    # overrides 的 stem 歸正須先於 syn 繼承套用，否則合成母科會繼承歸正前的
    # 舊 stem（x012 syn-0011、x013 syn-0012 曾因此與子科 p001 交錯而驗證失敗）。
    for r in final:
        v = overrides.get(r['_aid'])
        if v and v.get('stem'):
            r['stem'] = v['stem']
    for idx, r in enumerate(final):
        if r['stem'] is not None:
            continue
        j = idx + 1
        st = None
        while j < len(final) and final[j]['depth'] > r['depth']:
            if final[j]['stem'] is not None:
                st = final[j]['stem']
                break
            j += 1
        if st is None:
            unresolved.append(r)
        else:
            r['stem'] = st
    if unresolved:
        for r in unresolved:
            if r['has_ch']:
                sys.exit('ERROR: 結構母科無可繼承 stem（且有子科）：%s「%s」' % (r['_aid'], r['t'][:20]))
            excluded[r['_aid']] = r['t']   # 無子無正文的空佔位節點（如尼鈔 ○五提舍 等 4 個根）
        uids = {r['_aid'] for r in unresolved}
        final = [r for r in final if r['_aid'] not in uids]
    return final, excluded, syn_n[0]


def verify_stem_grouping(kp_rows, cfg):
    """科→篇歸屬硬驗證（不過即中止）：block 唯一 stem；跨篇 block 限相鄰兩篇、
    樹序先 A 後 B（單一轉換點）；全書樹序逐科 stem 單調；篇覆蓋完整。
    回傳 {stem: [rows...]}。"""
    mixed_ok = cfg['mixed_ok']
    by_block = {}
    for r in kp_rows:
        by_block.setdefault(r['path'].split('/')[0], []).append(r)

    bad, notes = [], []
    for bid, rows in by_block.items():
        stems = [r['stem'] for r in rows]
        if len(set(stems)) == 1:
            continue
        if bid not in mixed_ok:
            bad.append('block %s 跨 %d 篇：%s' % (bid, len(set(stems)), sorted(set(stems))))
            continue
        uniq = sorted(set(stems))
        if len(uniq) != 2:
            bad.append('跨篇 block %s 涉 %d 篇：%s' % (bid, len(uniq), uniq))
            continue
        sA, sB = uniq
        if int(sB[1:]) != int(sA[1:]) + 1:
            bad.append('跨篇 block %s 兩篇不相鄰：%s → %s' % (bid, sA, sB))
            continue
        if stems != [sA] * stems.count(sA) + [sB] * stems.count(sB):
            bad.append('跨篇 block %s 樹序 A/B 交錯' % bid)
            continue
        cut = rows[stems.count(sA)]
        notes.append('跨篇 block %s 於 %s（%s「%s」）切入 %s'
                     % (bid, cut['_aid'], cut['path'], cut['t'][:16], sB))
    if bad:
        sys.exit('ERROR: 科→篇歸屬驗證失敗（不猜測、不硬切，請回查科判源檔）：\n  ' + '\n  '.join(bad))
    for n in notes:
        print('  [結構切分] %s' % n)

    seq = [r['stem'] for r in kp_rows]
    drops = [(i, seq[i - 1], seq[i]) for i in range(1, len(seq)) if seq[i] < seq[i - 1]]
    if drops:
        r0 = kp_rows[drops[0][0] - 1]
        r1 = kp_rows[drops[0][0]]
        sys.exit('ERROR: 科判樹序 stem 倒退 @ %s(%s,%s)：%s → %s'
                 % (r1['_aid'], r1['path'], r1['t'][:20], drops[0][1], drops[0][2]))

    got = sorted(set(seq))
    want = ['p%03d' % i for i in range(1, cfg['chapters'] + 1)]
    if got != want:
        sys.exit('ERROR: 篇覆蓋不完整：缺 %s 多 %s' % (sorted(set(want) - set(got)), sorted(set(got) - set(want))))

    groups = {s: [] for s in want}
    for r in kp_rows:
        groups[r['stem']].append(r)
    return groups


def format_file(book, cfg, stem, label, kp_rows, pairs, post_clamp_paths):
    aid0 = 'kp-%s-573' % book
    lines = [(PROMPT_HEADER % (cfg['title'], label, aid0, aid0, aid0, aid0, aid0)).rstrip(), '']
    lines.append('=== 【待配科判】（共 %d 科，依科判樹順序） ===' % len(kp_rows))
    base = min(r['depth'] for r in kp_rows) if kp_rows else 0
    notes = NOTES.get(book, {})
    for r in kp_rows:
        indent = '  ' * max(0, r['depth'] - base)
        tags = []
        if r['has_ch']:
            tags.append('(母科)')
        if r['path'] in post_clamp_paths:
            tags.append('(跨枝例外：正文在篇末)')
        tag_s = (' ' + ' '.join(tags)) if tags else ''
        note = notes.get(r['_aid'])
        note_s = ('  ' + note) if note else ''
        lines.append('[%s] %s%s%s%s' % (r['_aid'], indent, r['t'], tag_s, note_s))
    lines.append('')
    lines.append('=== 【正文段落】（共 %d 段，P 編號即篇內真實段號） ===' % len(pairs))
    for p in pairs:
        marks = []
        if p['stem'] == VERSION_INFO_MARK_STEM and p['ord'] in VERSION_INFO_MARK_ORDS:
            marks.append('（版本資訊，無對應科判）')
        m = NO_MATCH_PARAS.get((book, p['stem'], p['ord']))
        if m:
            marks.append(m)
        lines.append('[P%04d]%s' % (p['ord'], ''.join(marks)))
        lines.append('原文：%s' % p['source'].replace('\n', ' '))
        lines.append('白話：%s' % p['translation'].replace('\n', ' '))
        lines.append('')
    return '\n'.join(lines).rstrip() + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    ap.add_argument('--out', default='', help='輸出資料夾（非 dry-run 必填）')
    ap.add_argument('--only', default='', help='僅產生指定 stem（逗號分隔；dry-run 摘要同樣過濾）')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    cfg = BOOKS[a.book]
    if not a.dry_run and not a.out:
        ap.error('非 --dry-run 時必須指定 --out')

    han_index = load_jsonl_segments(a.book)
    align_rows = json.load(io.open(os.path.join(B, '定稿', a.book + '_kepan_align.json'), encoding='utf-8'))
    kepan_json = json.load(io.open(os.path.join(B, '定稿', a.book + '_kepan.json'), encoding='utf-8'))
    ov_path = os.path.join(B, '定稿', a.book + '_kepan_overrides.json')
    overrides = json.load(io.open(ov_path, encoding='utf-8')) if os.path.exists(ov_path) else {}
    post_clamp_paths = {k for k, v in overrides.items() if v.get('post_clamp')}

    all_kp, excluded, n_syn = flatten_kepan_tree(a.book, kepan_json, align_rows, overrides)
    groups = verify_stem_grouping(all_kp, cfg)

    # 正文段落：逐篇精確映射（0 未對應強制中止）
    pairs_by_stem = {}
    all_unmatched = []
    last_pos_ref = [(-1, -1)]
    pm = json.load(io.open(os.path.join(DOCS, 'pian_volume_map.json'), encoding='utf-8'))
    labels = {e['stem']: e.get('label', '') for e in pm['yichao' if a.book == 'yichao' else ('nicao' if a.book == 'nicao' else 'hebian')]}
    for ci in range(1, cfg['chapters'] + 1):
        stem = 'p%03d' % ci
        pairs, unm = load_chapter_pairs(a.book, cfg, stem, han_index, last_pos_ref)
        all_unmatched.extend(unm)
        pairs_by_stem[stem] = pairs
    if all_unmatched:
        print('ERROR: %d HTML .pair 無法對應定稿 jsonl：' % len(all_unmatched), all_unmatched[:10], file=sys.stderr)
        sys.exit(1)

    only = {x.strip() for x in a.only.split(',') if x.strip()} if a.only else None
    stems = [s for s in ['p%03d' % i for i in range(1, cfg['chapters'] + 1)] if not only or s in only]

    out_dir = os.path.join(B, a.out) if a.out else ''
    if not a.dry_run:
        os.makedirs(out_dir, exist_ok=True)
        for fn in sorted(os.listdir(out_dir)):
            if fn.endswith('.txt'):
                os.remove(os.path.join(out_dir, fn))

    total_aids = total_pairs = 0
    manifest_batches = []
    # 檔名前綴＝篇號（label「第N篇」；卷首 00），與篇名對齊，
    # 避免舊版「seq 含卷首」造成檔名 14 實為第13篇的錯位（2027-01-01 修）。
    # 同篇多檔（行事鈔第14篇隨戒釋相（一）～（四））加子號 -1..-4。
    _cnt, _seen, name_of = {}, {}, {}
    for s in sorted(labels):
        m = re.match(r'第(\d+)篇', labels[s])
        if m:
            _cnt[m.group(1)] = _cnt.get(m.group(1), 0) + 1
    for s in sorted(labels):
        m = re.match(r'第(\d+)篇', labels[s])
        if not m:
            name_of[s] = '00'
        elif _cnt[m.group(1)] > 1:
            _seen[m.group(1)] = _seen.get(m.group(1), 0) + 1
            name_of[s] = '%02d-%d' % (int(m.group(1)), _seen[m.group(1)])
        else:
            name_of[s] = '%02d' % int(m.group(1))
    for stem in stems:
        kp_rows = groups[stem]
        pairs = pairs_by_stem[stem]
        fn = '%s_%s_%s.txt' % (a.book, name_of.get(stem, '00'), stem)
        aids = [r['_aid'] for r in kp_rows]
        total_aids += len(aids)
        total_pairs += len(pairs)
        bh = sum(p['han'] for p in pairs)
        if a.dry_run:
            print('  %s  pairs=%d  kp=%d  han=%d  %s'
                  % (fn, len(pairs), len(kp_rows), bh, labels.get(stem, '')))
        else:
            txt = format_file(a.book, cfg, stem, labels.get(stem, ''), kp_rows, pairs, post_clamp_paths)
            io.open(os.path.join(out_dir, fn), 'w', encoding='utf-8', newline='\n').write(txt)
        manifest_batches.append({
            'file': fn,
            'stem': stem,
            'part': 1,
            'total_parts': 1,
            'aids': aids,
            'post_clamp_aids': [r['_aid'] for r in kp_rows if r['path'] in post_clamp_paths],
            'pairs': [
                {
                    'ord': p['ord'],
                    'stem': p['stem'],
                    'html_ord': p['html_ord'],
                    'html_id': p['html_id'],
                    'row_key': p['row_key'],
                    'seg_idx': p['seg_idx'],
                    'src_sha1': p['src_sha1'],
                    'tr_sha1': p['tr_sha1'],
                    'overlap': False,
                }
                for p in pairs
            ],
        })

    if not a.dry_run:
        mf = {
            'book': a.book,
            'mode': 'per_stem',
            'date': datetime.date.today().isoformat(),
            'only': sorted(only) if only else None,
            'total_batches': len(manifest_batches),
            'total_aids': total_aids,
            'excluded_aids': excluded,
            'syn_aids_total': n_syn,
            'full_book': (only is None and total_aids == len(all_kp)),
            'batches': manifest_batches,
        }
        io.open(os.path.join(out_dir, 'manifest.json'), 'w', encoding='utf-8', newline='\n').write(
            json.dumps(mf, ensure_ascii=False, indent=1) + '\n')
        print('%s 材料已產出：%d 篇檔、%d 科（含結構母科合成 %d 科）、%d 段（0 未對應；排除指廣佔位 %d 科，每篇一檔、未切批）→ %s'
              % (a.book, len(manifest_batches), total_aids, n_syn, total_pairs, len(excluded), a.out))
    else:
        print('%s dry-run：%d 篇檔、%d 科（含結構母科合成 %d 科）、%d 段（0 未對應；排除指廣佔位 %d 科）'
              % (a.book, len(manifest_batches), total_aids, n_syn, total_pairs, len(excluded)))


# 2027-01-01 依模型回覆的 `#` 材料問題備註補入（nicao 30、yichao 5、xingshichao 58）。
_NOTES_ADD = {
    'nicao': {
        'kp-nicao-1270': '⚠P0005 原文段首夾註「〔乃至大小食處。〕」屬前段續文，白話已移置段末（白話段首即「客比丘領受房舍」），故 NO_SPLIT',
        'kp-nicao-1480': '⚠科判引字作「(今之)」，正文作「今立法者」（「之」疑為「立」之形訛）',
        'kp-nicao-1516': '⚠科判引字作「(五分)」；正文 P0024–P0026 前半屬「四大小洗漱」（「此律云」起），「《五分》云」在 P0026 段中，疑引字誤記',
        'kp-nicao-syn-0046': '⚠P0043–P0045 為附錄 No. 724-B 永雅貞享元年《䟦比丘尼鈔後》；原典「○三流通」貞觀十九年迴向偈（稽首／自惟／蠶綠）本檔從略，暫配 P0043',
        'kp-nicao-1311': '⚠科判引字作「(若行)」，正文作「若外客僧尼」（「行」疑「外」之誤）',
        'kp-nicao-1368': '⚠P0094 白話略去段首「〔三說〕」，白話無法中切（NO_SPLIT）',
        'kp-nicao-1370': '⚠P0098 白話略去段首「〔三說〕」，白話無法中切（NO_SPLIT）',
        'kp-nicao-1384': '⚠科判引字作「(懺己)」，正文作「懺已」；又白話略去段首「〔三說〕」，故 NO_SPLIT',
        'kp-nicao-1394': '⚠P0121「今先對故作重者…」置於 P0120「若獨頭吉羅…」與 P0122–P0123 問答之間；「三問答」依引字對齊 P0122',
        'kp-nicao-1198': '⚠科文引字作「(初若)」，正文實作「若初受藥忘不說淨者」（「初若」疑「若初」之倒）',
        'kp-nicao-1256': '⚠原註「〔準此經文…〕」原文位於 P0057 段首、白話移置段末，白話「《四分律》說」居段首無法中切（NO_SPLIT）',
        'kp-nicao-syn-0037': '⚠P0000 為作者題署「終南山沙門釋道宣述」，無對應科判，故自 P0001 篇名起配',
        'kp-nicao-1131': '⚠原註「〔準此…〕」原文位於「若大界內」之前、白話移置段末',
        'kp-nicao-560': '⚠原註「〔和南，此云度我。〕」原文位於 P0046 前半、白話移置段末',
        'kp-nicao-561': '⚠原註「〔亦云五體投地。〕」原文位於 P0047 前半、白話移置段末',
        'kp-nicao-571': '⚠科文引字作「(闕何)」，正文實作「問：「何故」（「闕」疑「問」之訛）',
        'kp-nicao-1149': '⚠科文引字作「(一離)」，正文實作「一、籬牆不周淨」（「離」為「籬」之通假／訛字）',
        'kp-nicao-1168': '⚠科文引字作「(盤緣)」，正文實作「槃緣」；原註「〔餘皆例爾〕」原文在「槃緣」之前、白話移置段末',
        'kp-nicao-257': '⚠P0010 原文段首「〔三說〕」屬上段 P0009 末（白話併入 P0009 末），白話 P0010 段首即「問：」，故 NO_SPLIT',
        'kp-nicao-279': '⚠P0077 原文段首「〔已下正問遮難一同前威儀師說〕」屬前科「九問難」，白話移至段尾，白話段首即「第十、正受戒」，故 NO_SPLIT',
        'kp-nicao-283': '⚠科判引字「(知是)」疑為「如是」之訛（P0089 段首「如是誡已，然後白云」）',
        'kp-nicao-289': '⚠科判標數「(二)」疑為「(十)」之訛（下轄一問至十問共十科）',
        'kp-nicao-364': '⚠P0002 白話「現在先說明展轉淨施的作法」接於逗號之後，無句界，故 NO_SPLIT',
        'kp-nicao-414': '⚠P0000「終南山沙門釋　道宣　述」為題署，非科判正文，故自 P0001 起配',
        'kp-nicao-425': '⚠科判引字「(故五)」，正文 P0010 段首作「五分云」，無「故」字',
        'kp-nicao-176': '⚠底本計數作「(二)」，實際下轄十門（初釋名～十自恣）',
        'kp-nicao-182': '⚠科判引字作「清淨」，正文作「《清信士度人經》」',
        'kp-nicao-198': '⚠科判引字作「第二」，疑為「第七」之訛（正文作「第七說戒者」）',
        'kp-nicao-207': '⚠科名「五人已下」疑有訛（與下科「四人已下」相對，正文稱「五德尼」非人數）',
    },
    'yichao': {
        'kp-yichao-1926': '⚠科判「二定證異」之「證」疑為「體」之訛（正文作「第二定體異者」）',
        'kp-yichao-1932': '⚠科判「二問前少異」之「問」疑為「同」之訛（正文作「第二解五名四體少異」）',
        'kp-yichao-2029': '⚠科判標「(二)」但實有四子科（2030～2033），疑為「(四)」之訛',
        'kp-yichao-2062': '⚠科判「初言謬」之「謬」疑為「諍」之訛',
        'kp-yichao-2130': '⚠正文 P0025～P0030 為附錄〈新羅國寄還書〉與〈唐法寶律師批〉，無對應科判，故不予配對',
    },
    'xingshichao': {
        'kp-xingshichao-381': '⚠P0035 原文首「〔云云〕」承前段 P0033 智興感應事略，白話已括註於 P0033 末；本段正文自「世有濫用知鐘者」起',
        'kp-xingshichao-540': '⚠P0088 原文括註「（謂同一界住，相中有乖〔大正藏舊作「華」〕，不同僧法，故云別眾也）」重複出現兩次',
        'kp-xingshichao-551': '⚠P0098 原文括註「（淨僧睡定，身不至僧，亦不足也）」重複出現兩次',
        'kp-xingshichao-738': '⚠底本科名作「初通問」，對應 P0076 實為通論非相（疑「通明」之訛）',
        'kp-xingshichao-933': '⚠二番羯磨起首與前單白前 15 漢字相同，起首片語延伸至「僧今」（17 字）確保唯一',
        'kp-xingshichao-947': '⚠CBETA 原文 P0097 與 P0100 間缺〈結界圖〉獨立段（P0098–P0099 空缺）；白話將〈結界圖〉示意補入 P0097 白話，且漏譯 P0097 原文後半「今行事漠落…方應遂事」，故 946／947 無獨立原文段，與 948／949 同列 P0100 起點',
        'kp-xingshichao-970': '⚠二番羯磨起首與前單白前 15 漢字相同，起首片語延伸至「僧今」（17 字）確保唯一',
        'kp-xingshichao-637': '⚠科名 636 作「二十八人」，P0062 原文作「二十七種」（實列 18+7+3=28，P0066 白話已註明異說）',
        'kp-xingshichao-1175': '⚠科判標「(四)」，實列直屬子科二條（初分章、二初下引釋）',
        'kp-xingshichao-1621': '⚠科判標「(二)」，實列直屬子科三條（初總標、二四下列示、三前下通簡）',
        'kp-xingshichao-1666': '⚠白話句首書名《薩婆多部毘尼摩得勒伽論》11 漢字，為免切在《》中間保留全稱',
        'kp-xingshichao-1932': '⚠原文「律無明斷。」位於 P0196 段末，白話對應句移至 P0198 段首，故 NO_SPLIT',
        'kp-xingshichao-1380': '⚠科判母科標「(二)」，實際含三子科（1381～1383）',
        'kp-xingshichao-1467': '⚠科判母科標「(三)」，實際含七種遮（1468～1486）',
        'kp-xingshichao-1539': '⚠底本無引號，此科引字「此下」起於 P0296「此是初羯磨」；現代標點將羯磨文置於「…」內，切點在後引號前五字處',
        'kp-xingshichao-1541': '⚠原文「告受者言」與白話「告訴受戒者說」皆為逗號後子句起點',
        'kp-xingshichao-6525': '⚠正文段落未收錄篇目標題段（自 P0001 正文起），暫與首段對齊',
        'kp-xingshichao-6561': '⚠科判標記為「(二)」，實際下轄三子科（6562～6564）',
        'kp-xingshichao-6593': '⚠科判標記為「(二)」，實際下轄三子科（6594、6595、6602）',
        'kp-xingshichao-6600': '⚠P0102 白話段首誤帶入上段 P0100 夾註結尾「〕。」',
        'kp-xingshichao-6610': '⚠正文段落未收錄篇目標題段（自 P0001 正文起），暫與首段對齊',
        'kp-xingshichao-6651': '⚠科判「施繞法」底本作「施」，依《資持記》為「旋繞法」之訛異',
        'kp-xingshichao-6735': '⚠正文段落未收錄篇目標題段（自 P0001 正文起），暫與首段對齊',
        'kp-xingshichao-6078': '⚠正文未收錄篇題段（無 P0000），依順序對齊首段 P0001',
        'kp-xingshichao-6089': '⚠科文「持下」之「持」疑為「時」之訛，正文 P0007 起首作「時藥有二」',
        'kp-xingshichao-6180': '⚠科文「在加」之「在」疑為「正」之訛，正文 P0107 作「三加法中」',
        'kp-xingshichao-6367': '⚠原文「口法亦爾。」位於 P0331 段末，白話對應句移置 P0333 段首，故 P0331 白話無法切分',
        'kp-xingshichao-6393': '⚠正文未收錄篇題段（無 P0000），依順序對齊首段 P0001',
        'kp-xingshichao-6460': '⚠正文未收錄篇題段（無 P0000），依順序對齊首段 P0001',
        'kp-xingshichao-syn-0240': '⚠科文標題「第三十四」係「第二十四」之訛',
        'kp-xingshichao-6830': '⚠本檔未含篇目段落（P0000 缺），暫對齊 P0001',
        'kp-xingshichao-6929': '⚠本檔未含篇目段落（P0000 缺），暫對齊 P0001',
        'kp-xingshichao-6962': '⚠本檔未含篇目段落（P0000 缺），暫對齊 P0001',
        'kp-xingshichao-7412': '⚠本檔未含篇目段落（P0000 缺），暫對齊 P0001',
        'kp-xingshichao-7432': '⚠科文「二四下正釋(二)」之「(二)」底本誤，實分三科（初羯磨、二四下所被、三僧下與欲）',
        'kp-xingshichao-root-x257': '⚠本科為全書末附標〈批文〉，本檔正文僅至第30篇末（P0065），未含批文段落，暫併繫末段切點',
        'kp-xingshichao-7030': '⚠正文未收錄篇目行，併對齊首段 P0001',
        'kp-xingshichao-7113': '⚠白話片語為完整書名《目連問戒律中五百輕重事》（11 漢字），為免切在《》中間保留全稱',
        'kp-xingshichao-7265': '⚠正文未收錄篇目行，併對齊首段 P0001',
        'kp-xingshichao-7381': '⚠P0117 開首「四越界，犯。」仍屬 7380「初列釋四緣」，故自「昔云」處拆段',
        'kp-xingshichao-1962': '⚠P0023 白話段尾多出「最初的四月十六日這一天是「前安居」」，對應原文在 P0025 段首「初四月十六日是前安居；」（跨段錯譯，依原文配至 P0025 HEAD）',
        'kp-xingshichao-2173': '⚠白話「先說明「時節」：」前為逗號而非句首，依規填 NO_SPLIT',
        'kp-xingshichao-2199': '⚠科文作「(二)」，實際下轄三子科（2200～2202）',
        'kp-xingshichao-2229': '⚠科判樹中本條縮排於 2228 之下，實為與 2228 並列之第三子科（三若下僧數具缺），語義配至 P0076 HEAD',
        'kp-xingshichao-2237': '⚠科文「上下」疑為「大下」之訛，對應 P0082「大眾良久默然，上座勅尼云」',
        'kp-xingshichao-2259': '⚠科文「二二下」疑為「二四下」之訛，對應 P0110「四人已下，至對首法」',
        'kp-xingshichao-2358': '⚠本篇篇題已列於卷首 P0001「二列篇目」，P0008 前無獨立篇題行，故與次科同列 P0008 HEAD',
        'kp-xingshichao-5482': '⚠底本 P0017 後未重列篇題「二衣總別篇第十七」（僅見於 P0004 篇目表），暫繫 P0018 首',
        'kp-xingshichao-5631': '⚠科判縮排誤將 5632–5637 收為子科，實與 5631 同為 5630 下四平列子科（初淨法和合、二補浣之法、三所須之具、四補治之意）',
        'kp-xingshichao-5762': '⚠P0328 末尾「次明合說進不」以下於待配科判未單列子科，故併入 5762',
        'kp-xingshichao-5770': '⚠正文 P0335 至 P0337 間缺 P0336，未見獨立「總標」句（P0337 直入「對面展轉者」），故與 5771、5772 同繫 P0337',
        'kp-xingshichao-5879': '⚠P0455 白話句首「一、「人與物都在現場（人物俱現）」」（12 漢字），無法於 4～10 漢字切出完整且不破引號之片語，故 NO_SPLIT',
        'kp-xingshichao-4754': '⚠本篇正文缺獨立篇名段（P0000 未列，自 P0002 注語起），暫附 P0002 段首',
        'kp-xingshichao-4852': '⚠科文標「(二)」，實際含三子科（就心、對行、止犯）',
        'kp-xingshichao-4868': '⚠科文引字作「不下」，正文此處為「如要心可學境上」（疑引字訛異或版本不同）',
        'kp-xingshichao-5145': '⚠本篇正文缺獨立篇名段（P0000 未列），暫附 P0001 段首',
        'kp-xingshichao-5172': '⚠科文標「(四)」，下方僅列二子科（兩懺對根不同、二眾緣修各異）',
        'kp-xingshichao-5199': '⚠科文標「(二)」，實際含三子科（奪行、入眾、重犯）',
    },
}
for _b, _d in _NOTES_ADD.items():
    NOTES.setdefault(_b, {}).update(_d)
_NOTES_ADD2 = {'yichao': {'kp-yichao-226': '⚠P0066「多論云……然佛不為人作師」無前屬子科，作為本科開端，接 P0067–P0068 問答', 'kp-yichao-252': '⚠P0089「三語不通外凡」無獨立子科，併入本科'}, 'xingshichao': {'kp-xingshichao-3826': '⚠P0001前缺「五九十單提」總標篇目之正文段落（疑P0000未收入本檔），暫配P0001。', 'kp-xingshichao-3829': '⚠P0001前缺「小妄語戒一」標名之正文段落（疑P0000未收入本檔），暫配P0001。', 'kp-xingshichao-syn-0136': '⚠科文作「與尼衣戒」，與第二十四重名；正文P0307作「與非親尼作衣戒二十五」。', 'kp-xingshichao-4170': '⚠正文P0438將第四「道行」、第五「船行」合釋為「道船二行為四五二緣者」，故與kp-xingshichao-4169同配P0438。', 'kp-xingshichao-4183': '⚠本檔正文止於P0456「取歸婦賈客食戒三十四」，後續「二五下列緣」之正文段落缺漏，暫配P0456。', 'kp-xingshichao-syn-0146': '⚠正文 P0001 為前篇第三十四戒之末段（五緣……），本篇待配科判無對應項。', 'kp-xingshichao-syn-0170': '⚠P0331 原文段首重出 P0329 末之夾注「〔準此，今官不許私度，在道行有衣鉢自藏，應不犯持罪也〕。」，白話未重複翻譯該句，故標記 NO_SPLIT。', 'kp-xingshichao-root-x209': '⚠本檔正文至 P0747（四自下明結略）即止，無「○八七滅諍法(欠科)」對應正文，暫繫於末段 P0747。', 'kp-xingshichao-2557': '⚠正文段落自 P0002（篇題下夾注）起，缺篇題「隨戒釋相篇第十四」本行，故 kp-xingshichao-syn-0053、2556、2557 暫共置 P0002 | HEAD | HEAD。', 'kp-xingshichao-2646': '⚠科文「四僧受初緣」疑為「初僧受初緣」之訛（與下條「二比下尼受初緣」對舉）。', 'kp-xingshichao-2797': '⚠科文「二集下別釋」之「集」疑為「準」之訛，P0300 原文作「準《薩婆多》云」。', 'kp-xingshichao-2854': '⚠P0361 原文首殘留 P0359 末重出夾注「〔乃至下篇，同犯吉羅〕」，白話已略去，故對齊 P0361 | HEAD | HEAD。', 'kp-xingshichao-2864': '⚠本檔僅含四波羅夷，無七滅諍篇正文；科判樹中此條標「(欠科)」且誤插於淫戒與盜戒之間，暫置前條段落 P0361 | HEAD | HEAD。', 'kp-xingshichao-2887': '⚠P0379 原文首殘留 P0377 末重出夾注「〔並謂不依佛教，師心冥犯大罪〕。」，白話已略去，故對齊 P0379 | HEAD | HEAD。', 'kp-xingshichao-2985': '⚠科文「四二物互」當係「四一一物互」之訛（P0441 作「四一一物互」，P0505 作「四隨相物中自互」）。', 'kp-xingshichao-syn-0067': '⚠P0709 原文首殘留 P0707 末重出夾注「〔謂目所不見，心所不意，共舉重物，乘高履危之類〕。」，白話已略去，故對齊 P0709 | HEAD | HEAD。', 'kp-xingshichao-3181': '⚠科判題作「二善下引他部別釋第三(四)」，依下文 P0036–P0042 文義所釋係第四緣「身相觸」，「第三」疑為「第四」之訛。', 'kp-xingshichao-3390': '⚠科判題作「初昔下憑論斥古」，疑係誤複製自 kp-xingshichao-3384；此處隸屬「三律下緣差(二)」，依文義對齊 P0294（奪失）。', 'kp-xingshichao-3391': '⚠科判題作「二上下準義釋通」，疑係誤複製自 kp-xingshichao-3385；此處隸屬「三律下緣差(二)」，依文義對齊 P0296（取著）。'}}
for _b, _d in _NOTES_ADD2.items():
    NOTES.setdefault(_b, {}).update(_d)
_NOTES_ADD3 = {
    'nicao': {
        'kp-nicao-597': '⚠科判名「初殺戒委明」疑為「初盜戒委明」之訛（P0003起皆明盜戒）。',
        'kp-nicao-636': '⚠科判引字「(摩訶)」疑為「(摩觸)」之訛（P0040起首為「摩觸戒」）。',
        'kp-nicao-732': '⚠科判名「八釜護」疑為「八釜鑊」之訛（P0100起首為「第八、銅鐵釜鑊者」）。',
        'kp-nicao-743': '⚠科判名「五迴僧僧」疑為「五迴僧物」或「五迴入己」之訛（P0122為「迴僧物入己戒」）。',
        'kp-nicao-755': '⚠科判引字「(過畜)」與P0125起首「畜長鉢戒」不符，疑異本或訛字。',
        'kp-nicao-syn-0032': '⚠科判名「○四單提奪」疑衍「奪」字（P0127為「第四篇一百七十八波逸提」）。',
        'kp-nicao-896': '⚠母科子目數標「(二)」，實際下轄四子科（初示收舉、二明捨遺、三顯伏藏、四彰取受），疑為「(四)」之訛。',
        'kp-nicao-993': '⚠科判名「七十自妨績」疑為「七十自紡績」之訛（P0210為「自手紡績戒」）。',
        'kp-nicao-1090': '⚠P0245至P0248（提舍尼、眾學戒、七滅諍及篇末總結）未列於本次【待配科判】之中。',
    },
    'yichao': {
        'kp-yichao-695': '⚠科名「初敘門」疑為「初敘問」之訛字',
        'kp-yichao-713': '⚠P0037 原文「破羯磨僧墮阿鼻一劫受」疑脫「不」字（白話按語已說明）',
        'kp-yichao-749': '⚠科名標「(二)」，實際轄下有「初」「二」「三」共三科（kp-yichao-750、753、756）',
        'kp-yichao-1017': '⚠正文 P0000 僅有卷題「四分律拾毗尼義鈔卷中之一」，闕撰號文字，暫附於 P0000',
        'kp-yichao-1023': '⚠科名「初先分遮往」疑為「初先分遮性」之訛字',
        'kp-yichao-1103': '⚠科名標「(二)」，實際轄下有「初」「二」「三」共三科（kp-yichao-1104、1105、1106）',
        'kp-yichao-1114': '⚠科名「初約餘人造房門」疑為「初約餘人造房問／難」之訛字',
        'kp-yichao-1174': '⚠P0068 為問答「強與」與「不得強逼令懺」並以「廣如八卷」收束本篇，配予「六結文」',
    },
}
for _b, _d in _NOTES_ADD3.items():
    NOTES.setdefault(_b, {}).update(_d)


if __name__ == '__main__':
    main()
