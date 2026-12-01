# 第 5b 項：結構行接線（材料／QA 端）報告

- 日期：2026-12-01
- 角色：agent-11（#5 結構行接線：材料／QA）
- 工作區：`C:\Users\lionc\OneDrive\桌面\XW\三大部`
- 本輪新增：`_src/structural_rows.py`、`_src/REPORT_5b_結構行接線.md`
- 本輪修改：`_src/qc_final.py`、`_src/check_final_merge.py`、`_src/recheck_scan.py`、`_src/mk_other_books_translate_materials.py`
- **未動**：`定稿/*.jsonl`、`定稿/_結構行/*`、`docs/**`、`_src/render_*`、`_src/site_*`、其他 agent 檔案（`extract_blocks.py`、`mark_structural.py`、`rebuild_after_edit.py`、`mk_annotated_raw.py` 等）。
- 未 `git add`／`commit`／`push`；未重建網站；未呼叫 AI（0 成本）。
- 驗證一律乾跑／只讀：`qc_final.py --dry-run`、`check_final_merge.py --final`、`recheck_scan.py`、`mk_other_books_translate_materials.py --dry-run`。**輸出檔零變更**（見 §4.6）。

---

## 0. 一句話

新增共用 loader `_src/structural_rows.py`，把 `定稿/_結構行/<book>.json` 的「結構行」接進 4 支材料／QA 程式：結構行（卷題／篇題／目次／底本／作者／篇頭／科文／其它非混行）**不要求白話、不計缺譯、不列入待翻譯分母，另列「結構行 N 列」**。實際資料面上：

- `qc_final.py`：資持記空譯文 **26 → 0**（舊啟發式只攔 24／50 欄位，漏 26 欄位）。
- `check_final_merge.py --final`：資持記第 4 項「空白譯文／缺欄」**FAIL 3987／4012 → OK 3974／3974**。
- `recheck_scan.py`：資持記 `EMPTY_TR` 致命 **25 → 0**（致命筆 806 → 802；其餘 21 列另因非缺譯旗標）。
- `mk_other_books_translate_materials.py`：四書重翻材料 **171 列／2,767 字** 退出待翻（總待翻 rows 8,101 → 7,930）。

六書結構行合計 **344 列**（339 整列＋5 列只有段級標記）、混行 39 列；sidecar 6/6 仍與現行定稿 SHA 相符。

---

## 1. 結構行索引與共用 API（新增 `_src/structural_rows.py`）

### 1.1 資料來源

`定稿/_結構行/<book_id>.json`（agent-5 `mark_structural.py` 產物，只讀）：

```json
{"book_id":"zhichi","source":"定稿/zhichi.jsonl","source_sha256":"...",
 "rules_version":1,
 "rows":[{"key":"6261","seg":null,"kind":"篇頭","evidence":"...","note":"..."},
         {"key":"1713","seg":0,"kind":"其它","evidence":"...","note":"混行：..."}]}
```

- `seg=null`：整 row 即結構行。
- `seg=i`：該 row 第 i 段（0 起算）是結構行，其餘段仍是正文。

### 1.2 判定規則（`structural_rows.py` 的語意換算）

| kind | 判定 | 理由 |
|:--|:--|:--|
| 卷題／篇題／目次／底本／作者／篇頭／科文 | **結構行** | 非正文；不要求白話 |
| 其它，note 以「混行」開頭 | **不算結構行**（`mixed=True`） | 行內夾帶結構片段，其餘仍是正文，整列排除會漏譯 |
| 其它（凡例／校注／異體字表…） | **結構行** | 非正文、不譯 |

> 任務列的 8 類（含「其它」）都涵蓋；唯一例外是 sidecar 自己標為「混行」的 39 列——只在報告另列，不當非正文排除（目前這 39 列都已有譯文）。

### 1.3 API

| 函式 | 行為 |
|:--|:--|
| `load_index(book)` | 回 `Index`；缺檔／壞檔回 `exists=False`，**不丟例外**；有快取 |
| `is_structural(book, key, seg=None)` | 是否結構行。`seg=None` 只認整列；`seg=i` 時整列或該段任一標記皆算。**缺索引→False** |
| `structural_reason(book, key, seg=None)` | 回「kind：note」；非結構行回 `''` |
| `entry(book, key, seg=None)` | 原始 `Entry`（含混行），查不到回 `None` |
| `kind(book, key, seg=None)`／`is_mixed(...)` | 取 kind／是否混行 |
| `stats(book)`／`check_fresh(book=None)` | 每書統計／sidecar SHA 是否等於現行定稿 |
| `Index.structural_rows()`／`Index.structural_entries()` | 結構行 key 集合／標記清單 |

