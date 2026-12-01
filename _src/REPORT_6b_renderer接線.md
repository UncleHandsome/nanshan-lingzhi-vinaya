# 6b. renderer 接線（P0：四書「定稿 row → pairs」改走 `extract_blocks`）報告

- 日期：2026-12-01（定稿快照：14,462 row／24,395 block；`定稿/_結構行` SHA 相符 6/6）
- 一句話：戒疏／業疏／尼鈔／義鈔四書的「取段」已切到 `extract_blocks.py`；四書全量離線對照
  **15,703 pair 的 pair 數／段別／錨點 0 差異、真差異 0**；yeshu 實際重建
  **pairs 5,271 不變、anchors 全同、validate 0 errors（全站 pairs 23,068、v87）**。
- 紀律：只改 `_src/render_canonical_cb.py`（+252／−4 行；379→627 行）＋新增本報告；
  `_src/extract_blocks.py` **未改**（API 原樣即可用）、未改 `定稿/*.jsonl`、未改 docs 其他書、
  未改其他 generator；未 `git add`／`commit`／`push`。

---

## 0. 驗收重點

| 項目 | 結果 |
|:--|:--|
| 四書離線對照（全 8,308 row／15,703 pair） | pair 數差 0、段別差 0、錨點差 0、補註差 0；內容差異 152 筆全部屬可接受格式差（0.97%），**真差異 0** |
| yeshu 實際重建 pair 數 | **5,271 → 5,271**（逐頁相同；測試前 24h 基準 5,271 吻合） |
| yeshu pair anchors | 14 檔逐頁 pair id 序列 **完全相同**（5,271/5,271） |
| yeshu nav／manifest | `docs/nav.json`、`docs/search/manifest.js` **byte 相同** |
| yeshu 頁面差異 | 9/14 檔 byte 相同；5 檔只因清掉尾端空白／段別標記／markdown 而變小（共 −161 B），pair 級差異 13 筆、0 真差異 |
| yeshu 搜尋索引 | entries 5,271＝5,271；頁面／錨點 5,271/5,271 相同；原文欄 5,271/5,271 相同；白話欄 10 筆變（同上清理） |
| 全站 validate（測試後） | `pages 116 (all html 121) anchors 111 pairs 23068 brbr 0 punct 0 search 23068 searchbad 0 errors 0 warns 3 v87`，rc=0 |
| 既有測試 `_src/test_extract_blocks.py` | **PASS**（結構／內容／補註全綠；docs 差異已分類） |

---

## 1. 範圍與紀律

### 1.1 接線範圍

| 書 | 本輪改動 | docs 是否重建 |
|:--|:--|:--|
| yeshu（業疏） | 程式切換＋**實際重建一次**（驗收） | **是**（保留，見 §4.5） |
| jieshu（戒疏） | 程式切換＋離線對照 | 否（依指示不重建） |
| nicao（尼鈔） | 程式切換＋離線對照 | 否 |
| yichao（義鈔） | 程式切換＋離線對照 | 否 |
| xingshichao（行事鈔） | **未接線**（仍走凍結 legacy；網站由合編本生成器 `site_hebian2.py`／`site_hebian_chapters.py` 負責） | 否 |
| zhichi（資持記） | 不在本 generator 範圍 | 否 |

### 1.2 測試紀律

- 測試前已備份 `docs/yeshu/`、`docs/nav.json`、`docs/search/yeshu.js`、
  `docs/search/manifest.js` 到 `_備份_renderer接線_test/`（還原指令見 §4.5）。
- 先切 yeshu 並實測通過，才把 jieshu／nicao／yichao 的一行接線加進 `WIRED_BOOKS`；
  三書**只保留程式切換與離線對照結果，沒有重建它們的 docs**。
- 全程 `python -X utf8`；產物驗證使用 `validate_site.py`（全站）與自建離線對照器。

---

## 2. 改了什麼

### 2.1 `pairs()` 接線（`_src/render_canonical_cb.py`）

| 位置 | 改動 |
|:--|:--|
| imports | 新增 `import extract_blocks as EB`、`import collections` |
| `WIRED_BOOKS`（新增） | `('jieshu', 'yeshu', 'nicao', 'yichao')` — 本輪接線的四書 |
| `pairs_legacy(row)`（新增） | 接線前的 `pairs()` 原封不動凍結改名；**只供 `--compare` 對照**，不再上線 |
| `pairs(book, row)`（改寫） | 接線四書 → `EB.extract_blocks(book, row)` 轉成 `(b.label, b.display_source, b.translation, b.note)`；未接線書（行事鈔）→ `pairs_legacy(row)` |
| `main()` 兩個呼叫點 | `pairs(r)` → `pairs(book, r)`（標籤統計、輸出 pair 各一處） |

