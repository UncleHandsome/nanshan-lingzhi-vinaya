# 第14篇：合編套用（定稿＋pairs＋章節＋網站）報告

- 產生日：2026-12-01（agent ju14merge，第二階段）
- 任務：把 `材料/22_行事鈔資持記_第14篇_跨檔配對材料/14篇_最終units.json`
  正式併入 `定稿/xingshichao.jsonl`、`定稿/zhichi.jsonl`、
  `定稿/對位結果_20261125/pairs_v2_index.json`、`hebian_chapters.json`，
  並重建 `docs/hebian`（合編網站）。
- 結論：**套用成功、validate errors=0**；第14篇 5 頁（p015–p019）共 2,743 段
  （1,395 鈔段＋1,348 記文），全站 pairs 23,428 → **24,278**。
- 未 `git add`／`git commit`；未動其他書定稿、`材料/審閱版/`、任何 README。

## 一、改動檔案與備份（全部先行備份）

| 檔案 | 改動 | 備份 |
|:--|:--|:--|
| `定稿/xingshichao.jsonl` | 第14篇 491 rows 依 segs 重切（segments 818→1,398）；display_source 重組、translation 清空 | `定稿/_舊_xingshichao_before_ju14merge_20261201.jsonl` |
| `定稿/zhichi.jsonl` | 刪除第14篇舊記文 1,082 rows；新增 CBETA 段落 rows 1,348（key 11396–12743）；4,012→**4,278** rows | `定稿/_舊_zhichi_before_ju14merge_20261201.jsonl` |
| `定稿/對位結果_20261125/pairs_v2_index.json` | 新增 `units['第14篇']`（1,358 units）；重建涉及第14篇的 `chao2ji`／`ji2chao` | `定稿/對位結果_20261125/pairs_v2_index_before_ju14units_20261201.json` |
| `定稿/對位結果_20261125/hebian_chapters.json` | 第14篇 5 章 keys 換成新 keys；第13篇 keys 加 `1630` | `定稿/對位結果_20261125/hebian_chapters_before_ju14units_20261201.json`（額外備份） |
| `_src/validate_site.py` | `EXPECT_PAIRS`／`EXPECT_SEARCH` 23,428 → **24,278**（pair 總數變動，已註記原因） | 舊值見本報告；git 有版本 |
| `docs/hebian/` | 重建 35 章節頁（index＋30 頁內容有變） | 由 `rebuild_after_edit.py` 自動備份；成功後刪除（舊版可由 git HEAD 還原） |
| `docs/search/hebian.js` | 重建合編搜尋索引（8,214 筆） | 同上 |

輔助腳本：`_tmp/ju14_apply_build.py`（資料套用）、`_tmp/ju14_apply_verify.py`、
`_tmp/ju14_consistency.py` 等；log 在 `_tmp/ju14_apply/`。

## 二、鈔文套用

- 491 個 base key → 1,398 個句段（舊 segments 818）。
- 每 row：`segments` = `[{label:'鈔文', source:段文, translation:'', display_source:段文}]`；
  `display_source` = 各段串接；`translation` = `''`（白話待重譯；舊白話只在備份）。
- 驗證（逐 key）：去空白＋去夾註（〔…〕／（…））後，**491/491 與舊 `source` 相同**，
  0 例外。其中 **380 keys 逐字全等**；**111 keys 只差夾註**。
- 夾註差異（需要知道）：舊 `source` 的夾註全文 **2,683 漢字**，重翻材料版的
  段文夾註 **1,214 漢字**（少 1,469 字）。舊夾註仍完整保留在備份
  `_舊_xingshichao_before_ju14merge_20261201.jsonl` 與每 row 的 `source` 欄；
  網站顯示改用新 segments（＝重翻材料版本）。若日後要把 `原文/加註` 的夾註
  重新補回新切段，可再跑 `_src/apply_annotated_source.py --book xingshichao`
  （該腳本會依母本重插並驗證）或從備份還原。
- 篇題列：`563`（卷題，SKIP 列）與 `564`（篇題，TITLE 列）被 `site_hebian.build_chao`
  視為篇題列排除，因此 `563-1`、`564-1`（夾注 28 字）、`564-2` 不進網站；
  此為既有篇題列機制，不是本次新增問題。

## 三、記文套用

- 新記文母本：`定稿/zhichi_cbeta.jsonl` 的 P1396–P2743（**1,348 rows**，vol 全為卷中）。
- 新 row key = `10000 + P` → **11396–12743**；欄位比照現有 zhichi row：
  `book/book_id/label='記文'/source=CBETA source/translation=''/revised=False/
  segments=[{label:'記文',source,translation:'',display_source}]/raw_start/raw_end/
  vol/chunk/loc_kind='cbeta_para'/tr_source=''/display_source=source/note=''`。