`book` 可傳 book_id（`zhichi`）或中文書名（`資持記`）。

CLI（全只讀）：

```powershell
python -X utf8 _src/structural_rows.py --stats
python -X utf8 _src/structural_rows.py --stats --json
python -X utf8 _src/structural_rows.py --check
python -X utf8 _src/structural_rows.py --book 資持記 --key 6261
```

### 1.4 六書 sidecar 現況（2026-12-01 12:0x）

| 書 | entries | 整列 | 段級 | 結構列 | 混行列 | 卷題 篇題 目次 底本 作者 篇頭 科文 其它 |
|:--|--:|--:|--:|--:|--:|:--|
| 行事鈔 | 126 | 126 | 0 | 126 | 0 | 1 61 60 1 3 0 0 0 |
| 資持記 | 74 | 72 | 2 | 38 | 36 | 5 0 0 0 0 8 0 61 |
| 業疏 | 15 | 14 | 1 | 15 | 0 | 1 9 1 0 2 2 0 0 |
| 戒疏 | 53 | 46 | 7 | 50 | 3 | 4 4 33 1 5 0 0 6 |
| 尼鈔 | 74 | 74 | 0 | 74 | 0 | 2 31 7 1 5 28 0 0 |
| 義鈔 | 41 | 41 | 0 | 41 | 0 | 0 3 16 1 5 0 16 0 |
| **合計** | **383** | **373** | **10** | **344** | **39** | — |

（「整列／段級」是標記筆數（全部 kind）；「結構列」是去重後可視為非正文的 row 數。344 列＝339 列整列結構＋5 列只有段級標記；段級標記 10 筆中，結構 5、混行 5。）

SHA 新鮮度：`--check` 六書全部 `FRESH`（`source_sha256` 與現行 `定稿/*.jsonl` 相符 6/6）。

---

## 2. 盤點：會把結構行算成「未譯／空譯／缺譯」的程式

> 逐支檢查任務點名的 `mk_*materials.py`／`mk_simple_txt_*.py`／`qc_final.py`／`mk_pian23_docx*.py`，並補掃 `_src` 內所有以 `translation` 空白／`not han(tr)` 判缺譯的程式。