**刻意不動**（與接線前完全相同）：

1. **pair 順序／pair 數**：一 segment 一 block，`extract_blocks` 實測 15,703/15,703 對齊舊 pairs。
2. **id 規則**：`make_id()` 仍用 `site_assets.uid('u', key, seg+1)`＋頁內 `-N` 去重；
   `extract_blocks.Block.anchor_id` 與舊 base 規則相同，本輪只當驗證數據，不替換 `make_id`。
3. **note 掛法**：段級 note 掛該 pair、row 級 note 掛該 row 最後一個 pair（段級在前），
   與舊邏輯一致（四書全量 note 0 差異）。
4. **標籤政策**：整卷只有一種段別時不逐段標、改在 byline 說明；`LABELS` 白名單與
   「不在白名單 → 疏文」不變。
5. **section／卷篇邏輯**：`build_section_marks()`、戒疏篇界、業疏卷三補正、
   跨卷「（續）」計算、`chunk_of()`、頁導覽全部未動。
6. **輸出格式**：`fmt()`、`PC`／`OC`、`.pair.missing` 空譯政策、`.new` → `--apply` 原子替換不變。

**唯一行為差異（來源＝抽取器的既有清理規則）**：原文與白話多剝了
「頭尾空白／段別標記外洩／markdown 殘留」（見 §3）；這些在抽取器報告中已定義並測試過。

### 2.2 `--compare` 離線對照器（新增）

```powershell
python -X utf8 _src/render_canonical_cb.py --compare                 # 四書全 row，只讀
python -X utf8 _src/render_canonical_cb.py --compare --book yeshu    # 單書
python -X utf8 _src/render_canonical_cb.py --compare --compare-json PATH   # 另存完整 JSON
```

- 對照 `pairs_legacy(row)` 與 `EB.extract_blocks(book, row)`，逐 row／逐 segment 比：
  **pair 數、段別、原文顯示、白話、補註、錨點 base**。
- 差異分類（依「可逆性」判斷，無法還原即真差異）：

| 分類 | 意義 |
|:--|:--|
| `exact` | 完全相同 |
| `outer_ws` | 只差頭尾空白（舊 `fmt()` 會變出尾端 `<br>`） |
| `ws_only` | 只差空白／換行 |
| `seg_label` | 舊字串多了 `【疏文】` 等段別標記 metadata |
| `markdown` | 舊字串多了 markdown 殘留（程式圍欄、`> `、`* `／`- `、反引號、`**`） |
| `seg_label+markdown` | 兩者都有 |
| `punct_format` | 漢字序列相同、只差標點格式 |
| `TRUE_DIFF` | 以上皆非＝真差異 |

- 有任一真差異／pair 數差／段別差 → 印明細並以 **rc=1** 結束（本輪實測 rc=0，耗時約 1.9 秒）。

### 2.3 未改動

- `_src/extract_blocks.py`：**未改一行**（現有 API 已足夠，無需動介面）。
- `_src/test_extract_blocks.py`：未改，接線後重跑仍 **PASS**。
- `定稿/*.jsonl`、`docs/jieshu`、`docs/nicao`、`docs/yichao`、`docs/hebian`、其他 generator：未改。
- `_src/rebuild_after_edit.py`：未改（其 `UNSAFE = {jieshu, nicao, yichao}` 名單仍正確，見 §5）。

---

## 3. 四書離線對照（全 row）

指令：`python -X utf8 _src/render_canonical_cb.py --compare --compare-json _備份_renderer接線_test/compare_四書_final.json`
（完整 JSON 在 `_備份_renderer接線_test/compare_四書_final.json`）

### 3.1 統計表