- 舊 row 刪除：由 cbeta rows 的 `old_keys` 收集（限 P1396–2743）共 **1,083** 個
  distinct 舊 key，其中 **1,082 個刪除**（key 1631–2712 連續全刪；
  chunk 分布 06c 56、06d 26、07a 63、07b 63、07c 62、07d 62、07e 40、08a 63、
  08b 62、08c 62、08d 64、08e 43、09a 63、09b 62、09c 53、10a 62、10b 64、
  10c 65、10d 47）。刪前已驗證全部存在且 chunk 均在卷中（06c–10d）。
- 跨篇舊 key **1630**：不移除（cbeta P1395 也宣稱它），但內容裁切到第13篇範圍
  （`豈非禁情節欲…無足怪矣。`，37 漢字，raw 161176–161213），第14篇部分由新
  `11396` 承接；避免 build_ji 產生重複。P1396–2743 的 P **缺漏 0**。
- 保留：`1624–1629`（第13篇記文，屬 P1394/P1395）、`2713`（卷題列，無 pair）。
- 舊→新 key 對應：1,083 舊 keys → 1,348 新 keys（映射 2,334 筆）；
  舊 key 對到新 key 數：1 個→321、2 個→402、3 個→259、4 個→81、5 個→13、
  6 個→6、7 個→1。

## 四、pairs_v2_index

- `units['第14篇']` = `14篇_最終units.json` 的 1,358 units（原順序、note 保留）。
- 鈔段代號攤平：最終 units 有 **94 個二層代號**（key 696 及 752–771 等 23 keys，
  例如 `752-1-2`），pairs runtime 只認 `<key>-<段號>`，故依段序攤平為
  `752-2` 等；**順序與段落不變**，材料 JSON 與重翻材料仍保留原代號。
- `ji` = 新 key **11396–12743**（1,348 個，各一次）。
- 清舊對應：第14篇 491 個 chao base 的 `chao2ji`（487 筆）、1,083 個舊記文 key
  的 `ji2chao`，並過濾所有 value 指向被刪舊 key／第14篇 base 的殘留；
  再由 units 重建。
- 手動修正：`ji2chao['1630']=['562']`、`chao2ji['562']` 加 `1630`
  （舊映射指 `564`，但 564 是篇題列不會輸出；裁切後的 1630 是第13篇尾，
  應掛第13篇最後一筆鈔 562）。
- 結果：`chao2ji` 2,019→**2,020**、`ji2chao` 4,712→**4,970**。
  3 個完全無記文的鈔 key（567、580、795）無 chao2ji（與 s0/s1 慣例相同）；
  6 個純記 unit 的新 key（11845、11846、11994、12070、12629、12743）無 ji2chao。

## 五、章節 manifest（hebian_chapters.json）

第14篇 5 章 keys 全換成新 P key（連續、依 P 序）：

| 章 | keys | 新 key 範圍 | pairs（重建後） |
|:--|--:|:--|--:|
| 第14篇 隨戒釋相（一） | 53 | 11396–11448 | 111 |
| 第14篇 隨戒釋相（二） | 292 | 11449–11740 | 592 |
| 第14篇 隨戒釋相（三） | 412 | 11741–12152 | 833 |
| 第14篇 隨戒釋相（四） | 223 | 12153–12375 | 457 |
| 第14篇 隨戒釋相（五） | 368 | 12376–12743 | 750 |

- 2 個新 key 的 old_keys 跨章（P1740：2002/2003；P2152：2296/2297）；
  依「第一個有章舊 key」歸前一章（P1740→（二）、P2152→（三）），
  與舊章界線一致（舊 2002 在（二）末、2296 在（三）末）。
- 第13篇 keys 追加 `1630`（裁切後的第13篇尾記文 pair 落在 p014 末）。
- 重建後由 `site_hebian_chapters.py` 自動重寫 manifest，結果與本表一致
  （35 章 keys 與頁面 pair id 完全對應）。

## 六、重建與驗收

指令：`python -X utf8 _src/rebuild_after_edit.py --book hebian --allow-count-change`

- pair 數：`docs/hebian` **7,364 → 8,214**；全站 **23,428 → 24,278**；
  搜尋索引 **23,428 → 24,278**（合編搜尋 8,214 筆）。
- +850 的組成：
  - 第14篇 5 頁：1,898 → 2,743（**+845**；鈔 816→1,395、記 1,082→1,348）；
  - 跨界 1630 移到第13篇頁：**+1**（p014 201→202，p014 末 pair 為 `uj-1630`）；
  - 另 **+4**：本次重建一併補回 12/1 夾註版後 docs 未重建而漏掉的卷題／作者列
    鈔 pair（p004 `uc-180`、p009 `uc-421`、p021 `uc-1028`、p027 `uc-1260`；
    非第14篇，屬既有 docs 過期修正）。