| # | 程式 | 現行判定邏輯（接線前） | 影響 | 本輪 |
|--:|:--|:--|:--|:--|
| 1 | `qc_final.py` | `hlen(src)>=5 and not tr`→空譯；以檔內啟發式 `re.search('校注|卷[上中下]|目次|篇題')` 或 `hlen(src)<=25` 判結構行 | 資持記 25 空白列（4144–4168 校注／異體字表）產生 50 個空白欄位；舊啟發式只攔 12 列／24 欄位，**13 列／26 欄位誤算空譯**（4145、4146、4147、4151、4153、4155–4159、4162、4163、4165）。另 `hlen<=25` 會把真短正文誤判成結構行（隱藏真缺譯） | **已接線** |
| 2 | `check_final_merge.py --final` | 第 4 項：`not han(row.translation)` 或任一段 `orig` 有字而 `tr` 無字；第 5 項：`LEAD_LAB` 檢查 row 譯文開頭段別 | 資持記第 4 項 FAIL（25 列：4144…）；分母與第 5 項也含結構行 | **已接線**（第 4、5 項） |
| 3 | `recheck_scan.py` | `not han(tr)` → `EMPTY_TR`（FATAL）；`DUAL_MISSING_COL` 於雙欄有一欄全空 | 資持記 25 筆 `EMPTY_TR`（全部結構行）→ 致命 806 筆；0 成本前置掃描的優先序被假致命洗版 | **已接線** |
| 4 | `mk_other_books_translate_materials.py`（四書重翻材料） | `load_rows()` 全部 rows（含結構行）進材料；README 宣稱「rows 全數納入 2,463／2,463」 | 171 列／2,767 字結構行被當待翻譯：業疏 10／107、戒疏 46／1,064、尼鈔 74／1,294、義鈔 41／302 | **已接線** |
| 5 | `extract_blocks.py --stats`（agent-6 檔案） | `if not b.translation.strip()` 統計「空白話」 | 合計空白話 25（全在資持記，皆結構行校注列）；`structural_guess` 有結構資訊但空白統計未排除 | **未接線**（他 agent 檔案；見 §6 建議） |
| 6 | `mk_reaudit_materials.py`（再審材料） | `_parts_of()` 收全部 rows；空譯段照收進「現譯」 | 若跑再審，結構行（含 25 列空譯校注）會被當現譯空白判問題；但 7A 再審批次尚未跑，且非「缺譯計數」來源 | 未接線（建議另案排除） |
| 7 | `mk_pian23_docx.py` | `n_missing` 由 `new2.txt/new3.txt` 譯文材料判定，不讀定稿；篇首科文另列「（篇首科文，不譯）」 | 無結構行誤算；`n_missing` 語意是「材料檔尚無譯文」 | 不改 |
| 8 | `mk_pian23_docx_from_final.py` | 由當前定稿＋pairs index 出 DOCX；空白譯文印「（本段尚無白話）」，**無計數** | 實測第 02／03 篇 units 內的結構行記段（6205、6261）皆有譯文；全 pairs units 內 11 個結構行記段 0 空譯 → 0 影響 | 不改 |
| 9 | `mk_pian23_docx_xz233.py` | 讀 `xz233.txt` 譯文，不讀定稿 | 無影響 | 不改 |
| 10 | `mk_simple_txt_0712.py`／`mk_simple_txt_1708.py` | 有譯文才寫「白話：」，空白靜默略過；無缺譯計數 | 結構行只會少一行白話，不會被計成缺譯 | 不改 |
| 11 | `book_consistency.py` | `if not tr: continue`（跳過空白，只做一致性統計） | 不計缺譯 | 不改 |
| 12 | `mk_pairs_v2.py`／`mk_orphan_list.py`／`mk_orphan_material.py` | 以「translation 空白」推 `EMPTY_JI`＝校勘表（不譯）→ 跳過 orphan | 側面把「空白譯文」直接當非正文：會漏掉真空白正文，也依賴資料巧合同時成立；對位管線為 2026-11-25 產物，已定型 | 未接線（低優先） |
| 13 | `mk_ai_materials.py`／`mk_ai_gap_materials.py`／`build_untranslated_pdf.py` | 未定位／缺口／未譯 PDF；部分讀 `AI語譯/_work/untranslated.json` 舊資料 | 非現行定稿流程；已封存或不重跑 | 未接線 |
| 14 | `finalize_jieshu.py`／`verify_jieshu_final.py`／`verify_nicao_new.py`／`_xs_final_stats.py` 等一次性驗證 | 各書結案時的 `空譯文` 檢查 | 已在各書結案時跑過；不影響現行 | 未接線 |

結論：真正會把結構行算成缺譯／空譯的現行程式是 #1–#4；#5 屬他 agent 檔案，其餘是無計數或已封存流程。

---

## 3. 修改內容（逐檔）

### 3.1 新增 `_src/structural_rows.py`（478 行，17,173 B，UTF-8/LF）

共用 loader／判定／統計／新鮮度檢查；詳 §1。缺檔、壞檔、未知書名、查無 key 一律 `False`／`None`，不影響 generator 運作。

### 3.2 `_src/qc_final.py`

- 新增 `import structural_rows as SR`；每書先 `load_index(book)` 一次。
- `is_structural(src)`（檔內啟發式）改名 `legacy_is_structural(src)`，**只作「舊法對照」**；欄位判定改走 sidecar；**缺索引時才退回舊啟發式**並在報告加警告。
- 新增計數：
  - `結構行(索引列數)`：sidecar 去重結構列數；
  - `結構行欄位(不計分母)`：有原文的結構行欄位數；
  - `正文欄位(待翻譯分母)`：扣掉結構行後的分母；
  - `空譯文(舊法對照)`／`結構行空譯(舊法對照)`：改前數字，供對照。