| 書 | rows | pairs（舊） | pairs（新） | pair 數差 | 段別差 | 錨點差 | display 非 exact | translation 非 exact | note 非 exact |
|:--|--:|--:|--:|--:|--:|--:|:--|:--|--:|
| jieshu | 4,555 | 7,836 | 7,836 | 0 | 0 | 0 | 67（outer_ws） | 1（markdown） | 0 |
| yeshu | 2,670 | 5,271 | 5,271 | 0 | 0 | 0 | 3（outer_ws） | 10（5 seg_label＋5 markdown） | 0 |
| nicao | 809 | 1,503 | 1,503 | 0 | 0 | 0 | 69（outer_ws） | 2（seg_label） | 0 |
| yichao | 274 | 1,093 | 1,093 | 0 | 0 | 0 | 0 | 0 | 0 |
| **合計** | **8,308** | **15,703** | **15,703** | **0** | **0** | **0** | **139** | **13** | **0** |

- 差異 152／15,703 pair ＝ **0.97%**，全部可逆（剝掉 metadata／markdown／頭尾空白後字串相等）。
- **TRUE_DIFF 0、pair 數差 0、段別差 0、錨點差 0**（`SA.uid` base 與 `Block.anchor_id` 全同）。

### 3.2 原文顯示（display）139 筆：只有頭尾空白

| 書 | 筆數 | 尾端型態 |
|:--|--:|:--|
| jieshu | 67 | `\n` 53、ASCII 空白 10、`\n\u3000` 2、`\n\u3000\u3000` 2 |
| yeshu | 3 | `\n` 3 |
| nicao | 69 | `\u3000\u3000` 69（多為同一 row 的多段） |
| yichao | 0 | — |

效果：舊 `fmt()` 會把尾端空白／換行轉成 `<br>`，舊頁面因此多一個無意義的尾端換行；
新 `clean_display` 剝掉頭尾空白 → 少一個 `<br>`。**文字本身一個字都沒變**（其餘 15,564 pair 的
display 完全 exact）。例（yeshu `u04a-0009`）：

```text
舊：<div class="o shu">【疏文】注中分二：先引文證，後隨義開之。<br></div>
新：<div class="o shu">【疏文】注中分二：先引文證，後隨義開之。</div>
```

### 3.3 白話（translation）13 筆：段別標記／markdown 殘留

| 書 | key | seg | 分類 | 差異內容 |
|:--|:--|--:|:--|:--|
| jieshu | `20b_卷四下之二_0085` | 1 | markdown | 尾端 `> [校註]：…` → `[校註]：…`（`> ` 引註標記） |
| yeshu | `07b_卷二之一_0044` | 0 | seg_label | 文中 `\n【疏文】` → `\n` |
| yeshu | `業疏-G09` | 0 | markdown | 尾端程式圍欄（三反引號） |
| yeshu | `15a_卷三之四_0019` | 0 | seg_label | 文中 `\n【記文】` → `\n` |
| yeshu | `AA-業疏-G08-1` | 14 | seg_label | `「【疏文】` → `「` |
| yeshu | `18b_卷四之一_0026` | 0 | seg_label | `\n\n【記文】` → `\n\n` |
| yeshu | `18b_卷四之一_0070` | 0 | seg_label | `\n【記文】` → `\n` |
| yeshu | `22a_卷四之五_0005` | 1 | markdown | `* 餓鬼偈說…` → `餓鬼偈說…`（`* ` 項目符號） |
| yeshu | `22a_卷四之五_0011` | 0 | markdown | `\n* 第一種…` → `\n第一種…` |
| yeshu | `22a_卷四之五_0039` | 1 | markdown | `- 第一句…` → `第一句…` |
| yeshu | `22b_卷四之五_0068` | 1 | markdown | `   - 前「緣」…` → `前「緣」…`（巢狀項目符號） |
| nicao | `GAP02-1` | 0 | seg_label | 獨立行 `【鈔文】` 整行移除 |
| nicao | `GAP10-1` | 4 | seg_label | 譯文內 `【鈔文】` metadata 移除 |

這些都是 AGENTS §3.2／抽取器報告定義的 metadata／markdown 清理，屬**預期改善**；
7 筆是段別標記外洩（舊頁面會直接顯示「【記文】」字樣）、6 筆是 markdown 殘留（舊頁面會顯示
`* `、`> `、程式圍欄等字元）。清理後文字內容不變。

### 3.4 補註、段別、錨點

- 補註：四書 15,703 pair 全 **exact**（段級／row 級掛法與舊邏輯一致）。
- 段別：0 差異（四書資料 label 全在白名單，無回退）。
- 錨點：舊 base `SA.uid('u', key, seg+1)` 與 `Block.anchor_id` **15,703/15,703 相同**
  （頁內 `-N` 去重仍由 `make_id()` 負責，未改）。
