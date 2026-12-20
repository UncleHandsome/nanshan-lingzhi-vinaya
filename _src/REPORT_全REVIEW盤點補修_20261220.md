# 全部 REVIEW 完整盤點與補修報告（2026-12-20）

## 緣起
使用者質疑「全部都處理完了嗎？上面很多回 review」。因此建立完整盤點機制，不再靠印象。

## 盤點方法
- `yf57_audit_all_reviews_20261220.py`：讀取全部 42 個 `_REVIEW_batch_*.txt` 與 27 個 `_REVIEW_new_*.txt`（含 UTF-8 智利終端亂碼檔，Python 讀取正常），提取「誤作/誤植/印成」與「X→Y」替換對，對照六書定稿。
- 逐一讀取所有 REVIEW 的明確修改指示（263 行），建立錯字對照表。
- `yf58_audit_specific_typos.py`：約 150 組「錯字→正字」精確短語，逐項對照現行定稿。
- 結果：先前輪次（yf32–yf54）已修約 90%，但仍有約 20–30 個具體錯字散落在 **yeshu（業疏）、yichao（義鈔）、nicao（尼鈔）、jieshu、xingshichao、zhichi** 未處理。

## 補修（yf59，21 列）
底本保護規則：jieshu/yeshu 的 `source` 漢字受 canonical_guard 底本比對 → 改 `display_source`＋`translation`；其餘四書 source 不受比對 → 改 source＋display_source＋translation。

| 書 | key | 修正 | REVIEW 依據 |
|---|---|---|---|
| zhichi | 11789 | 一棵神→一棵樹神 | batch39 |
| zhichi | 6024 | 眄音麵→音面 | batch33 |
| zhichi | 12279 | 即「梐」→即「陛」 | batch42 |
| zhichi | 6010 | 泌部山→沁部山 | batch10 |
| yichao | 1 | 南山五大部之四→之五 | batch27/39 |
| yichao | GAP13-14-11 | 鼻奈邪→鼻奈耶 | batch10 |
| xingshichao | 525 | 二四人已下→四人已下（衍字） | batch23 |
| yeshu | 09b_卷二之三_0047 | 破戒故捉→觸 | batch24 |
| yeshu | 18a_卷四之一_0046 | 由違違制度→由違制度 | batch14 |
| yeshu | 18b_卷四之一_0025 | 非復作→非複作 | batch14 |
| yeshu | 18b_卷四之一_0026 | 加授文時→加受文時 | batch14 |
| yeshu | 18b_卷四之一_0053 | 病差藥有→病差藥存 | batch14 |
| yeshu | 15a_卷三之四_0040 | 造善見三業→造善具三業 | batch18/20 |
| yeshu | 02b_卷一之二_0045 | 獨檀→獨擅 | batch12 |
| yeshu | 10b_卷二之四_0041 | 迦旋延→迦旃延 | batch12 |
| yeshu | 11b_卷二之五_0043 | 犍陀若提子→尼犍陀若提子 | batch12 |
| yeshu | 22b_卷四之五_0080-1 | 泌部→沁部 | batch10 |
| yeshu | 22b_卷四之五_0074 | 念自訃→赴 | batch10 |
| jieshu | 01b_卷一上之一_0043 | 鼻奈邪→鼻奈耶 | batch10 |
| jieshu | 10b_卷三上之一_0065 | 鼻奈邪→鼻奈耶 | batch10 |
| jieshu | 11b_卷三上之二_0059 | 針箇→針筩 | batch04 |

## 判定不改（逐項核對底本／REVIEW 原文）
- **約勒**：戒律「約束整飭」合法義（zhichi 6118、xingshichao 353）。
- **䩭連聚落**：「䩭」為「羈」異體，底本用字，受保護。
- **巳／毘舍／細末磨／辰巳／癸巳**：合法地支、專名（毘舍佉母、毘舍離）、詞語。
- **ㄍㄥˋ／ㄍㄨㄞˋ**：定稿已正確（審計字串不含前綴ㄍ造成誤報）。
- **柘復誤作**：nicao GAP09-1 原文即在說明「柘／招」二字形的訛變，合法。
- **「陛」即「梐」**（zhichi 12661）：譯者解釋異體關係的有效按語。
- **大正藏本誤作「悲失」當作「悲夫」**等 5 處過時校註候選：均為有效的版本校勘／存疑按語，非「原文已改但按語未改」的過時註，保留。
- **《資行鈔》**：確有其書（大正藏 No.2248），REVIEW batch_22 自己亦澄清。
- **垃**：11 處皆合法「垃圾」。**毘尼**：守門以「毘尼」為正。

## 驗證
- `canonical_guard.py`：六書 6 本、15151 列、**0 錯**。
- 顯示層精確片語確認：全部 REVIEW 明確錯字在 display_source／translation 已修正；source 保留底本原貌（jieshu/yeshu 受保護）。
- 羣體掃描 `yf57`／`yf58` 誤報項已逐一人工判定。

## 交付狀態
依使用者要求，未重出任何 Word／PDF／網站／ZIP／離線版／manifest／Release。全部修正已落地定稿，待最後統一重出。
