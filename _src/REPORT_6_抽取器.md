# 6. 單一區塊抽取器（API ＋ 驗證）報告

- 日期：2026-12-01（資料快照：定稿 14,462 row／24,395 block；`定稿/_結構行` rules_version=1，SHA 相符 6/6）
- 範圍：只建「單一區塊抽取器」與驗證，**不接線既有 generator、不改 docs／定稿／其他 agent 檔案**
- 新增檔案（皆為 UTF-8／LF）：
  - `_src/extract_blocks.py` — 抽取器 API ＋ CLI（只讀）
  - `_src/test_extract_blocks.py` — 六書全 row 驗證＋docs 抽樣比對（只讀）
  - `_src/REPORT_6_抽取器.md` — 本報告
- 驗收指令與結果：

```powershell
python -X utf8 _src/extract_blocks.py --book yeshu --key 21b_卷四之四_0042   # → 3 blocks JSON
python -X utf8 _src/extract_blocks.py --stats                              # → 六書統計（約 2 秒）
python -X utf8 _src/test_extract_blocks.py                                 # → VERDICT: PASS（約 9 秒）
```

---

## 1. API

### 1.1 單一入口

```python
import extract_blocks as EB
blocks = EB.extract_blocks('yeshu', '21b_卷四之四_0042')   # book_id 或中文書名都可
blocks = EB.extract_blocks('業疏', row_dict)               # 也可直接給 row dict
```

`extract_blocks(book, row_or_key) -> list[Block]`；`Block` 為 frozen dataclass，欄位如下：

| 欄位 | 語意 |
|:--|:--|
| `key` | unit key；同一 row 的所有 block 相同 |
| `seg` | 0 起算 segments 索引；無 segments 的 row 只有 1 個 block，`seg=0` |
| `label` | 段別；白名單＝疏文／記文／鈔文／律文／註文／序文／羯磨文 |
| `source` | 段級 `source`（原文權威；只剝段別前綴）；無 segments 用 `row.source` |
| `display_source` | 網站原文句讀＝段級 display_source（含句讀時），否則回退 `source` |
| `translation` | 段級白話，剝段別標記＋markdown 殘留；無 segments 用 `row.translation` |
| `note` | 段級 note 掛該 block；row 級 note 掛該 row 最後一個 block（兩者都有時段級在前） |
| `structural_guess` | `卷題／篇題／目次／底本／作者／篇頭` 或 `''`（一般正文） |
| `anchor_id` | 穩定 HTML id；實測與 `site_assets.uid('u', key, …)` 24,395/24,395 相同 |

輔助 API（同一模組）：

| 函式 | 用途 |
|:--|:--|
| `load_book(book)`／`get_row(book, row_or_key)`／`iter_rows(book)` | 定稿讀取（有快取；不寫檔） |
| `blocks_json(book, row_or_key)` | Block → JSON 友善 dict |
| `reconstruct_row(book, row_or_key)` | 由 blocks 反推 row 的 source／translation／display_source，並回報 raw／clean 兩層比對狀態與串接符號 |
| `book_stats(book)`／`all_stats()` | 單書／六書統計（block 數、段別、結構、補註、清理、重建吻合率） |
| `load_structure_index()`／`set_structure_index()`／`structure_index_meta()`／`check_structure_index_fresh()` | agent-5 `定稿/_結構行` 的讀取、注入、SHA 新鮮度檢查 |
| `clean_source`／`clean_display`／`clean_translation`／`clean_note`／`strip_seg_labels` | 清理規則（純函式，可單獨測） |

CLI 範例（`--stats --json` 可輸出機器可讀統計）：

```powershell
python -X utf8 _src/extract_blocks.py --book yeshu --key 21b_卷四之四_0042
python -X utf8 _src/extract_blocks.py --stats
python -X utf8 _src/extract_blocks.py --stats --book zhichi --json
```

---

## 2. 規則

### 2.1 抽段