- pair 數：0 row 差異（無漏段、無重複段）。

### 3.5 結論

> 接線後 pair 結構（數量／順序／段別／錨點／補註）與舊邏輯完全一致；內容差異全部是
> 抽取器對「段別 metadata 外洩、markdown 殘留、頭尾空白」的既有清理，皆可逆、無真差異。

---

## 4. yeshu 實測（render → split → chapters → search → validate）

### 4.1 基線：先用舊碼重跑一次，確認 byte 可重現

為確認「重構前後」比較可信，先用**接線前舊碼**跑完整 yeshu 管線
（清空 `docs/yeshu/` → `render_canonical_cb.py --book yeshu --apply` →
`nav_set_vols`（yeshu.vols＝卷一～卷四）→ `split_by_section.py yeshu` →
`site_chapters.py --book yeshu` → `build_search_index.py --only yeshu`），
與測試前備份比對：

| 項目 | 結果 |
|:--|:--|
| `docs/yeshu/` 14 檔 | **14/14 byte 相同**（含 index.html） |
| `docs/nav.json` | byte 相同 |
| `docs/search/yeshu.js` | byte 相同 |
| `docs/search/manifest.js` | byte 相同 |
| 管線輸出 | render TOTAL pairs 5,271、split 13 篇頁 5,271 段、chapters 13 章節 5,271 段、search entries 5,271 |
| validate | rc=0、pairs 23,068、search 23,068、errors 0 |

→ 管線確定性良好、基線可信（phaseA 產物保存在 `_備份_renderer接線_test/runs/phaseA_old/`）。

### 4.2 新碼實跑（接線只含 yeshu 時）

同樣六步（指令同 §4.1），使用已接線的 `render_canonical_cb.py`：

| 步驟 | 結果 |
|:--|:--|
| render | 卷一 1,369／卷二 1,140／卷三 1,504／卷四 1,258，**TOTAL pairs 5,271**、未譯 0、空原文 0 |
| split | 4 卷 → 13 篇頁、**5,271 段** |
| chapters | 13 章節頁、**5,271 段** |
| search | 13 頁、5,271 pair、5,271 entries；`verify: entries 23068 anchor_bad 0 text_bad 0` |
| validate | `pages 116 (all html 121) anchors 111 pairs 23068 brbr 0 punct 0 search 23068 searchbad 0 errors 0 warns 3 v87`，**rc=0** |

### 4.3 與測試前（舊碼）逐項比對

| 項目 | 舊碼（測試前備份／phaseA） | 新碼（phaseB） | 判定 |
|:--|:--|:--|:--|
| `docs/yeshu` pair 總數 | 5,271 | 5,271 | ✅ 相同 |
| 逐頁 pair 數 | p001 448／p002 921／p003 4／p004 654／p005 482／p006 1,504／p007 335／p008 116／p009 368／p010 69／p011 72／p012 273／p013 25 | 全部相同 | ✅ 相同 |
| 逐頁 pair id（anchors）序列 | 5,271 個 | 完全相同 | ✅ 相同 |
| pair 順序 | — | 不變 | ✅ 相同 |
| `docs/nav.json` | — | byte 相同 | ✅ 相同 |
| `docs/search/manifest.js` | — | byte 相同 | ✅ 相同 |
| `docs/search/yeshu.js` | 3,994,554 B | 3,994,407 B | 差異見下 |
| `docs/yeshu` 頁面 bytes | — | 9/14 檔 byte 相同；5 檔變小共 −161 B | 差異見下 |

**頁面／搜尋索引的內容差異（全部屬預期清理，0 真差異）**：

- pair 級差異 **13 筆**：3 筆原文尾端空白（少一個 `<br>`）、5 筆白話段別標記、5 筆白話 markdown；
  逐筆明細在 `_備份_renderer接線_test/runs/phaseB_new_yeshu/diff_detail.json`。
- 變動頁面（5 檔）：`p002.html` −8 B、`p004.html` −19 B、`p006.html` −28 B、
  `p007.html` −24 B、`p012.html` −82 B；`p001/p003/p005/p008/p009/p010/p011/p013/index` byte 相同。