- `空譯文`／`結構行空譯(不計問題)` 語意改為 sidecar 判定。
- 新增 `--dry-run`（只算不寫 `QC報告_<日期>.md`／`_src/_qc_final_<日期>.json`）與 `--dry-run --json`。
- 報告每書加一行 sidecar 狀態（路徑／FRESH／STALE／缺索引）。

### 3.3 `_src/check_final_merge.py`

- `import structural_rows as SR`；`final_checks()` 先載 sidecar。
- `_parts()` 增加段索引 `si`（供段級結構判定）。
- 第 4 項「空白譯文／缺欄」：整列結構行跳過；段級結構段跳過；分母改為「非結構行」。
- 第 5 項「缺開頭標籤／背景外洩」：整列結構行跳過（結構行不要求白話）。
- 兩項備註加「結構行 N 列不計（不要求白話）」；其他 5 項不動。
- 本身只讀 stdout，無輸出檔，乾跑即驗證。

### 3.4 `_src/recheck_scan.py`

- `import structural_rows as SR`；`_book_id(book)` 支援中文書名。
- `_parts()` 增加 `si`；`scan_row()` 先判整列結構行。
- `EMPTY_TR`：結構行不計；`DUAL_MISSING_COL`：整列結構行或該欄全為段級結構段時不計。
- `scan_row()` 回傳／`summarize()` 新增 `structural_rows`、`structural_empty_skipped`；摘要行印「結構行 N（空譯不計 M）」；報告總覽加註與 `EMPTY_TR` 定義更新。
- 新增 `--include-structural`：還原接線前行為（對照／回歸用）。
- 其餘旗標（句讀、膨脹、假朋友…）**不變**。

### 3.5 `_src/mk_other_books_translate_materials.py`

- `import structural_rows as SR`；新增 `split_rows_by_structural(book, rows)`：
  - 整列結構行 → 不進重翻材料；統計 `struct_rows`／`struct_han`；
  - 段級結構標記（業疏 1、戒疏 4 列）→ 列仍在，**不整列移除**，另列「段級結構標記 N 段」；
  - `其它／混行` 仍視為正文收錄。
- `process(cfg, dry_run=False)`：先分類、再建 units／items／files；乾跑不建目錄、不 cleanup、不寫 .md／README。
- 對帳加嚴：`written_han == 待翻字數`、`written_han + struct_han == 全部字數`；key 檢查只對待翻 rows。
- README 改成：「來源 rows（含結構行）／待翻 rows＋結構行 N 列 M 字（不列待翻）／字數對帳／段級標記」，卷篇表只列待翻。
- 新增 `--dry-run`、`--book`。

---

## 4. 驗證（全部乾跑，輸出檔零變更）

### 4.1 `qc_final.py --dry-run`：缺譯數變化

| 書 | 空譯（接線後） | 結構行空譯（不計） | 空譯（舊法對照） | 結構行空譯（舊法） | 結構行列 | 結構行欄位（不計） | 正文欄位（分母） |
|:--|--:|--:|--:|--:|--:|--:|--:|
| 行事鈔 | 0 | 0 | 0 | 0 | 126 | 252 | 5,379 |
| 資持記 | **0** | **50** | **26** | 24 | 38 | 72 | 8,821 |
| 業疏 | 0 | 0 | 0 | 0 | 15 | 29 | 7,912 |
| 戒疏 | 0 | 0 | 0 | 0 | 50 | 96 | 12,295 |
| 尼鈔 | 0 | 0 | 0 | 0 | 74 | 148 | 2,164 |
| 義鈔 | 0 | 0 | 0 | 0 | 41 | 82 | 1,285 |
| **合計** | **0** | **50** | **26** | **24** | **344** | **679** | **37,856** |

- 驗證「舊法對照」與現行 `QC報告_20261201.md` 完全一致（資持記空譯 26、結構行空譯 24）→ 對照基準可信。
- 資持記 50 個「結構行空譯」欄位＝25 列 ×（row 欄＋seg 欄）；因為補上 26 個舊法漏判欄位，結構行空譯由 24→50、正文空譯 26→0。
- 六書 `結構行欄位 + 正文欄位 = rows + segs`（5,631／8,893／7,941／12,391／2,312／1,367）全數吻合。

### 4.2 `check_final_merge.py --final` 第 4、5 項（舊版取自 `git show HEAD:` 同資料跑）