1. 有 `segments` → **每段一個 block**；無 `segments` → 整 row 一個 block（目前只有資持記 322 個 row 走此路徑）。
2. `label` 先取段級；不合法才退回 row.label，再退回該書預設（資持記＝記文，其餘＝疏文）。本次六書 **label 回退 0 筆**（資料本身 label 全合法）。
3. block 數與 segments 數一致（無 segments 視為 1）；`seg` 依原 segments 順序。

### 2.2 清理

- **原文（source／display_source）**：只正規化換行、剝開頭段別前綴與外圍空白；不改內文（原文權威）。
- **白話（translation）**：
  - 段別標記 `【疏文】【記文】【鈔文】【律文】【註文】【序文】【羯磨文】` 一律剝除。資料中有 **1,101 處**標記不在段首，是 row 級白話直接串接各段時外洩進來的 metadata（不是內文），故白話採「任何位置都剝」。
  - markdown 殘留：程式圍欄（業疏-G09 有 2 處 ```）／`> ` 引註標記（2 處附註、校註）／行首 `* `、`- ` 項目符號（數十處，集中於行事鈔 107/108/986/991、業疏 22a、資持記 6255 等段）／反引號／`**` 粗體／3 個以上連續換行壓成 1 空行。
- **note**：只正規化換行與外圍空白（補註有自己的「1. 」編號，不當 markdown 清）。
- 清理影響：白話有清理改動的 row 共 **2,260 筆**（行事鈔 1,182、戒疏 133、業疏 85、資持記 456、尼鈔 187、義鈔 217）；原文清理改動 0 筆。

### 2.3 顯示原文與補註

- `display_source` 規則與現行 `render_canonical_cb.py` 的 `pick()` 相同：段級 display_source 有句讀就用，否則用 source；單段 row 若段級沒存 display_source，用 `row.display_source`。
- 補註：段級 note 掛對應 block；row 級 note 掛最後一個 block；兩者都有時以換行併接於最後 block（段級在前）。與 `render_canonical_cb.py pairs()` 的掛法一致。

### 2.4 結構猜測（`structural_guess`）

- **外部優先**：`定稿/_結構行/`（agent-5 `_src/mark_structural.py` 產物）存在時優先採用：
  `{"book_id": "...", "source_sha256": "...", "rows": [{"key", "seg", "kind", "evidence", "note"}]}`；
  `seg=null` 表示整 row；kind 六類（卷題／篇題／目次／底本／作者／篇頭）直接採用。
  kind 為「科文／其它」（科判行、混行）時 `structural_guess` 留空，且**不再退回**內建樣式（尊重 agent-5 判斷）。
- **內建 fallback**（索引未列出的 row；或沒有索引檔時）優先序：
  目次 → 篇題／篇頭 → 卷題 → 底本 → 作者 →（戒疏）戒本八篇開篇＝篇頭。
  - 目次：`【目錄】／【條目】／【凡例】`、`目錄／條目／篇目` 短行、同一行 ≥2 個「篇第N」、行事鈔卷首連續篇名行。
  - 卷題：`四分律…卷X(之Y)`／`四分律行事鈔資持記上二6`／書名嵌在行首 20 字內（如尼鈔 `No. 724-A 四分律比丘尼鈔卷上`）。
  - 底本：`^底本`、`^No. N`（非卷題者）。
  - 作者：`南山三大部／五大部` 題署行、`沙門…撰／述` 署名行（含後面再接正文的混合段）。
  - 篇題：行事鈔 `1 標宗顯德篇(上一)`、業疏 `諸界結解篇第二`／`釋衣藥受淨篇`、尼鈔 `○勸學篇第一`、資持記 `N 釋X篇(卷)`、義鈔固定十六門名；篇題後仍接正文者標「篇頭」。
  - 戒疏：戒本八篇開頭「諸大德！是四波羅夷法…」等 9 段標「篇頭」（`render_canonical_cb.py` 也用它切節）。
- 限制：混合段（卷題／篇題後仍接正文，或資持記行內夾帶篇頭）只給一個 `structural_guess`，generator 若要出 `<h2>` 需自行切出標題。資持記有 61 個「行內夾帶篇頭／卷題」的混行被 agent-5 標為「其它」，本模組留空（待切行）。

### 2.5 錨點

`anchor_id = 'u' + ASCII 化(key) + (seg+1 if seg>0 else '')`，與 `site_assets.uid()` 完全相同（實測 24,395/24,395）。頁內去重（同名 id 加 `-N`）仍由 generator 負責。

---

## 3. 驗證結果

### 3.1 覆蓋率（六書全部 row）

| book | rows | blocks | 有 segments | 無 segments | label 分布 |
|:--|--:|--:|--:|--:|:--|
| xingshichao | 2,142 | 3,489 | 2,142 | 0 | 鈔文 3,489 |
| jieshu | 4,555 | 7,836 | 4,555 | 0 | 疏文 3,318／記文 3,292／註文 640／律文 574／序文 12 |
| yeshu | 2,670 | 5,271 | 2,670 | 0 | 疏文 2,754／記文 2,483／羯磨文 26／序文 8 |
| zhichi | 4,012 | 5,203 | 3,690 | 322 | 記文 5,203 |
| nicao | 809 | 1,503 | 809 | 0 | 鈔文 1,503 |
| yichao | 274 | 1,093 | 274 | 0 | 鈔文 1,093 |
| **合計** | **14,462** | **24,395** | **14,140** | **322** | 七類白名單，無其他 label |

其他：空原文 0；空白話 25（資持記 4144#0–4168#0 卷末校注／異體字表，AGENTS 0.5 不譯，抽取器如實保留）；有補註的 block 830；label 回退 0。

### 3.2 結構與錨點檢查（test A）

- block 數 == segments 數（無 segments 時 1）：14,462／14,462 全數符合。
- key／seg 順序、label 白名單、無空 label、無空 source／display_source：0 異常。
- `anchor_id` 與 `site_assets.uid` 對照：**24,395／24,395** 一致。

### 3.3 內容完整性（test B）

以「未清理段級資料（只剝段別標記 metadata）依原串接符號接回」比對 row 欄位：

| book | 原文 source 完全吻合 | 白話 translation 完全吻合 |
|:--|--:|--:|
| xingshichao | 2,141／2,142 | 2,142／2,142 |
| jieshu | 4,555／4,555 | 4,555／4,555 |
| yeshu | 2,670／2,670 | 2,670／2,670 |
| zhichi | 4,012／4,012 | 4,012／4,012 |
| nicao | 807／809 | 809／809 |
| yichao | 273／274 | 274／274 |

4 筆原文非完全吻合是**資料層段／row 內容不一致**（各差 1–7 個漢字，詳見 §4.1），不是抽取器漏段；白話全部 100% 吻合。

清理後重建只剩「段界空白／換行」與「段界 markdown」兩類格式差異（不影響內容）：

| book | source 空白差異 | translation 空白差異 | translation 段界 markdown |
|:--|--:|--:|--:|
| xingshichao | 0 | 60 | 2 |
| jieshu | 17 | 3 | 0 |
| yeshu | 41 | 1 | 0 |
| zhichi | 0 | 0 | 0 |
| nicao | 2 | 4 | 0 |
| yichao | 0 | 62 | 0 |

原因：清理會剝掉每個 block 邊界空白，而 row 級欄位的段界空白不是單一固定符號（有 `\n`、`\n\n\n\n`、`''` 混用），均一符號串接會有空白差；以「忽略全部空白」比對則全部相等。另有 `display_source` 非 exact 76 筆，其中 74 筆只差空白或標點（row 級句讀與段級句讀新舊版本不同），2 筆就是 §4.1 的資料列。

### 3.4 補註（test C）

- 段級 note 25（業疏），每筆都掛在對應 block：0 異常。
- row 級 note 808（行事鈔 260＋業疏 111＋資持記 437），每筆都掛在該 row 最後 block：0 異常。
- 有 note 的 block 830；沒有遺失或重複掛載。

### 3.5 docs page pair 抽樣比對（test D，六書各 5 段＝30 段）

docs 現況：`docs/jieshu`（13 頁／7,837 pair）、`docs/yeshu`（13／5,271）、`docs/nicao`（33／1,503）、`docs/yichao`（17／1,093）；行事鈔／資持記只有合編本 `docs/hebian`（35 頁／7,364 pair），故這兩書在合編本比對。

- 正式驗收 Run（seed=20261201，30 段）：**29 段 OK，1 段「docs 合併段」**，0 未解釋差異。
  - 合併段：資持記 key 4137 seg 0，位於 `docs/hebian/p035.html`，該 pair 是整段記文（block 是 pair 的一部分）；非內容差異。
- 壓力抽樣（另跑 2 次，各 60 段）：
  - seed=7：56 OK、4 合併段（皆資持記合編本）。
  - seed=12345：59 OK、1 合併段。
  - 合計 120 段抽樣，**0 筆未解釋差異**；四書單書頁抽樣全部「原文／白話一致」。
- docs pair 數 vs blocks 數：業疏 5,271＝5,271、尼鈔 1,503＝1,503、義鈔 1,093＝1,093 完全一致；戒疏 docs 7,837 vs blocks 7,836，差來自 docs 既有跨頁重疊／重複 pair（8 個重複、unique 7,829＝block unique 7,829），不是抽取器少段。
- 已知 docs 生成器現行行為：合編本記文 pair 以「整 row」為單位（未按 segments 拆），所以資持記抽樣會出現「docs 合併段」；若接線改成 per-block，合編本 pair 數會改變（見 §5 風險）。

### 3.6 API／CLI（test E）

- `extract_blocks(row)` 與 `extract_blocks(key)` 結果一致；中文書名（業疏）可解析；未知 key 正確拋 `KeyError`。
- 結構索引注入（段 0／段 1）生效；`set_structure_index(None)` 可重置回自動讀檔。
- 內建樣式 fallback（模擬沒有 agent-5 索引）：6 個代表性案例全符合（戒疏作者／底本、行事鈔篇題、資持記篇頭、尼鈔篇題、義鈔篇題）。
- CLI `--book/--key` 與 `--stats --json` 輸出皆為合法 JSON。

### 3.7 agent-5 `定稿/_結構行`（test F）

- 6 檔（`_src/mark_structural.py`，rules_version=1，合計 383 筆）；`source_sha256` 與現行定稿 **6／6 相符**。
- 索引 kind 對照：六類 300 筆 → `structural_guess` 全部一致；「科文／其它」83 筆 → 全部留空（外部優先，不退回內建樣式）；索引 key 在定稿查無者 0 筆。
- `check_structure_index_fresh()` 可隨時檢查索引是否過期（定稿若再被修改，會回報 SHA 不符）。

### 3.8 結構猜測分布（外部索引＋內建 fallback）

| book | 卷題 | 篇題 | 目次 | 底本 | 作者 | 篇頭 | 合計 |
|:--|--:|--:|--:|--:|--:|--:|--:|
| xingshichao | 1 | 61 | 60 | 1 | 3 | 0 | 126 |
| jieshu | 6 | 5 | 33 | 1 | 6 | 9 | 60 |
| yeshu | 1 | 9 | 1 | 0 | 3 | 4 | 18 |
| zhichi | 5 | 0 | 0 | 0 | 0 | 8 | 13 |
| nicao | 2 | 31 | 7 | 1 | 5 | 28 | 74 |
| yichao | 0 | 3 | 16 | 1 | 5 | 0 | 25 |
| **合計** | **15** | **109** | **117** | **4** | **22** | **49** | **316** |

（其餘 24,079 個 block 為一般正文，`structural_guess=''`。資持記只認出 13 個，因大部分篇頭黏在混行裡被 agent-5 標成「其它」，需後續切行，見 §7。）

---

## 4. 差異清單（逐項原因）

### 4.1 資料層：段級 source 與 row.source 不一致（4 筆，未修資料）

| book | key | 段級 source | row.source | 差異 | 建議 |
|:--|:--|:--|:--|:--|:--|
| xingshichao | `GAP08` | 「…是名賊住**者**…」 | 「…是名賊住**難**者…」 | 漢字差 1（row 多「難」） | row.source 與段級不同步；網站用段級 display，不影響顯示；列入 QC 待裁決 |
| nicao | `432` | 「名曰銅**𭉨**常噉舌根」 | 「名曰銅常噉舌根」 | 漢字差 1（段級有 Ext-B 字 `𭉨`） | 段級有句讀且字較全，建議以段級為準，row.source 待修 |
| nicao | `768` | 「柘鬬提奢物**〔舊云招提僧物是也〕**」 | 「柘鬬提奢物」 | 漢字差 8（段級有夾注） | 段級版本較全（夾注屬底本內容），row.source 待修 |
| yichao | `GAP13-12` | 「其人**尋**去後」 | 「其人去後」 | 漢字差 1（段級多「尋」） | row.source 與段級不同步；段級有句讀，網站用段級 |

> 這 4 筆是**資料本身**的不一致，抽取器照段級輸出（網站原文用 `display_source`）；不得用抽取器硬補 row.source。已在 test 中逐筆登錄為「已知例外」並印出。

### 4.2 格式層（非內容差異，不阻擋接線）

1. **段界空白／換行**：source 60 筆、translation 130 筆（見 §3.3 表）。清理逐 block 剝邊界空白，而 row 級欄位段界空白不是單一符號（`''`／`\n`／`\n\n\n\n` 混用），以忽略空白比對即全等。
2. **段界 markdown**：translation 2 筆（行事鈔 107、108 的白話在 row 級串接後，`* ` 項目符號落在段中間，清理後 block 依行首規則剝掉、串接結果少一個 `*`；內容文字相同）。
3. **display_source 句讀版本差**：76 筆非 exact，其中 74 筆只差空白或標點（例：尼鈔 30 筆 display 標點新舊不同、業疏 2 筆、義鈔 1 筆；均漢字序列相同），2 筆為 §4.1 資料列。這是「row 級 display」與「段級 display」兩版句讀的既有差異，接線時網站應以段級為準（本模組已如此）。
4. **docs 合併段**：資持記在 `docs/hebian` 的記文 pair 以整 row 為單位，抽到資持記 block 時會顯示「block 是 pair 的一部分」（3 次抽樣共 6 段），非內容差異。
5. **docs 既有重複 pair**：戒疏跨頁重疊／重複 8 個 pair（`今問諸大德…` 等短行在多頁重出），與抽取器無關；接線比對 pair 數時需以 unique 原文計。

### 4.3 其他已知限制

- 資持記 25 個空白話 block（4144–4168 卷末校注／異體字表）：依 AGENTS 0.5 不譯，抽取器保留 block 與原文，generator 接線時要維持「不譯、不進白話 pair 或顯示未譯」的既有政策。
- 資持記 61 個混行（行內夾帶卷題／篇頭）被 agent-5 標「其它」，`structural_guess` 留空；若 generator 要出篇標題，需先切行或改讀 `evidence`／`note`。
- 章節（卷／篇）marks 仍由 generator 掃 raw 決定；抽取器只提供 `structural_guess`，尚未把 section marks 一併集中（下一階段可做）。

---

## 5. 建議接線順序與風險

| 優先 | generator | 建議 | 風險 |
|:--|:--|:--|:--|
| **P0** | `_src/render_canonical_cb.py`（戒疏／業疏／尼鈔／義鈔） | 先把 `pairs(row)` 換成 `extract_blocks()`；逐頁比對 pair 數、原文／白話文字與 id，再 `--apply` | 低。`pairs()` 的 label／display pick／clean_tr／note 掛法與本模組幾乎同構；差異只有「段別標記全位置剝除」「markdown 清理」「單段 row display 回退」——會讓 1,101 處外洩標記與 2 處圍欄從頁面消失（改善）。驗證時注意 docs 既有跨頁重複 pair |
| **P1** | `_src/render_zhichi.py`（資持記） | 用 `extract_blocks()` 取代 `pair_text()`；決定「記文 pair 是否按 segments 拆」 | 中。資持記 3,690 個 row 有 5,203 個 block（多 1,191），若 per-block 會改變 pair 數；`合編本`／舊頁 grouping 要一起定案。322 個無 segments row 與 437 個 row note 需保留 |
| **P2** | `_src/site_hebian2.py`（合編本） | 先沿用 row 級記文 pair，只把「鈔文」換抽取器；確認鈔↔記對位不變 | 高。合編本依賴鈔／記 row 對位與章節重排；現在 docs 是 row 級 pair，改成 per-block 會牽動對位演算法 |
| **P3** | `_src/build_search_index.py`、`_src/render_static.py`、`_src/export_*` | 接在 P0/P1 之後重跑，比對搜尋索引與匯出文字 | 中。文字清理（段別標記、markdown、空白）會讓搜尋索引與舊快照有 diff，屬預期改善；需重跑而非手改 docs |

接線共同注意：

1. **pair 數會變**：只要把 row 級 pair 改 per-block，資持記與合編本 pair 數就會增加（行事鈔、戒疏、業疏、尼鈔、義鈔目前 docs 已是段級 pair，數量對得上）。
2. **空白話政策**：資持記 25 筆卷末校注要維持不譯；不要因為 block 化把空譯 pair 丟掉或補白話。
3. **補註渲染**：抽取器只給 note 純文字，`note_render.note_html()` 仍要保留（位置標示規則在該模組）。
4. **錨點**：`anchor_id` 已保證與 `site_assets.uid` 一致；但頁內重複 id 的 `-N` 去重仍在 generator，接線時要保留。
5. **結構索引新鮮度**：`定稿/_結構行` 以 `source_sha256` 記錄產生時的定稿；定稿若再被其他流程修改，先用 `check_structure_index_fresh()` 檢查，必要時請 agent-5 重跑 `mark_structural.py`。

---

## 6. 限制／未做事項

- **未接線任何 generator、未修改 docs／定稿／其他 agent 檔案**（依指示）；本報告所有數字皆為唯讀驗證。
- docs 比對為抽樣（正式 30 段＋壓力 120 段），非全量 diff；全量比對可在接線後以「頁面文字 hash」逐頁做。
- 結構索引若不存在或過期，只保證內建樣式的代表性案例；agent-5 的分類是外部資料，本模組只負責載入與套用。
- `docs` 只是輸出不是來源（AGENTS 0.5）：抽樣比對只用來確認抽取結果與現有頁面沒有異常落差，不作為補洞依據。
- 4 筆段／row 原文不一致需 QC 裁決，本輪未改任何資料。
- 混合段（卷題／篇題後接正文、資持記混行）目前只給單一 `structural_guess`；若要自動產生頁內 `<h2>`，下一階段需把「切標題」也納入抽取器（或 generator 依 `structural_guess` 自行切）。

---

## 7. 結論

- `extract_blocks.py` 已可在六書 14,462 個 row 上穩定抽出 **24,395 個 block**；block 數與 segments 完全對應，原文／白話內容可完整還原（原文 4 筆資料例外已逐筆說明、白話 100%），補註與錨點規則與現行 generator 相容。
- agent-5 的 `定稿/_結構行` 已可直接載入，六類 300 筆分類一致、科文／其它 83 筆正確留空、SHA 6/6 相符。
- `test_extract_blocks.py` 目前 **PASS**（結構／內容／補註全綠；docs 差異全部分類），可直接作為接線 P0（`render_canonical_cb.py`）前的回歸基線。