- 搜尋索引：entries 5,271＝5,271、頁面／錨點 5,271/5,271 相同、原文欄 5,271/5,271 exact；
  白話欄 10 筆變（＝上述 yeshu 的 5 seg_label＋5 markdown，逐筆見 `diff_detail.json`）。
- 差異對照（白話）與白話文句本身無關，清理後即為抽取器的應有輸出（同 §3.3）。

### 4.4 重構後最終碼再驗一次

`WIRED_BOOKS` 擴成四書後（yeshu 分支不變）再渲染一次：

```powershell
python -X utf8 _src/render_canonical_cb.py --book yeshu      # 只產生 .new，不替換
```

四卷 `.new` 與 phaseB 的 render 產物 **byte 完全相同**（.new 已刪除）；
`python -X utf8 _src/validate_site.py` 再跑仍 **rc=0（pairs 23,068、v87、errors 0）**。

### 4.5 測試後工作區狀態（保留本次 yeshu 重建結果）

```text
 M docs/search/yeshu.js
 M docs/yeshu/p002.html
 M docs/yeshu/p004.html
 M docs/yeshu/p006.html
 M docs/yeshu/p007.html
 M docs/yeshu/p012.html
（docs/nav.json、docs/search/manifest.js 未變；其他書未動）
```

- 保留理由：全部差異皆為預期清理、validate 全綠、pair 數／anchors 不變；這是新抽取規則的
  第一個實際落地頁。
- 若要**回滾到測試前**（全部回到 git HEAD 內容）：

```powershell
Copy-Item -Recurse -Force "_備份_renderer接線_test/docs_yeshu/*" "docs/yeshu/"
Copy-Item -Force "_備份_renderer接線_test/nav.json" "docs/nav.json"
Copy-Item -Force "_備份_renderer接線_test/search_yeshu.js" "docs/search/yeshu.js"
Copy-Item -Force "_備份_renderer接線_test/search_manifest.js" "docs/search/manifest.js"
python -X utf8 _src/validate_site.py
```

---

## 5. 未切書（jieshu／nicao／yichao）的風險

程式已經切換（`WIRED_BOOKS` 四書），但**沒有重建**這三書的 docs。風險如下：

1. **三書 docs 仍是舊內容**（預期中的新舊差，尚未反映）：
   - jieshu：display 67 段尾端 `<br>`、白話 1 段 markdown；
   - nicao：display 69 段尾端 `<br>`、白話 2 段段別標記；
   - yichao：無差異（接線對它零影響）。
2. **jieshu 的 docs 與 generator 目前輸出存在既有差（非本輪造成）**：
   `docs/jieshu` 合計 **7,837 pair**，但 renderer 由定稿只能產生 **7,836 pair**
   （既有跨頁重疊／人工切分差；agent-6 報告也記錄 docs 有重複 pair、unique 7,829＝block unique）。
   若用通用流程重建 jieshu，pair 數會 7,837→7,836，`validate_site.py` 的
   `EXPECT_PAIRS=23068` 會以 23,067 擋下 → 需人工裁決（保留舊重複 pair 或同步更新預期／
   調整切頁流程），**不能直接套自動重建**。
3. **nicao／yichao 是人工切分頁，不可套通用 split 流程**：
   - `docs/nicao`：34 html／33 章節（1,503 pair）；
   - `docs/yichao`：18 html／17 章節（1,093 pair，卷上／卷中另有內嵌切分）。
   通用 `split_by_section.py`／`site_chapters.py` 會依原典卷／篇重切頁，可能改變章節、
   頁面與錨點 URL；必須沿用各自的人工切分流程，只把 pair 內文換成新抽取結果。
4. **`rebuild_after_edit.py` 仍把三者標 UNSAFE**：本輪沒有改它，名單仍正確；
   三書上線前不要用 `--book all` 自動重建。
5. **錨點 URL**：pair 錨點本身規則未變（同 key/seg）；但若重建時頁面／章節切法改變，
   分享出去的 `pNNN.html#uXXXX` 連結仍可能因頁碼改號而失效，需人工比對。
6. **跨頁重疊 row**（renderer 依 raw 區間重疊選入）：既有行為，本輪未改；
   四書離線 pair 數 0 差、yeshu 實測 0 差，但 jieshu 的 docs 重複 pair 是資料／流程層舊問題。

---

## 6. 後續逐書上線步驟

建議順序：**yeshu（已完成）→ jieshu → nicao → yichao**；每書完成才動下一書。