| 書 | 第 4 項 改前 | 第 4 項 改後 | 第 5 項 改前 | 第 5 項 改後 |
|:--|:--|:--|:--|:--|
| 行事鈔 | OK 2142／2142 | OK 2016／2016（結構行 126 不計） | FAIL 1148／2142 | FAIL 1104／2016 |
| 資持記 | **FAIL 3987／4012** | **OK 3974／3974**（結構行 38） | FAIL 422／4012 | FAIL 422／3974 |
| 業疏 | OK 2670／2670 | OK 2656／2656（結構行 14） | FAIL 71／2670 | FAIL 69／2656 |
| 戒疏 | OK 4555／4555 | OK 4509／4509（結構行 46） | FAIL 104／4555 | FAIL 104／4509 |
| 尼鈔 | OK 809／809 | OK 735／735（結構行 74） | FAIL 168／809 | FAIL 165／735 |
| 義鈔 | OK 274／274 | OK 233／233（結構行 41） | FAIL 189／274 | FAIL 183／233 |

- 第 4 項：資持記由 FAIL 轉 OK，其餘維持 OK。
- 第 5 項仍 FAIL，屬**既有段別標籤慣例問題**（資持記 322 個無 segments row 的譯文開頭不帶【記文】等），與結構行無關；本次只讓分母／達成同步扣掉結構行。
- 第 1／3／6／7 項未動（資持記第 3 項重疊 4 筆、第 7 項 WARN 等既有問題照舊）。

### 4.3 `recheck_scan.py`：EMPTY_TR 與致命數

| 書 | EMPTY_TR 前→後 | 致命筆 前→後 | 整列結構行 | 空譯不計 |
|:--|:--|:--|--:|--:|
| 行事鈔 | 0→0 | 111→111 | 126 | 0 |
| 資持記 | **25→0** | **806→802** | 38 | 25 |
| 業疏 | 0→0 | 71→71 | 14 | 0 |
| 戒疏 | 0→0 | 44→44 | 46 | 0 |
| 尼鈔 | 0→0 | 126→126 | 74 | 0 |
| 義鈔 | 0→0 | 39→39 | 41 | 0 |

- 「前」用 `--include-structural` 還原，與接線前基線完全一致（資持記 EMPTY_TR 25、致命 806）。
- 致命只降 4 筆而非 25：25 列校注列中有 21 列另命中 `SRC_TAIL_NO_END`（異體字表不是散文、無句末標點）。本次只跳「缺譯」；是否讓結構行整體跳過句讀旗標屬另一決策（見 §6）。

### 4.4 `mk_other_books_translate_materials.py --dry-run`：四書重翻材料

| 書 | 改前 rows | 改後待翻 rows | 結構行（整列） | 改前字數 | 改後待翻字數 | 結構行字數 | units 前→後 | 檔數 前→後 |
|:--|--:|--:|--:|--:|--:|--:|:--|:--|
| 業疏 | 2,463 | 2,453 | 10 | 268,460 | 268,353 | 107 | 2,397→2,388 | 141→141 |
| 戒疏 | 4,555 | 4,509 | 46 | 402,799 | 401,735 | 1,064 | 3,294→3,248 | 213→212 |
| 尼鈔 | 809 | 735 | 74 | 90,584 | 89,290 | 1,294 | 809→735 | 50→50 |
| 義鈔 | 274 | 233 | 41 | 60,495 | 60,193 | 302 | 274→233 | 35→35 |
| **合計** | **8,101** | **7,930** | **171** | **822,338** | **819,571** | **2,767** | **6,774→6,604** | **439→438** |

- 「改前」取自現行 `材料/02_四書_重翻材料/<書>/README.md`；乾跑結果與 `待翻 rows＋結構行 rows＝原 rows`、`待翻字＋結構行字＝原字` 完全對帳。
- 戒疏檔數 213→212 是結構行退出後重打包的正常連帶變化；**本次只乾跑，未重寫材料**。
- 額外驗證：把 `OUT_ROOT` 指到 `%TEMP%` 實跑義鈔一次，README 新格式與對帳句正常、寫完即刪（不污染工作區）。

### 4.5 其他驗證