- `validate_site.py`：`pages 116, pairs 24278, search 24278, errors 0, warns 3`
  （3 個 WARN 皆為既有 jieshu/yeshu 1MB+ 頁面大小警告）。
- 建置輸出注意（皆為既有、非第14篇）：
  - `WARN 未輸出記段 1：[3484]`：指第17篇舊記文 key 3374（卷中四區段），
    舊 docs 同樣沒有 `uj-3374` pair → **既有問題**，非本次造成；
    第14篇 1,348 筆記文全部輸出（見下）。
  - `章節分派完成；逆序跳轉 2`：`uj-707-h`（第6→7篇邊界）、`uj-1274-h`
    （第11→12篇邊界），既有 site_hebian_chapters 行為；最終 manifest 與頁面
    keys 完全一致，第14篇 5 頁無此情形（uj key 嚴格遞增）。

## 七、網站抽驗（docs/hebian/p015–p019）

| 頁 | 章 | pairs | 鈔 | 記 | uj 遞增 | 空白話 |
|:--|:--|--:|--:|--:|:--|:--|
| p015 | 第14篇（一） | 111 | 58 | 53 | ✓ | 111/111 |
| p016 | 第14篇（二） | 592 | 300 | 292 | ✓ | 592/592 |
| p017 | 第14篇（三） | 833 | 421 | 412 | ✓ | 833/833 |
| p018 | 第14篇（四） | 457 | 234 | 223 | ✓ | 457/457 |
| p019 | 第14篇（五） | 750 | 382 | 368 | ✓ | 750/750 |
| **合計** | | **2,743** | **1,395** | **1,348** | | 全空（待重譯） |

- 1,348 個新記文 key 在 5 頁中各出現**恰好一次**（range 11396–12743）；
  每頁 uj key 嚴格遞增；無舊記文 key（1631–2712）混入；無舊白話殘留。
- 首段交錯：p015 起 `uj-11396-h`（釋釋相篇題）→ `uj-11397` → `uc-565` →
  `uj-11398` → `uc-565-2` …，與 units 順序（先鈔後記、篇頭記文在前）一致。
- p019 末段 `… uj-12742, uj-12743`（滅諍篇末結語純記）；p020 首 pair 為
  `uj-2714-h`（第15篇）→ 篇界正確。
- `docs/hebian/index.html`：35 章、全書 8,214 段。

## 八、未解／注意事項

1. **夾註字數差異**：網站第14篇原文的夾註比舊版少 1,469 漢字（見二）；
   舊夾註在備份與 `source` 欄。若需保留網站夾註，請指示重跑夾註補回。
2. 白話全部清空，等待以 `第14篇_重翻材料` 重譯後再回填。
3. 篇題列 563/564 不輸出（既有機制），其中 `564-1` 夾注 28 字亦不顯示。
4. units 的 94 個二層代號在 pairs 內已攤平（順序不變）；材料 JSON 未改。
5. 既有 WARN／逆序跳轉（第17篇記文、第6/11篇邊界）不在本次範圍。
6. 舊 docs 可由 git HEAD 還原；本次成功建置的備份已自動刪除。
7. 之後重跑 `python -X utf8 _src/rebuild_after_edit.py --book hebian --allow-count-change`
   應可直接通過（EXPECT 已更新為 24,278；不加 `--allow-count-change` 也可，
   因 pair 數已穩定）。

## 九、指令紀錄

```powershell
# 1) 套用（會先建立備份）
python -X utf8 _tmp/ju14_apply_build.py --apply

# 2) 資料驗收
python -X utf8 _tmp/ju14_apply_verify.py
python -X utf8 _tmp/ju14_consistency.py

# 3) 重建＋validate（失敗自動回滾）
python -X utf8 _src/rebuild_after_edit.py --book hebian --allow-count-change

# 4) 全站驗收
python -X utf8 _src/validate_site.py
```

## 附註（root 補修，2026-12-01 21:45）

- 套用後抽查發現：新 segments 原文取自重翻材料版，夾註（〔…〕）比舊 source 少 1,469 漢字、且部分位置錯置（如 590 段）。
- 已用 _tmp/diag/_ju14_srcfix.py 把 **490 列**的 segments[i].source/display_source 還原成「舊 row.source 的連續切片」（切點＝新分段本文起點）：每列 segments 串接 **逐字元 == 舊 row.source**（含完整〔…〕夾註），本文漢字序不變、白話仍空。
- 例外 1 列：564 段0 是純夾註段（由原 565 段首移來、無本文可切），保留重翻版文字；該列屬篇題列，不進合編網站 pair。
- 還原後重跑 
ebuild_after_edit.py --book hebian --allow-count-change：validate errors=0、pairs 24,278、search 24,278（不變）。