### 6.1 共通前置（每書）

```powershell
# 1) 備份（page、nav、search）
#    建議 _備份_renderer接線_<book>_<YYYYmmdd_HHMMSS>/
# 2) 定稿是否變動：python -X utf8 _src/render_canonical_cb.py --compare --book <book>
#    （必須 rc=0；若 TRUE_DIFF 出現，先停下來查資料／抽取器）
# 3) 先只產生 .new、不 --apply：
python -X utf8 _src/render_canonical_cb.py --book <book>
#    比對：TOTAL pairs 是否＝預期（jieshu 7,836；nicao 1,503；yichao 1,093）、
#          卷頁 pair id 是否與 --compare 的錨點一致
# 4) 確認後再 --apply；依該書人工切分流程套用（見下）
# 5) 重建該書搜尋索引：python -X utf8 _src/build_search_index.py --only <book>
# 6) 全站驗收：python -X utf8 _src/validate_site.py
#    （pair 總數不變：目前 23,068；若該書 pair 數改變，需先人工核對再更新 EXPECT_PAIRS）
```

### 6.2 各書特別注意

| 書 | 預期 pair | 前置 | 切頁流程 | 風險 |
|:--|--:|:--|:--|:--|
| yeshu | 5,271 | 已完成 | 已用 `render→split_by_section→site_chapters` | 無（validate 全綠） |
| jieshu | renderer 7,836（docs 現 7,837） | 先裁決 7,837 vs 7,836 | 既有 13 章節人工切分 | pair 數變動、既有重複 pair、validate EXPECT_PAIRS |
| nicao | 1,503 | compare rc=0 | **人工切分 33 章節**，不可直接跑 `site_chapters` | 切頁/錨點、8/9 切分人工紀錄 |
| yichao | 1,093 | compare rc=0 | **內嵌切分 17 章節**，不可直接跑通用 split | 內嵌切分規則、頁面結構 |

### 6.3 全站收尾（四書都上線後）

1. 全站 `validate_site.py` 0 errors、pairs/search 總數一致（目前 23,068、v87）。
2. 更新 `docs/search/manifest.js`（`build_search_index` 會自動處理；單書 `--only` 已保留其他書）。
3. 視情況把 `_src/rebuild_after_edit.py` 的 UNSAFE 名單調整（nicao/yichao 若有自動流程）。
4. 四書＋行事鈔（合編本 generator）都改走 `extract_blocks` 後，可移除 `pairs_legacy()` 與
   `--compare` 所用的 legacy 分支（本輪先保留作審計基線）。
5. 才會需要 `git add`／commit（本輪未做）。

---

## 7. 未解風險與限制

1. **分類器是「可逆性」判定**：`--compare` 以「剝 metadata／markdown／空白後是否相等」為
   「可接受」，無法還原者一律 `TRUE_DIFF`。本輪四書 TRUE_DIFF 0，但若資料日後新增特殊格式
   （例如真的以 `*` 開頭當內文的段落），可能被誤判為 markdown 清理 → 需人工看樣本。
2. **只實測 yeshu**：jieshu／nicao／yichao 只有離線對照，沒有實際 render／切頁驗證；
   三書頁面結構（人工切分）可能與通用流程不同（見 §5）。
3. **jieshu 既有 7,837 vs 7,836 未解**：本輪不動資料與人工切分，需後續人工裁決。
4. **行事鈔未接線**：仍走 `pairs_legacy()`；其 docs 由合編本生成器產出（合編本 pair 為 row 級，
   與本 generator 不同層），不在本輪範圍。
5. **`pairs_legacy()` 留在檔內**：目前只被 `--compare` 使用，屬審計用死碼；四書上線完、
   行事鈔也接好後再刪。
6. **尾端 `<br>` 移除屬版面差異**：目前 validate 沒有檢查尾端 `<br>`；若有下游（例如 PDF／匯出）
   依賴舊版多出的尾端換行，需留意（匯出應以定稿為來源，不受影響）。
7. **備份目錄**：`_備份_renderer接線_test/` 約 16 MB（docs/yeshu 完整備份＋yeshu.js＋兩次
   管線產物），未列入 git（`.gitignore` 沒有 `_備份*`，會顯示為 untracked）。保留與否由 lead 決定；
   若不保留，至少先確認 docs/yeshu 重建結果已 commit 或已接受。