- `python -X utf8 _src/structural_rows.py --stats/--check/--key`：如表；6/6 FRESH。
- 語意抽查 14 例全過：整列結構（作者／卷題／底本／目次／篇頭／校注）、段級（業疏作者 seg、戒疏作者 seg）、混行（資持記 6001／1713 → False）、缺索引書名 → False。
- `py_compile` 5 支全數通過；`--help` 正常；未知 `--book` 會明確報錯。

### 4.6 輸出檔零變更證據

- `QC報告_20261201.md`、`_src/_qc_final_20261201.json` mtime 仍為 06:11（本輪乾跑未寫）。
- `材料/02_四書_重翻材料/業疏/README.md` etc. mtime 仍為 11/30 17:56；無 `.md` 被重寫。
- `定稿/_結構行/*` mtime 08:08（agent-5 產物）未動；`定稿/*.jsonl` 未由本輪寫入。
- `git status`：本輪只有 4 個 `M` ＋ `structural_rows.py`／本報告 `??`；`docs/**`、`材料/**`、`定稿/**` 的變更皆為其他 agent 先前既有變更（本輪未觸碰）。
- 未建立備份、未寫 `.new`、未 import `site2.py`。

---

## 5. 每書「結構行列為非缺譯」統計

| 書 | 結構行列 | 整列 | 段級列 | 其中「空譯不計」欄位 | 舊法誤算空譯欄位 | 混行列 |
|:--|--:|--:|--:|--:|--:|--:|
| 行事鈔 | 126 | 126 | 0 | 0 | 0 | 0 |
| 資持記 | 38 | 38 | 0 | **50**（25 列） | **26**（13 列） | 36 |
| 業疏 | 15 | 14 | 1 | 0 | 0 | 0 |
| 戒疏 | 50 | 46 | 4 | 0 | 0 | 3 |
| 尼鈔 | 74 | 74 | 0 | 0 | 0 | 0 |
| 義鈔 | 41 | 41 | 0 | 0 | 0 | 0 |
| **合計** | **344** | **339** | **5** | **50** | **26** | **39** |

解讀：

- **344 列**結構行即「不要求白話」的範圍；其中 339 列整列排除，5 列只有段級標記（列內仍有正文，逐段處理）。
- 目前資料面上真正「原本會被算成缺譯、現在不計」的只有資持記 25 列／50 欄位（4144–4168 卷末校注＋異體字表）；其他五書結構行原本就沒有空白譯文。
- 舊法（`hlen<=25` 啟發式）只攔到 24 欄位，**漏掉 26 欄位**，且它同時會把「真短正文」誤判成結構行；改用 sidecar 後兩邊都修正。

---

## 6. 未接線／風險

1. **sidecar 可能過期**：`定稿/*.jsonl` 正由其他 agent 遷移（夾註單一 source）。若定稿改動，sidecar 的 `source_sha256` 會不符；`structural_rows.py --check` 與 `qc_final` 每書狀態列會顯示 `STALE`，但**仍照舊索引作業**。屆時應重跑 `python -X utf8 _src/mark_structural.py --report`，再重跑本報告數字。目前 6/6 FRESH。
2. **「其它／混行」不排除**：39 列混行含正文，本輪一律不當結構行（避免把正文缺譯藏起來）。目前 39 列都有譯文；若未來出現空譯，會被算成正文缺譯——這是刻意的保守設定，需人工切分後再改 sidecar。
3. **段級結構標記**：qc_final／check_final_merge 只跳過被標記的段；段內其餘段照檢。四書重翻材料則保留整列、只另列段級標記數（不冒險移除列內正文）。
4. **缺索引 fallback 不一致**：`qc_final` 缺索引時退回舊啟發式（會有本報告指出的誤判，但至少不會把原本可攔的變成不攔）；其他三支缺索引時一律視為正文（保守）。若 sidecar 被刪，數字會回到「全部算正文」。
5. **`check_final_merge` 第 5 項仍 FAIL**：資持記 322 個無 segments 的 row 譯文開頭沒有段別標籤，屬既有資料慣例，不是結構行造成；7 項整體仍不會全綠（第 3 項重疊、第 7 項 WARN 等既有問題未解）。
6. **`recheck_scan` 殘留 21 筆結構行致命**：皆因 `SRC_TAIL_NO_END` 等句讀旗標（校注表不是散文）。若要把結構行從所有旗標排除，屬「再審範圍」決策，本輪不擴大。
7. **`extract_blocks.py --stats` 未接線**（agent-6 檔案）：「空白話 25」仍含結構行。建議 agent-6 在其空白統計跳過 `structural_guess` 或改用 `structural_rows.is_structural`；其結構猜測與 sidecar 目前 6 書 SHA 相符。
8. **`mk_reaudit_materials.py` 未接線**：再審材料仍會收結構行（含空譯校注列）。7A 再審批次尚未跑；若之後要跑，建議先用 `structural_rows` 排除整列結構行或標「結構行（不審）」，否則會浪費預算並產生假問題。
9. **四書重翻材料未重寫**：本次只乾跑。真重跑會改檔數（戒疏 213→212）與內容，且 `材料/02_四書_重翻材料/已回覆/` 已有回覆檔；重跑前需確認下游（已回覆比對、審閱版）可接受 rows 減少。本次未動任何材料檔。
10. **報告格式變動**：`qc_final` 報告多 4 個計數列（含「舊法對照」）；`recheck_scan` 摘要多「結構行」欄位。若有外部程式解析舊格式，需同步調整（目前掃描全 `_src` 無此類 parser）。
11. **結構行本身仍有譯文**：多數結構行在定稿中本來就有白話（歷史流程翻過）。接線只把它們從缺譯／分母排除，**不改資料**；renderer 是否顯示、如何顯示，屬 agent-6／agent-12 範圍。

---

## 7. 重現指令（全部只讀／乾跑）

```powershell
# 結構行索引統計與新鮮度
python -X utf8 _src/structural_rows.py --stats
python -X utf8 _src/structural_rows.py --check
python -X utf8 _src/structural_rows.py --book 資持記 --key 6261

# QC（不寫 QC報告）
python -X utf8 _src/qc_final.py --dry-run
python -X utf8 _src/qc_final.py --dry-run --json

# 最終驗收（只印 stdout）
python -X utf8 _src/check_final_merge.py --book 資持記 --final

# 再審前置掃描（接線前行為用 --include-structural）
python -X utf8 _src/recheck_scan.py --book 資持記
python -X utf8 _src/recheck_scan.py --book 資持記 --include-structural

# 四書重翻材料（不寫材料）
python -X utf8 _src/mk_other_books_translate_materials.py --dry-run
python -X utf8 _src/mk_other_books_translate_materials.py --book 義鈔 --dry-run
```

---

## 8. 檔案清單與後續建議

本輪檔案：

| 檔案 | 動作 | 行數／大小 |
|:--|:--|:--|
| `_src/structural_rows.py` | 新增 | 478 行／17,173 B |
| `_src/qc_final.py` | 修改 | 314 行 |
| `_src/check_final_merge.py` | 修改 | 352 行 |
| `_src/recheck_scan.py` | 修改 | 494 行 |
| `_src/mk_other_books_translate_materials.py` | 修改 | 678 行 |
| `_src/REPORT_5b_結構行接線.md` | 新增（本報告） | — |

後續建議（依優先序）：

1. 等 agent-10 的定稿遷移落定後，重跑 `mark_structural.py --report` → `structural_rows.py --check` → 本報告 §4 四支乾跑，確認 6/6 FRESH 且數字。
2. 由 agent-6 把 `extract_blocks.py --stats` 的「空白話」改用 `structural_rows`（或自身 `structural_guess`）排除結構行，讓抽取器統計與 QC 口徑一致。
3. 決定「結構行是否整體退出 recheck_scan 句讀旗標」；若要，`SRC_TAIL_NO_END` 等 source 邊界旗標可一併跳過（目前只跳缺譯）。
4. 未來跑 7A 再審批次前，讓 `mk_reaudit_materials.py` 排除／標記結構行，避免 383 筆標記中的結構列進再審。
5. 若要重出四書重翻材料，先跑 `--dry-run` 對帳（expect 待翻 7,930 列／819,571 字、結構行 171 列／2,767 字），並通知使用「已回覆」的下游。
6. `check_final_merge` 第 5 項（段別標籤）與第 3 項（重疊）屬另一工作流，建議另案處理，勿與結構行接線混談。