8. **`--compare` 依賴 `定稿` 與 `_結構行` 現況**：若定稿再被其他流程修改，重跑 `--compare`
   應仍 PASS（清理差異可能變多）；若 `_結構行` SHA 過期不影響本 generator（它不使用
   `structural_guess`），但如需一致，先跑 `extract_blocks.check_structure_index_fresh()`。

---

## 8. 檔案清單與證據

### 8.1 異動檔案

| 檔案 | 變更 |
|:--|:--|
| `_src/render_canonical_cb.py` | 修改（+252／−4 行；379→627 行）：`pairs()` 接 extract_blocks、`pairs_legacy()` 凍結、`--compare` 離線對照器、兩個呼叫點 |
| `_src/REPORT_6b_renderer接線.md` | 新增（本報告） |
| `_src/extract_blocks.py` | **未改** |
| `docs/yeshu/`、`docs/search/yeshu.js` | 重建結果（yeshu 實測保留；見 §4.5 清單與回滾） |
| `定稿/*.jsonl`、其他 docs 書、其他 generator | **未改** |

### 8.2 證據目錄（`_備份_renderer接線_test/`，未提交）

| 路徑 | 用途 |
|:--|:--|
| `docs_yeshu/`（14 檔） | 測試前 `docs/yeshu` 完整備份（回滾用） |
| `nav.json`／`search_yeshu.js`／`search_manifest.js` | 測試前 nav／搜尋索引備份（回滾用） |
| `baseline_metrics.json` | 測試前 docs/yeshu 每頁 pair 數、pair id、sha256 |
| `compare_四書_final.json` | `--compare` 四書完整對照 JSON（差異逐筆 old/new） |
| `runs/phaseA_old/` | 舊碼回歸：render 卷頁、metrics、nav、四步 log、validate.log |
| `runs/phaseB_new_yeshu/` | 新碼實測：render 卷頁、metrics、nav、四步 log、validate.log、`diff_detail.json`（頁面／搜尋索引逐筆差異） |

### 8.3 驗收指令與結果

```powershell
python -X utf8 _src/render_canonical_cb.py --compare
# → 四書 8,308 rows／15,703 pairs；pair數/段別/錨點差 0；真差異 0；VERDICT: PASS；rc=0（約 1.9 秒）

python -X utf8 _src/test_extract_blocks.py
# → VERDICT: PASS（結構／內容／補註全綠）

python -X utf8 _src/validate_site.py
# → pages 116 (all html 121) anchors 111 pairs 23068 brbr 0 punct 0
#   search 23068 searchbad 0 errors 0 warns 3 v87；rc=0
```

> `warns 3` 是既有 `SIZE`（jieshu/p001 1.12 MB、jieshu/p009 1.01 MB、yeshu/p006 1.04 MB），
> 非本輪新增。

---

## 9. 重跑方式（本輪指令摘要）

```powershell
# A. 四書離線對照（只讀）
python -X utf8 _src/render_canonical_cb.py --compare --compare-json _備份_renderer接線_test/compare_四書_final.json

# B. yeshu 實跑（本輪已執行；重跑前先備份 docs/yeshu、docs/nav.json、docs/search/yeshu.js）
#    清空 docs/yeshu/ 後：
python -X utf8 _src/render_canonical_cb.py --book yeshu --apply
#    docs/nav.json：yeshu.vols ← render_canonical_cb.BOOKS['yeshu']['vols']（卷一～卷四）
python -X utf8 _src/split_by_section.py yeshu
python -X utf8 _src/site_chapters.py --book yeshu
python -X utf8 _src/build_search_index.py --only yeshu
python -X utf8 _src/validate_site.py

# C. 最終碼回歸（會寫 .new，確認後刪除）
python -X utf8 _src/render_canonical_cb.py --book yeshu
```

### 結論

- P0 接線完成：四書「定稿 row → pairs」已與 `extract_blocks.py` 共用同一套抽取規則；
  pair 數／順序／段別／錨點／補註全部不變，內容差異僅為既定的 metadata／markdown／尾端空白清理。
- yeshu 實際重建驗證通過（5,271 pairs、anchors 全同、全站 validate 23,068／v87／0 errors）。
- jieshu／nicao／yichao 只保留程式切換與離線對照，**未重建 docs**；三書上線需依 §5／§6
  的人工切分與 pair 數差異逐書處理。
