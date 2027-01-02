# AGENTS.md — 南山律典白話專案：維護者手冊

最後更新：2027-01-02（§0.0 根治律；極簡科判樹 `定稿/<book>_kepan_tree.json` 為唯一權威；離線版不再處理；基準 30076）
對象：接手維護的人與 AGENT（不假設你是本專案專家）。
**第一次接手先看 §0.6 絕對禁區、§1.3 十五分鐘檢查、§2 兩遍流程、§2.2 操作指引；細節查 `_src/審閱翻譯流程手冊_20261220.md`（第二遍）與 `_src/翻譯流程_20261223.md`（第一遍），不要猜。**

專案現有 **八書**：六書（行事鈔、戒疏、業疏、尼鈔、義鈔、資持記）＋**南山律在家備覽略編（備覽，`beilan`）**＋**量處輕重儀（`t1895`）**；備覽與量處輕重儀只進網站，不在黑白影印版範圍（§3.1）。

| 章節 | 何時看 |
|:--|:--|
| §0 最高原則／§1 結構與檢查 | 開工前必讀（禁區、唯一資料來源、15 分鐘檢查） |
| §2 翻譯與審閱流程（兩遍） | 產材料、收翻譯／審閱回覆、要套用時——**必讀，勿混用** |
| §3 網站、出書與打包 | 改產生器／分冊／工具列／打包時 |
| §4 Git 紀律／§5 已知坑／§6 開工檢查 | 每次提交前、遇到怪象時 |
| §7 修訂歷程／§8 錯誤對照表 | 查歷史口徑、先查錯誤再停手 |
| §9 暫存檔防範／§10 Word 回流 | 收尾清理、使用者改 Word 交回時 |

---

## 0. 最高原則

**從根源徹底解決問題：改造成因，不修表象、不打補丁、不繞過。**

> 遇到段落錯置、重複或提示外洩等問題，先定位錯誤落在資料流哪一層（見 §5 第 9 條），**改造成因的那一層，不在下游渲染器反覆修補**；若同一錯象改完渲染器重出仍在，即表示根源在資料層，應停手回源頭處理。

### 0.0 根治律（硬性約束，2027-01-02 定案，開工前必核）

**只改成因，不改表象；只改規則，不改實例。**

1. 修正必須對所有書、所有科一體適用，且只落在產生器／工具的通用規則層。
2. diff 不得出現單科路徑、單科科名、單科欄位值，或任何「某一筆改為某值」的實例補丁。
3. 單筆錯誤不個別修復；由工具的通用機制明確排除並回報，或回源頭修產生它的規則。
4. 只能靠逐案改資料才能處理者（含底本疑似訛誤，§0.2），如實回報「這不是根治」並停手。

自查：讀 `git diff`——只描述「規則改了甚麼」才合格；讀得出「哪一科改了甚麼」即撤回重寫。

### 0.1 唯一資料來源

```text
定稿/*.jsonl              唯一資料來源（八書定稿，見 §1.1）
TXT_句讀校定/<book>.txt   底本原文（句讀校定本，raw 座標以此為準）
TXT/<書>.txt              CBETA 原始純文字（查證底本原字用）
```

- `docs/**/*.html`、`白話對照本/`、ZIP／Release 資產都是**產出**，不得手改，必須由產生器重建（見 §3）。
- 舊工作區資料（翻譯材料、舊網站頁、舊批次回覆等）已於 2026-12-20 交接清理全數刪除，不要再找、也不要拿任何產出反推原文。

### 0.2 底本原字不得逕改

- 看到疑似錯字先查 `TXT/<書>.txt` 原檔；原檔就是該字即**底本原字**，不得改成猜測字。要說「疑訛」須指出另一版本異文，否則只寫「底本如此」、必要時在譯文加括注。
- 例：`木作離意`、`今時諸寒`、`客此丘來`、`與曰衣賢者`、`口口提`、`五繫心貪利` 在 `TXT/04_四分律比丘尼鈔.txt` 原樣存在。

### 0.3 段別標籤

只使用：`【疏文】【記文】【鈔文】【律文】【註文】【序文】【說明】`。不要自創標籤。

### 0.4 驗收標準

```text
source == raw（定稿漢字序列與底本切片一致）
未定位 0、重疊 0
缺口如實列出，不得假補洞歸零
canonical_guard.py 八書 0 錯
validate_site.py errors 0
```

### 0.5 網站禁則

- **禁止直接改 `docs/**/*.html`**，禁止 regex patch HTML、手工補錨點。
- 網站只能由 `build_all.py` 或 `_src/審閱翻譯流程手冊_20261220.md` §2.7 的單書流程重建；錨點由標題生成，原文句讀用 `display_source`。
- 舊生成器（如已刪除的 `site2.py`）有頂層 `build()` 陷阱：**不要 import、不要 runpy、不要復活舊腳本**；不確定先讀手冊再動。

### 0.6 絕對不要動（禁區）

以下路徑／檔案無論如何不要刪、不要改名、不要移動，除非交付者當面指示：

- `.workbuddy-ai/`：其他 AI 工具的記憶資料，與本專案無關，**不要刪、不要改、不要讀取後外傳**。
- 金鑰／Token 檔：`.cbeta_key`、`.gh_token`、`.gemini_key`、`.qwen_key`、`.deepseek_key` 等（留本機、不入版控、不打包對外）。
- `TXT_句讀校定/` 八書底本（`jieshu/yeshu/xingshichao/zhichi/nicao/yichao/beilan/t1895.txt`）與 `TXT/` 原檔：底本唯一實體在這裡（git 沒有備份）。
- `定稿/*.jsonl`：權威資料，只能透過 §2 的標準工具寫回，不要用記事本手改格式、不要整檔覆蓋。
- `docs/`：不要手改任何 HTML（見 §0.5）。

刪除任何目錄前，先確認它不在上述清單、且已通過 §6 檢查清單。**本專案放在 OneDrive：刪除會同步到所有裝置、無法從回收桶以外復原，大刪除前先備份到專案外。**

---

## 1. 專案結構

| 路徑 | 作用 | 版控 |
|:--|:--|:--:|
| `定稿/*.jsonl` | 八書定稿，唯一資料來源 | 追蹤 |
| `_src/` | 現行管線（67 支 py，全部在執行鏈上）＋2 份流程手冊＋5 份 REPORT／規劃紀錄＋4 個網站靜態資源＋`appendix_body.html`＋`books.json`、`hb_align.json`，共 81 檔；分組清單見 `README_專案結構.md` | 追蹤 |
| `docs/` | 網站輸出（產生器產出，禁手改） | 追蹤 |
| `白話對照本/` | Word／PDF 成品（一般版 4 目錄＋黑白影印版 4 目錄＋`影印版_合訂/`） | 追蹤 |
| `TXT/` | CBETA 原始純文字（5 個大檔＋`資持記/` 17 檔，查證用） | 忽略* |
| `TXT_句讀校定/` | 底本 7 書（raw 座標來源） | 忽略* |
| `TXT_分卷/`、`TXT_分卷_標點/`、`TXT_句讀/`、`原文/`、`_母本/` | 原文材料（實體目錄） | 忽略* |
| `打包下載_ZIP/` | 本機 ZIP 副本（可由 `make_bundles.py` 重出；下載頁指向 Release） | 忽略* |
| `AGENTS.md`、`README.md`、`README_專案結構.md`、`交接文件_從GitHub註冊到Fork完整指南.md` | 文件 | 追蹤 |

\* 標「忽略」的原文材料不入 git（見 `.gitignore`）。**交接以整個工作資料夾為準**；只拿 git 倉庫 clone 不會得到底本，必須連同這些目錄一起交接／備份。2026-12-20 已把原 junction 全數實體化為真實目錄，不再依賴任何歸檔連結。

名詞速解：**定稿**＝權威譯文資料（`定稿/*.jsonl`）；**底本**＝句讀校定原文（`TXT_句讀校定/`）；**翻譯材料**＝第一遍重翻用、白話留空的 txt；**審閱稿**＝第二遍送審、附現成白話的 txt；**回覆**＝譯者／審閱者改好的 txt；**同步**＝把定稿原文對回底本座標；**trim**＝刪掉已回覆完的審閱檔；**守門**＝`canonical_guard.py` 的定稿檢查。

### 1.1 八書定稿現況

| 書 | 定稿 | 列數 | 底本同步 |
|:--|:--|:--:|:--:|
| 戒疏 | `定稿/jieshu.jsonl` | 4,609 | 有（`TXT_句讀校定/jieshu.txt`） |
| 業疏 | `定稿/yeshu.jsonl` | 2,799 | 有 |
| 行事鈔 | `定稿/xingshichao.jsonl` | 2,118 | 有 |
| 資持記 | `定稿/zhichi.jsonl` | 4,351 | **無可靠底本，不同步** |
| 尼鈔 | `定稿/nicao.jsonl` | 808 | 有 |
| 義鈔 | `定稿/yichao.jsonl` | 364 | 有 |
| 備覽 | `定稿/beilan.jsonl` | 2,601 | 有（`TXT_句讀校定/beilan.txt`；代號 `BL0001`…、`vol=全書`） |
| 量處輕重儀 | `定稿/t1895.jsonl` | 243 | 有（`TXT_句讀校定/t1895.txt`；CBETA T1895，代號 `LQ0001`–`LQ0243`、`vol=全書`） |

- 戒疏補入律文段不翻譯（譯文留空、網站顯示「（本段尚未白話）」、羯磨文綠色標示），維持空譯文政策。
- 戒疏既有未解（unresolved）5 列，同步時需 `--allow-unresolved` 並在報告註明：`09a_卷二下之二_0023`、`11b_卷三上之二_0043`、`JE-G09`、`16a_卷四上之一_0052`、`16c_卷四上之一_0046`。
- 備覽 2026-12-23 新增：只進網站與一般版 Word/PDF，**不在黑白影印版範圍**；其定稿 `source == raw` 對 `TXT_句讀校定/beilan.txt`。
- 量處輕重儀 2027-01-01 新增：CBETA T1895（大正藏第 45 冊，唐道宣緝敘，含日本貞享五年新刻序／後序），243 段／22,473 漢字，由 `_src/mk_t1895_materials.py` 產 1500 字材料、`_src/build_t1895_dinggao.py` 依 `rep.txt` 建列；**只進網站**（22 章節），不在 PDF／ZIP／Release 範圍；其定稿 `source == raw` 對 `TXT_句讀校定/t1895.txt`。
- 合編本（行事鈔＋資持記句級對照）由兩書定稿生成，無獨立定稿檔。

### 1.2 定稿模型與命名

- 列結構：`key/book/book_id/label/source/translation/display_source/segments[{label,source,translation,display_source}]/raw_start/raw_end/vol/chunk/note/revised`。
- `raw_start/raw_end` 是底本漢字序（`[\u4e00-\u9fff]`）座標；`source` 漢字序列須等於底本切片（即 `source == raw`）。
- key 格式依書而異：多數書 `<卷代號>_<卷名>_<段號>`（如 `01a_卷一之一_0001`，尾碼 `L` 表長段拆列、`-n` 表拆分段），尼鈔／義鈔為純數字與 GAP 列，備覽為全書連續代號 `BL0001`…（`vol=全書`）。
- 維護細節（段別、同步、已知例外）以 `_src/審閱翻譯流程手冊_20261220.md` 為準。

### 1.3 第一次接手檢查（15 分鐘，先跑完再動任何東西）

在專案根目錄（PowerShell）依序執行：

```powershell
python -X utf8 _src/canonical_guard.py
python -X utf8 _src/validate_site.py
python -X utf8 _src/audit_kepan.py --strict
git status --short
```

- 第 1 行應顯示八書列數（4609／2799／2118／4351／808／364／2601／243）並寫「定稿守門通過：8 本、0 錯」。
- 第 2 行應以 `errors 0` 結束（SIZE 警告可忽略）；2027-01-02 v107 基準：`pages 146 (all html 151) anchors 134 pairs 30076 brbr 0 punct 0 search 30076 searchbad 0 errors 0 warns 14 v107`。
- 第 3 行應以 `errors 0` 結束（五書科判稽核：`anchored`／`unresolved`／`inversion`／`dup` 全數 0 錯；WARN 為既有白名單遺留，見 §5 第 24 條）。
- 第 4 行是尚未提交的修改清單：**不要 `git add -A` 整包提交**，先看懂再選擇性提交（§4）。
- 任何一行報錯：先停手，保留完整錯誤訊息，回報交付者，不要自行改資料／改網頁硬湊通過。

**環境需求**：網站／守門腳本只用 Python 3 標準函式庫；Word/PDF 產出、QA 與 Word 回流（`docx_to_reply.py`）需 `python-docx`（`pip install -r requirements.txt`）。本機預設 Python 3.13 缺 `python-docx`，Word／PDF／影印版 QA 請用 Python 3.14：`C:\Users\lionc\AppData\Local\Programs\Python\Python314\python.exe`，或設環境變數 `PY314` 指向該解譯器供 `build_all.py` 使用。PDF 轉檔需本機裝 LibreOffice；發 GitHub Release（`build_all.py --release`）才需要 `GH_TOKEN` 環境變數，一般維護不用。專案在 OneDrive 時，檔案可能是雲端佔位符，執行前可對資料夾右鍵選「永遠保留在本裝置上」。

---

## 2. 翻譯與審閱流程（兩遍，不可混用）

舊批量翻譯／審核管線已於 2026-12-20 退役刪除。現行有**兩遍**，提示詞、原文／白話欄位、切分口徑都不同，**先確認手上材料是第幾遍再動手**：

| | 第一遍：重翻／新翻材料 | 第二遍：審閱稿 |
|:--|:--|:--|
| 時機 | 無現成譯文，或不採用舊譯而要重翻 | 已有現成譯文要檢查修正 |
| 檔首提示詞 | `_src/render_prompt_page.py::TRANSLATE`：「幫我翻成白話文 反覆確認直到沒有問題 照下面格式輸出」 | `mk_gepian_txt.py::PROMPT`＝`render_prompt_page.py::REVIEW`：「檢查看看有沒有甚麼問題 反覆確認直到沒有問題為止 照下面格式輸出」 |
| 格式 | `## 代號`／`【原文】`／**空白 `【白話】`**（絕對不要把現成白話貼進去） | `## 代號`／`【原文】`／`【白話】`（附現成譯文供修正） |
| **切分口徑** | **不套 LOW/HIGH**。以**原文漢字數**一律切 **1500 字／檔、完整段收尾，只出單一版本**（只此一版，不出其他字數版本），資料夾名標「1500字」 | **只有審閱稿**照 `_src/mk_gepian_txt.py::pack()` 以「原文＋白話漢字數」（提示詞與標籤不計）**LOW=5000／HIGH=6000** 切段分檔 |
| 檔名 | `<書>_<三位序號>_<章節標籤>.txt`，序號一書內連續；批次來源與切分字數記在自建批次資料夾的紀錄或 commit 訊息，**不寫進材料檔** | 同左，由 `mk_gepian_txt.py` 產生 |
| 送翻／收回 | 譯者只填【白話】→ 再接第二遍審閱提示詞送審 | 審閱者改【白話】→ 收回覆檔先備份原件 → 跑 `apply_reply_all.py` |
| 權威定義 | `_src/翻譯流程_20261223.md` §1／§3 | `_src/審閱翻譯流程手冊_20261220.md` §2.1 |

**兩遍共通鐵律**：不可整批塞進單一檔案、不可跳過 `pack()`／字數版自己手排、代號一經發出不得更改、譯者不得增刪／合併／拆開段落或改【原文】。兩邊提示詞絕不可互換（拿審閱詞去重翻、或拿翻譯詞去審已有譯文，皆屬流程錯誤）。

### 2.1 套用寫回定稿（標準工具）

```text
產材料／審閱稿 → 外部回覆 → 套用寫回定稿 → 底本同步 → trim → 重建 → 驗證
```

```powershell
python -X utf8 _src/mk_gepian_txt.py --dry-run   # 產審閱稿（先看統計）
python -X utf8 _src/mk_gepian_txt.py             # 實作，輸出 各篇審閱稿6000_20261220/
python -X utf8 _src/apply_reply_all.py --reply <回覆檔> --book <book>            # dry-run 只檢查
python -X utf8 _src/apply_reply_all.py --reply <回覆檔> --book <book> --apply    # 全套寫回
```

- 一律用 `apply_reply_all.py`（串接 `apply_gepian_reply.py` → `sync_dinggao_raw.py` → `trim_gepian_txt.py` → 重建 → `validate_site.py`），**不要手寫一次性 apply 腳本**。完整規則見審閱手冊第 2 節。
- 科判回覆（xx2／xx3 四欄回覆）一律用 `reapply_kepan_reply.py` 套回 `定稿/<book>_kepan_align.json`：段號以 `src_sha1` 對現行子段還原（舊 manifest 的 `html_id` 會因重切段位移），`ord` 載入時一律由頁面 pair id 重算（`site_kepan.normalize_row_ord`），不信任存檔的舊 `ord`；寫回前先 `--apply` 檢查單調不變量（pair 級，新增倒退即退回）。要單獨校正 align 的 `ord` 用 `python -X utf8 _src/site_kepan.py --book <book> --fix-ord`（會先備份）。套完必跑 `audit_kepan.py --strict`（已掛進 `build_all.py`，建置期把關）。
- **底本同步方向固定「定稿 source → 底本」**，只改定稿 `raw_*` 不改底本內容之外的東西；資持記不同步。同日重跑同步備份已存在會中止，先改名保留舊備份再跑（手冊 §2.5）。
- `--book` 對照（八書統一口徑）：`xingshichao`、`zhichi`、`jieshu`、`yeshu`、`nicao`、`yichao`、`beilan`、`t1895`；**額外** `hebian`＝行事鈔＋資持記（合編為預設，單書務必明寫）。
- 每批把回覆檔與批次紀錄放自建的批次資料夾（用完依 §9 清掉，不再於 `_src/` 累積 `REPORT_*.md`）。

### 2.2 非專業操作指引（三種最常見情況）

**情況 A：收到審閱者回覆檔，要更新內容到網站**

1. 先備份回覆檔原件（複製一份留底，不要直接在原檔上亂改）。
2. 先跑檢查版（不會寫入任何資料）：`python -X utf8 _src/apply_reply_all.py --reply <回覆檔路徑> --book <書代號>`。看到 `errors>0` 就停手，把錯誤訊息抄下回報；warnings 特別是「內容不同者」也要人工看過再繼續。
3. 沒錯誤才跑正式版：同一指令最後加 `--apply`。跑完等它自己結束，中間不要關閉 PowerShell 視窗。
4. 最後跑 §1.3 的兩行驗證，errors 0 才算完成；並依 §4 選擇性提交本批檔案。

**情況 B：沒有新回覆，只想把現有定稿重新產出 PDF／網站**

1. 只重出全部 PDF（一般版＋影印版，約 19 分鐘）：`python -X utf8 _src/build_all.py`。流程＝守門 → 更新 key→篇映射（map-only，不寫網頁）→ 六書／合編／影印版 Word/PDF → 影印版合訂 → 影印版 QA → 全量 QA；**預設完全不動 `docs/`、不重打包 ZIP**。
2. 要連靜態網站一起重建：只改網站時用 `build_all.py --site-only`（不出 PDF／ZIP／離線版）；要連 ZIP／下載頁一起重建用 `--site`（**離線版不再處理**）；要同步 Release 加 `--release`（隱含 `--site`）。
3. 若在 PDF 步驟失敗，多半是沒裝 LibreOffice：裝好後重跑即可，不是資料壞掉。
4. 跑完看終端「全量 QA」是否 `ALL OK`；有重建網站時再跑 §1.3 的 `validate_site.py` 確認 errors 0（流程已內建）。

**情況 C：要產第一遍重翻材料**

1. 確認這批是「重翻」（無現成譯文／不採用舊譯），不是送審；提示詞用 `TRANSLATE`（§2 表）。
2. 以**原文漢字數**一律切 **1500 字／檔、完整段收尾、只出單一版**（**不要套 LOW=5000／HIGH=6000，也不要另出其他字數版本**），代號沿用定稿 key（新書用全書連續代號）、白話留空。
3. 切完以程式逐段核對「代號與原文與來源完全一致、白話全空、段數不漏」，來源與字數記在批次資料夾的紀錄或 commit 訊息。

三種情況共同原則：**出紅字錯誤就停手、保留訊息、不要自己改 `docs/` 或定稿湊數**；產出重新產生即可，資料改壞通常救不回來。

---

## 3. 網站、出書與打包

```powershell
python -X utf8 _src/build_all.py            # 只重出全部 PDF（一般版＋影印版）＋QA，不動網站
python -X utf8 _src/build_all.py --site-only # 只重建靜態網站（含義鈔科判嵌入，不出 PDF／ZIP）
python -X utf8 _src/build_all.py --site     # 另重建靜態網站（含打包 ZIP、離線版、下載頁）
python -X utf8 _src/build_all.py --release  # 完整重建（同 --site）並同步 GitHub Release（需 GH_TOKEN）
```

- `build_all.py` 串接順序（任一步失敗即中止，不要手改產出補洞）：

```text
① 定稿守門 canonical_guard.py（八書）
② 靜態網站（只有 --site／--release 才跑）：靜態資源同步 _src → docs
   → render_canonical_cb.py（五書：戒疏／業疏／尼鈔／義鈔／備覽）
   → build_pian_volume_map.py → site_hebian2.py（合編卷頁）
   → yf22_rebuild_20261219.py（五書）→ site_hebian_chapters.py（合編章節頁）
   → build_search_index.py → build_nav_data.py → validate_site.py
   （預設 PDF 模式只跑 render_canonical_cb.py --map-only 更新 key→篇映射，不寫 docs）
③ 全部 PDF：export_kaiti_books.py（六書＋備覽）、export_hebian_books.py（合編）
   → export_photocopy_books.py（黑白影印版）→ export_combined_books.py（影印版合訂）
   → qa_photocopy.py
④ 打包與下游（只有 --site／--release 才跑）：make_bundles.py → manifest／下載頁（兩輪）
   → make_offline_site.py／make_single_file_site.py
⑤ 全量 QA qa_all_outputs.py（PDF 模式加 --no-bundles 略過 ZIP 段）
⑥ 可選 --release：make_release.py＋yf30_sync_release_assets.py＋下載頁＋最終 QA
```

- 單書局部重建、EXPECT 常數修改規則見審閱手冊 §2.7。尼鈔／義鈔有人工切分（尼鈔已切 8/9、義鈔內嵌切分），重建前先備份 `docs/` 並驗證 pair 數與非目標內容。
- 打包／Release 腳本讀環境變數 Token，不入庫；金鑰檔（`.cbeta_key`、`.gh_token` 等）留本機，絕不打包對外、絕不提交。現行 Release tag 記在 `docs/download_manifest.json` 的 `tag`（現為 `books-20261220-67cda1b`，manifest 123 檔），同步用 `yf30_sync_release_assets.py`（`--local-only` 只更新本機 manifest 大小；設 `GH_TOKEN` 才上傳；`req()` 已含暫時性網路中斷指數退避重試）。

### 3.1 黑白影印版（`export_photocopy_books.py`）

影印版與一般版（`export_kaiti_books.py`／`export_hebian_books.py`）是**不同產品、不同規則**，不要混用參數或連帶改到。

**範圍與版面（2026-12-27 定案）**
- 只出 **5 部**：戒疏 `jieshu`、業疏 `yeshu`、尼鈔 `nicao`、義鈔 `yichao`、合編 `hebian`（行事鈔／資持記僅作合編來源，不單獨出）。**備覽不在影印版範圍**。
- 單欄／雙欄各一套：**原文 13pt／白話 13pt**、標楷體、黑白、**白話與原文同色**（`TR_INK = INK`）、固定行距 15pt。
- 邊距：`MARGIN_T_CM=0.8`、`MARGIN_B_CM=0.5`（上受 0.5cm 頁眉＋8pt 字高限制不能再縮；下由頁腳頁碼決定）、`MARGIN_IN_CM=1.5`、`MARGIN_OUT_CM=0.8`、`HDR_FTR_CM=0.5`（頁眉距上紙邊、頁碼距下紙邊）；內文 **18.7×28.4cm**。`COL_TOTAL_CM` 由邊距推導（21.0−1.5−0.8=18.7），表格 `<w:tblCellMar>` 左右 28 twips、右欄不設縮排（中央欄線兩側空白 0.86→0.26cm）。
- `setup_document()` **須明設 `Header` 8pt／`Footer` 9pt 樣式**：LibreOffice 計算 `STYLEREF`／`PAGE` 域時會繼承 Normal 13pt，不明設會把內文上下頂高（2026-12-27 戒疏變 4 冊的根因）。
- 雙欄 `COL_RATIO` 依第 001 冊逐整數實測最少頁：合編 31:69、戒疏 38:62、業疏 38:62，尼鈔／義鈔維持 40:60。**不要用一般版的 `EK.auto_col_ratio`**（曾使雙欄由 13 冊拆成 18 冊）。

**檔案結構（2026-12-27 封面與內文拆成兩個檔案）**
- 每本各自從 `第001冊` 編號，`base = <書名>_<單欄|雙欄>_第NNN冊_影印版_<篇範圍>`：
  - 內文：`<base>.docx/.pdf`，第 1 頁即印刷第 1 頁（無封面／空白分節，頁碼從 1 起）。
  - 封面＋本冊目錄：`<base>_封面.docx/.pdf`，單頁，頁碼由內文 PDF 書籤回填（`EK._map_pages(..., offset=0)`）。
- 四個扁平資料夾：`白話對照本/影印版_{單欄,雙欄}_{DOCX,PDF}/`；索引 `白話對照本/影印版_index.json`（`items[]` 含 `base`、`cover_base`、`cover_pages`、`pages`、`layout`、`book`、`no`、`heads`；`prune_stale` 須同時保留 `base` 與 `cover_base`）。
- `build_body_docx()` 直接把 `s0` 設為正文節（不另加 `NEW_PAGE` 分節，否則多空白首頁）；`emit_booklet()` 先產內文 PDF 取書籤回填封面目錄，內文不須重產。
- 封面走 `EK.version_line()` 印建置時間＋定稿 commit，本冊目錄 `half=True` 左右均分、字級 14pt（尼鈔 15pt）。
- 合訂本在 `白話對照本/影印版_合訂/`（`export_combined_books.py` 分別讀封面與內文 PDF 組裝），不在 `make_bundles.py` 的 ZIP 來源內。
- **現況**：單欄 14 冊（戒疏 4、業疏 3、尼鈔 1、義鈔 1、合編 5）＋雙欄 12 冊（戒疏 3、業疏 2、尼鈔 1、義鈔 1、合編 5）＝**26 冊**，內文最厚 **397 頁**（雙欄戒疏第 001 冊，卷首＋第 1 篇不拆），另有 26 份單頁封面（共 52 DOCX＋52 PDF）。冊數會隨譯文長度微調，**以 `影印版_index.json` 為唯一依據**，目錄檔數須與 index 一致。
- **合編科判目錄定案（2027-01-02）**：`COL_RATIO['hebian'] = (33, 67)`（三欄比 31:69／32:68／33:67 實測，33:67 最省頁）；內文前「本冊科判目錄」`FRONT_TOC_DEPTH = 4` 層，每層縮排 `FRONT_TOC_INDENT = 0.50cm`、頁碼以**固定右緣** `FRONT_TOC_TAB = 8.55cm`（封面 `COVER_TOC_TAB = 8.25cm`）右對齊，不可減 `left_indent`（Word tab stop 自儲存格左緣起算）；內文只嵌最後一層科名＋全形空白直接接原文。`--kepan-test --front-toc-depth 5|6 --test-tag <名>` 只寫 `白話對照本/影印版_測試*`，不碰正式影印版。33:67 下 4／5／6 層五冊合計 1843／1847／1852 頁，單冊最多 376／377／379 頁，皆未越 400。

**分冊與版式規則**
- `MAX_PAGES = 400`（內文上限，封面另為單頁檔）、`CAP_PAGES = 400`、`TARGET_PAGES = 360`。超 400 頁自動對半切再產，單篇內容超 400 頁報錯中止。
- 分冊單位：**整篇**為最小單位做 DP 平衡（不為平均而拆篇）；合編、業疏走 `CUT_ANCHORS` 語意錨點切分（合編 4 刀 5 冊、業疏 1 刀 2 冊切在「大門第五、明通塞者」），錨點用原文子串定位而非寫死索引。戒疏不走錨點，改以 `glue=('卷首','第1篇')` 綁定同冊（僅在兩篇合計 ≤`CAP_PAGES` 時生效，實測 397 頁完整不拆、3 冊），其餘交 DP 裝冊。
- **僅篇號變動時另起一頁**：`add_heading`／`measure_pian_pages` 對非首個且 `pian_no` 變動的 `Heading 2` 設 `page_break_before`；同篇各卷接續排，避免卷尾孤行與大留白。一般版／合編本來就每篇（分卷）另起新頁，不用改。
- 雙欄圖表：`EK.is_diagram()` 判據＋`EK.split_diagram_block()` 把「原文散文＋白話重繪框圖」拆成一般雙欄列＋全寬獨立圖列；合併全寬列時原文框圖在上、白話在下，不擠窄欄。
- 奇偶頁：`setup_document()` 開 `odd_and_even_pages_header_footer=True` 並清空 `s0` 四組 header／footer；`setup_body_section()` 補偶數頁靠左頁眉及偶數頁置中 `PAGE` 域，使頁眉皆落外側、每頁皆有頁碼。

**重建指令**（專案根目錄；Word→PDF 需 LibreOffice `soffice`）

```powershell
# 0) 全部 PDF 一次重出（六書＋合編＋影印版＋合訂）＋QA；預設不動網站，加 --site 才重出網站與下游
python -X utf8 _src/build_all.py

# 1) 全量重建（單＋雙欄，約 20+ 分鐘）；重寫影印版_index.json 並清掉不在 index 的孤兒檔
python -X utf8 _src/export_photocopy_books.py

# 局部重建：不帶 --official 時寫入 白話對照本/影印版_測試/（不碰正式）
python -X utf8 _src/export_photocopy_books.py --book jieshu --layout double
python -X utf8 _src/export_photocopy_books.py --layout double --official   # 寫正式並合併 index

# 2) 影印版 QA（Python 3.14）
python -X utf8 _src/qa_photocopy.py

# 3) 下游（否則下載頁／ZIP／Release 仍是舊版）
python -X utf8 _src/make_bundles.py
python -X utf8 _src/yf30_sync_release_assets.py --local-only
python -X utf8 _src/build_download_page.py
python -X utf8 _src/make_offline_site.py
python -X utf8 _src/make_single_file_site.py
python -X utf8 _src/yf30_sync_release_assets.py --local-only
python -X utf8 _src/build_download_page.py
# 再用 Python 3.14 跑 _src/qa_all_outputs.py；上傳 Release 則設 GH_TOKEN 跑 yf30_sync_release_assets.py
```

- `make_bundles.py` 以 `glob` 直接掃四個影印版資料夾，**目錄裡任何舊命名殘檔都會被打進 ZIP**；全量重建會清孤兒檔，部分重建（`--official`）刻意不清，重打包前先比對 index 的 `base`／`cover_base` 與實際檔名。
- 下載頁的「黑白影印版」區塊讀 `影印版_index.json` 與對應 ZIP 大小；只重建 Word/PDF 而不跑下游，頁面上顯示的冊數與連結不會更新。
- `qa_photocopy.py` 分別驗證封面單頁／目錄頁碼與內文頁數／裝訂邊／標籤數；裝訂邊以中位數比較內／外側（避免縮排／全寬圖表列誤報），正文邏輯第 1 頁＝實體第 1 頁，故 `inner` 取 `p % 2 == 1`、`outer` 取 `p % 2 == 0`。

**關鍵實作約束（勿回退）**
- **罕見字缺字根治**：標楷體 `DFKai-SB`（`kaiu.ttf`，22,186 字形）未收 155 個字符／2,724 次，轉 PDF 會「開天窗」。根治在 `_src/export_kaiti_books.py` 的 `FALLBACK_GROUPS`／`FONT_FALLBACK`／`add_text` 對未收字逐字設 `w:eastAsia` 為確含該字形的系統字體（`SimSun`、`SimSun-ExtB`／`ExtG`、`Noto Serif SC`）；**一般版、合編、影印版三套共用 `EK.add_text`**，不可只修單一產生器。
- **注音防跨行**：`EK.add_text()` 對連續注音符号片段內部插 `U+2060 WORD JOINER`，避免窄欄把音節拆成兩行。
- **圖表判據**：`EK.is_diagram()` 收緊為「原文須有 ≥2 框線字或換行框結構；或白話須有 ≥2 行以框線字起頭」，另收白話 ≥2 行每行 ≥3 個全形 `｜` 的整理表格，避免散文誤判全寬。
- **`clean()` 只去行首段別標籤**：保留白話行內指涉（約 102 處），`export_kaiti_books.py` 與 `docx_to_reply.py` 同步；昔日特例保護已移除。
- **卷題歸屬只修 key→篇映射**：`render_canonical_cb.py` 的 `pian_override` 更新 `KEY_PIAN`／`定稿/<book>_key_pian.json`（下載頁導航與影印版分篇同源），**不改網站頁面分節與 pair 數**；已修業疏 4 處卷題孤懸上一篇末。
- **封面作者與副題**：`EK.BOOK_AUTHORS` 三書「撰記」統一為「述記」；`BOOK_SUBTITLES['yeshu']` 明列三書合排，影印版封面亦帶此副題。
- **分冊錨點歷史**：合編第 1 刀錨在全書唯一命中鈔文的 `四明發戒多少`（第 14 篇大科起，鈔／記成對），第 2 刀「疑惱比丘戒六十三」（真實戒條起），收斂雙欄 5 冊；戒疏原拆第 1 篇錨點已移除；業疏新增「大門第五、明通塞者」收斂 2 冊。昔日渲染器補丁 `HEBIAN_ORPHAN_TITLES`／`fix_hebian_orphan_titles`／`STALE_NOTE` 已全數移除，勿復活。
- **雙欄欄名在頁首，不在表格列**：`setup_body_section(..., two=True)` 呼叫 `_add_two_col_header_line`，於頁首 8pt 單行以單一定位點（LW+0.15cm）對齊「原文｜白話對照」，後接短書名＋STYLEREF 篇名；`add_two_col` 已移除 `w:tblHeader`，保留左右外框。LibreOffice 會忽略頁首段落第二個 tab，且 `w:pBdr` 必須排在 `w:tabs` 之前（`bottom_border` 已如此實作），勿改回雙 tab 或表頭列。
- **影印版雙欄不加 `w:cantSplit`（2026-12-28 使用者定案）**：`add_two_col::emit_pair` 不呼叫 `EK.no_row_split(row)`。加 `cantSplit` 雖可把跨頁「單欄空白＋孤兒短行」由約 72 處壓到 2 處，但頁利用率下降使數冊越過 `MAX_PAGES=400` 被 `emit_booklet` 對半切分，雙欄 12→19、全線 26→33 冊。**為保「每冊 ≤400 頁／26 冊」，接受孤兒短行，勿擅自加回**；全寬圖表列（`EK.emit_diagram_full`）與一般版（`export_kaiti_books`／`export_hebian_books`）的 `no_row_split` 不受影響，仍保留。
- **QA 期望值同源**：`qa_photocopy.py` 的雙欄合編段落期望值須先經 `EK.coalesce_diagram_items` 變換（與渲染器一致），單欄維持原始段落數；曾因未變換誤報「8861／8869」。

### 3.2 網站閱讀工具列與靜態資源（v93，2026-12-24）

- 靜態資源以 `_src/` 為源：`site.css`→`docs/style.css`、`nav.js`、`search.js`、`ui.js`。`build_all.py --site`／`--site-only` 開頭會自動同步，並在網站鏈重建 `render_static.py`、`build_download_page.py` 以同步 `?v=` 版本；**只改網頁資源、不重出書時**跑 `--site-only` 即可。
- 資源版本號在 `_src/site_assets.py` 的 `ASSET_VERSION`（現 `'106'`）。升版：改常數 → 跑 `build_all.py --site-only`（自動同步 `_src/site.css` 等資源與 `docs/**/*.html` 的 `?v=`／`data-nav-version`）→ 跑 `validate_site.py`。**只改網站時不要重出 Word/PDF；離線版不再處理（2027-01-02 定案），不重跑 `make_offline_site.py`／`make_single_file_site.py`，`qa_all_outputs.py` 加 `--no-bundles`**；既有離線檔維持原狀不刪除。
- 頂欄 `.topbar` **必須維持單行**（使用者明確要求）；`.tb-readtools` 直屬 `.topbar`、`flex: 0 0 auto` 不壓縮，段別按鈕組 `.tb-labelseg` 以 `order:-1` 排最前。讓位階梯見 `site.css` 檔末（1420→1320→1220→1120→960→720）。
- 正文標楷體 `DFKai-SB`；原文 `--fs-o: calc(var(--fs) * 1.06)`（約 19px）、白話 `--fs-t: var(--fs)`（18px），`--fs` 滑桿同步縮放兩者；圖表段保留 `NSimSun` 等寬維持框線對齊。
- 並排預設 `38:62`；`ui.js` 自動欄寬上限 44%、`minPct` 讀原文 `fontSize`。欄寬百分比選單用 `--accent2`／`--surface-3`，勿改回未定義的 `--border`。
- 段別按鈕（記文／註文／律文／序文／疏文／鈔文／羯磨）：**本頁無該段別就 `hidden` 隱藏（不佔位）**，不要改成變暗禁用（曾把工具列擠爆，已還原 `b66861a`）。
- 下載頁兩欄：`build_download_page.py` 的 `left = ['合編','戒本疏']`、其餘 4 本在右欄；改分配後重出 `docs/download.html` 與離線包。
- 離線包會內嵌 `docs/download.html`（含 ZIP 大小），改了 ZIP 或下載頁就要重出 `make_offline_site.py`／`make_single_file_site.py`，再跑兩輪 manifest／下載頁。

**只改網站的最小流程**（不碰 Word/PDF）

```powershell
python -X utf8 _src/validate_site.py
python -X utf8 _src/make_offline_site.py
python -X utf8 _src/make_single_file_site.py
python -X utf8 _src/yf30_sync_release_assets.py --local-only
python -X utf8 _src/build_download_page.py
# 設 GH_TOKEN 後：python -X utf8 _src/yf30_sync_release_assets.py
```

- 跑完 `make_offline_site.py` 會留下 `_退役頁面/offline_stage/` 暫存，記得送回收站（§9）。

---

## 4. Git 紀律

- 只 stage 本次真正改的檔案，**不要 `git add -A`**；工作區常有未提交批次，先 `git status` 核對再 stage（全量重建確認來源單一時，先按頂層目錄核對檔案清單才整批提交）。
- `白話對照本/` 內 DOCX／PDF、ZIP 索引與 `docs/` 皆為**追蹤中的交付物**，由 `build_all.py` 重出後照常提交；不推的是 `.new`、暫存頁、log、備份目錄、生成審閱 txt、金鑰／Token。
- 推前確認：`canonical_guard.py` 0 錯、`validate_site.py` errors 0、頁面 pair 數正確、非目標內容仍在。
- remote：`origin/main`（GitHub `UncleHandsome/nanshan-lingzhi-vinaya`）。
- `_src/` 腳本以 `__file__` 推導專案根目錄（`B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`），換機器不需改路徑，指令在專案根目錄執行；若仍報路徑錯誤，先全域搜尋 `lionc` 確認無殘留舊字串。`build_all.py` 的 Word 步驟解譯器可用 `PY314` 指定。

---

## 5. 已知坑（勿重犯）

1. 把整頁 `<main>` 換成長段、或 import 有頂層 `build()` 的舊網站腳本 → 全站被蓋。只替換目標段落範圍，由產生器重建。
2. 用檔案存在判定完成（曾有整批空殼定稿）→ 要查覆蓋率與稽核（`canonical_guard.py`；底本同步報告另附 `source == raw` 就地核對）。
3. 把底本原字標成疑訛 → 先查 `TXT/` 原檔（§0.2）。
4. 回覆套用時重複代號未複核、整列錯貼 → dry-run warnings「內容不同者」務必人工核對；結構修正（拆段／併段／改標籤）不能走回覆套用，須直接寫定稿腳本（備份＋同步＋驗證）。
5. 同日底本同步備份已存在就硬跑 → 改名保留舊備份再同步。
6. trim 對不到拆分代號（u 代號）、kept=0 時報錯 → 已知手動處理流程（手冊 §2.6）。
7. PowerShell 內嵌長 `python -c` 會吃引號 → 腳本寫成 `.py` 檔再跑；暫存腳本放 `C:\Users\lionc\AppData\Local\Temp\opencode\`，不要散落根目錄。
8. 在 OneDrive 上大量刪檔非常慢且同步刪除所有裝置 → 刪除前先備份到專案外；不要對不確定的目錄用遞迴刪除。
9. **合編段落錯置／整段重複／提示外洩：先定位資料流層級，勿在渲染器反覆修補**。四層依序：
   - 顯示原文：`定稿/*.jsonl` 的 `source`／`display_source`（相鄰兩筆 row 誤填同一段合併原文會造成整段重複）。
   - 段落對位與交錯順序：`定稿/對位結果_20261125/pairs_v2_index.json` 的 `units`（`chao`＝鈔文句段、`ji`＝記文 row key）；`chao: []` 的裸記文 unit 會被 `site_hebian2.py:emit_units` 集中堆到篇首，修法是併入邏輯宿主 unit 並保持 `seen_c`／`seen_j` 各不出現兩次。
   - 譯文：`定稿/*.jsonl` 的 `translation`／`segments[].translation`（清除審閱期殘留的「切斷／承接／接前」獨立流程括號句；「承接上文」多數是正常文義銜接）。
   - 渲染器：`_src/site_hebian2.py`（卷頁）、`site_hebian_chapters.py`（章節頁）、`export_hebian_books.py:load_vol`（**合編 Word/PDF 譯文來自 `docs/hebian/<卷>.html`，不是直接讀定稿**）。這層只照資料輸出。
   - **修對流程**：`canonical_guard.py` → 改定稿／對位資料（備份＋核對 `source==raw` 不變）→ 跑完整網站段（依 §3 ③ 順序，只單跑其中幾支會打亂索引）→ `validate_site.py errors 0` → 需要時重出合編 PDF／影印版 → `qa_photocopy.py ALL OK` → PDF 文本層逐項核對錯象歸零。
10. 改 CSS/JS 沒升 `ASSET_VERSION`／沒同步 `docs/` 副本 → 瀏覽器吃舊快取、`validate_site.py` ASSETDIFF 失敗、離線版仍是舊樣式（§3.2）。
11. 把頂欄改回兩行、或把段別按鈕改成變暗禁用 → 使用者已明確要求單行、沒有就隱藏（`b66861a` 已還原一次）。
12. 只改網站卻跑了 `build_all.py`／重出 Word/PDF → 會把已定版書檔全部重出。只改網頁照 §3.2 最小流程；只有改定稿內容才需要全量重建。
13. 影印版分冊／命名變動後目錄殘留舊檔 → `make_bundles.py` 的 `glob` 會把孤兒檔打進 ZIP；比對 index 的 `base`／`cover_base` 與四個目錄實際檔名（§3.1）。
14. 改完 ZIP／下載頁沒跑兩輪 manifest→下載頁→離線包 → 下載頁檔案大小與實際 Release 不符，離線包內下載頁也是舊的（§3.1 下游鏈）。
15. **只改 `row.translation` 沒同步 `segments[].translation`** → 網站四書走 `extract_blocks()` 實際讀 `segments[*].translation`，Word/PDF 亦可能取段譯文。任何手改定稿譯文都要**同步改動兩者，但各自獨立變換、絕不可用 `''.join(seg.translation)` 覆蓋 `row.translation`**（會抹掉 `\n\n` 段落換行，曾誤傷 2,494 列）；`apply_reply_all.py` 會正確同步。另 `segments[0].translation` 誤吞整列譯文（已根治戒疏 `16a_卷四上之一_0016`、業疏 `22b_卷四之五_0068`）會造成 Word/PDF 整段重複，修訂時以長度異常膨脹為線索全庫掃描。
16. 過度寬泛 regex 清顯示層標籤 → 曾因同時正規化換行誤觸 1,163 列。清 `display_source`／`translation` 只匹配舊式短標籤，並以 `assert han(new_source) == han(old_source)` 把關；`source` 含漢字的舊式 `【律】`／`【疏】`／`【註】` 受 `source == raw` 保護，不可直接刪。
17. **兩遍流程混用（最常出錯）**：拿審閱預算 `LOW=5000／HIGH=6000` 去切第一遍重翻材料，或拿 `TRANSLATE` 去審已有譯文、拿 `REVIEW` 去重翻 → 詳見 §2 對照表。**LOW/HIGH 只屬審閱稿；重翻材料一律原文漢字數 1500 字／檔、只出單一版。**
18. **拆檔／材料解析時把空行當段落結束**：原文與白話本身含空行，逐行解析會把空行後的續段與「白話：」行丟掉。切分一律以 `[key]`／`## <代號>` 行為塊起點，其間所有行（含空行）都屬同一塊，切完逐行比對總段數與內容一致。
19. **給影印版雙欄加回 `w:cantSplit`** → 冊數由 26 暴增至 33（§3.1 使用者定案，勿加回）。
20. **頁首用兩個 tab 對齊、或把 `w:pBdr` 排在 `w:tabs` 之後** → LibreOffice 忽略第二個 tab／整組 tab，欄名溢出或錯位（§3.1）。
21. **`qa_photocopy.py` 雙欄期望值未經 `EK.coalesce_diagram_items`** → 誤報段落數不足（曾 8861／8869）；期望值須與渲染器同源變換，單欄不變。
22. **中斷 `build_all.py`** → 可能留下毀損的 DOCX（ZIP 不完整、`BadZipFile`），需重出該冊並跑 QA 才可交付。
23. **`prune_stale` 單輪批次上限 50 檔** → 過時孤兒超過 50 時須再跑一次補清，否則 `make_bundles.py` 會把孤兒打進 ZIP。
24. **科判 align 的 `ord` 與 `html_id` 都會過期**：`ord` 是「頁面第幾個 pair」的索引，重切段即整體漂移；manifest 的 `html_id` 是產材料當時的段號。**不要信任存檔值**：一律用 `site_kepan.normalize_row_ord()`（由頁面 pair id 重算）與 `reapply_kepan_reply.py::resolve_pair_id()`（以 `src_sha1` 對現行子段／連續子段拼接還原）；新引入的未錨定／單調倒退由 `audit_kepan.py --strict` 擋下，白名單（義鈔 35 筆 `LEGACY_UNANCHORED`、4 對 `LEGACY_INVERSIONS`）是既有遺留、只許減不許增；義鈔卷首尾綴 `○` 的是目錄列，不嵌正文、只以 `kp_outline_alias` 連到同名科分。
25. **CBETA 排好的「層級」是原書排印樹，不是邏輯科判樹**：X0738 有 257 個科分各自重開／閉合頂層 `<ul>`、同列擠數科、尾綴 `○` 預告↔後文 `○` 展開重出；逐案手標搬移／孤兒只修表象。根治在載入時由科文自動還原：`site_kepan.derive_root_attachments()` 以核心相似度＋科分先後自動接回 9 個 `path==block, depth==0` 單科分塊（第 10 個 `x257 第三批文` 本是卷末批文，保留根橫幅），`split_label()` 的 `fen` 旗標把「篇第…分(N)」的動詞「分」移入子科數徽章，`data-depth`／`lv`／`--d` 統一上限 8；`strip_local()` 須連 `kp-drawer-backdrop` 一起清，重跑才不會 DUPID。前端 `VARMAP` 由 `VARIANTS`＋`VARIANTS_JS_EXTRA` 動態生成，不另手寫一份。

---

## 6. 開工檢查清單

1. 先讀本文件與對應手冊（第一遍 `_src/翻譯流程_20261223.md`；第二遍 `_src/審閱翻譯流程手冊_20261220.md`）。
2. 確認要動的是原文、譯文、切點還是網站；確認手上材料是第幾遍（§2）；先跑 `canonical_guard.py` 看現況。
3. 查 `TXT/` 原檔，不要先標錯字。
4. 動網站：先備份 `docs/`；產 `.new` 或走生成器，驗證後才覆蓋。
5. 只 stage 本次檔案，驗證後再 push。
6. 不確定就停下來查，不要猜測補洞。

---

## 7. 修訂歷程索引

逐輪明細以 `git log` 為準。歷史批次 `REPORT_*.md`、`_log_*.txt`、舊審閱紀錄與 9 支已退役腳本已於 2026-12-28 清理（原檔備份亦已依指示刪除，僅存 git 歷史），不再放回 `_src/`。

| 輪次 | 日期 | 重點 | 結果 |
|:--|:--|:--|:--|
| 交接清理 | 2026-12-20 | Junction 實體化、刪 legacy、工作區大清；七書定稿與 `docs/`／`白話對照本/` 保留 | 交接完成 |
| 第二輪清理 | 2026-12-24 | `_退役頁面/` 等回收站清除、Release 28 個舊殘留資產清除 | Release 123 檔與 manifest 一致 |
| 八輪校對 | 2026-12-25 | 資持記 336 段補譯、標籤歸一 372 列／1,081 處、業疏／戒疏段譯文誤拼根治 | `91acc6e` 全線重出 |
| 第九～十八輪 | 2026-12-25～26 | 各書逐冊校對：罕見字回退、注音防跨行、偶數頁頁碼、合編 `chunk` 卷界 42 列根源修復、渲染器補丁移除、篇首導題統一 | 七書 0 錯、QA ALL OK |
| 第十九輪 | 2026-12-26 | 影印版邊距 C、白話 13pt、`<w:tblCellMar>` 28 twips、`COL_RATIO` 逐整數實測、戒疏 `glue` 不拆篇、業疏收 2 冊 | `c6c2c52` 26 冊最多 399 頁 |
| 第二十輪 | 2026-12-27 | `HDR_FTR_CM` 0.30→0.5、上下邊距分設、`Header`／`Footer` 域字級根源修復、`TR_INK = INK`、封面版本行＋目錄放大 | `83d15fc` 戒疏回 3 冊 |
| 第二十一輪 | 2026-12-27 | 影印版封面＋內文拆成兩個檔案；同步改 `qa_photocopy.py`／`export_combined_books.py`／`build_download_page.py` | `07b1102` 26 冊 52 DOCX＋52 PDF，內文最多 397 頁，QA ALL OK |
| 手冊整理 | 2026-12-27 | 全文重寫：兩遍流程口徑釐清（LOW/HIGH 只屬審閱稿）、§3.1 去重、錯位輪次歸位、基準更新 | — |
| 多輪圖表／校訂 | 2026-12-28 | 重寫〈結界圖〉／〈戒場大界圖〉文字示意、補《可學九句三品表》／《七滅諍對應四諍九品總表》等、修義理歸屬與圖示引註；`qa_photocopy.py` 期望值與 `coalesce_diagram_items` 同源 | `aa1cd5b` 定稿與產生器修復 |
| 版面定案 | 2026-12-28 | 影印版雙欄欄名移頁首、左右外框保留；實測 `cantSplit` 後依使用者決定不加回，收斂 26 冊（最多 397 頁） | `aa1cd5b` |
| 清理與重建 | 2026-12-28 | 工作區大清（7,457＋342 退役檔，備份專案外）、`_src` 由 149 收斂至 48 檔（`check_final_merge` 就地合併、`note_render` 併入 `site_assets`）、全線重建、Release 123 檔同步、三份文件重整 | `d4418f9` 重建、`350dd42` Release 同步、`d36c59c` 文件整理 |
| 科判頁修正 | 2027-01-01 | 業疏／戒疏科判樹取 CBETA X0727／X0713 官方 `<ul>` 嵌套（4627／6452 科），正文落點取底本 X0728／X0714 `[科NN]` 排科錨點（2663／3695 處，CBETA 穩定 ID `kp-X0714-0710k01` 等），由 `map_kepan_tree.py` 卷內單調對齊（1848／2772 錨點）產 `定稿/<book>_kepan_tree_align.json`；正文 `.kp-head` 只顯示單科名、原書全串排科置於 `title`。四書 `kepan.html` 改乾淨骨架（`site_assets.page(simple=True)`：修 `<title>`、去失效 `卷二.html` 與對照工具列、去 `localStorage` 污染、重複 `title`、千分位、篇目索引、頁內篩選／展開收合／○ 記號／異體字／CBETA 行號／校勘註／列印樣式、正文↔科判雙向回連）；`site_assets.py` 加 `simple`／`head_script` 參數 | 本版手冊 |
| 四書科判嵌入 | 2027-01-01 | 義鈔 X0746／尼鈔 X0723 由 `align_kepan.py` 以「X下」／「(起字)」錨點對位（2113／1525 科）；**業疏 X0728／戒疏 X0714 底本自帶排科 `[科NN]` 錨點，由 `extract_kepan_cbeta.py` 直接抽取原書科文與精確落點（2663／3695 科），不跑對位演算法**；`site_kepan.py --book` 逐科插入 `.kp-head` 並產 `kepan.html` 總表（每條連到對應原文白話）；`nav.specials` 驅動側欄與首頁書卡；`validate_site.py` 白名單 `EXTRA_PAGES`；`build_all.py` 加 `--site-only`；資源 v94 | 本版手冊 |
| PDF 優先模式 | 2026-12-29 | `build_all.py` 預設只重出全部 PDF（一般版＋影印版＋合訂），靜態網站改 `--site` 選項、`--release` 隱含 `--site`；`render_canonical_cb.py` 加 `--map-only`；`qa_all_outputs.py` 加 `--no-bundles` 與合訂檢查；合訂本同步至最新影印版 | 本版手冊 |
| 三鈔科判人工對位收斂 | 2027-01-02 | 每篇一檔四欄回覆 xx2／xx3 套用（義鈔 +172／尼鈔 +143／行事鈔 +88）＋資持記記文拆列 6 列（11530/11547/11557/11569/11740/12677 → `-1`/`-2`）＋記文 units 83 案逐案改掛（`apply_ji_unit_remap.py` 冪等重建）；**根源修正寫入路徑分離：`定稿/<book>_kepan_align.json` 只由 `apply_kepan_split_match.py` 寫回，DP 改寫 `定稿/<book>_kepan_align.dp.json` 草稿，`build_all.py` 完全不跑 DP、只讀人工對位，無 lock／無跳過開關，`canonical_guard.py::align_source_guard()` 守此不變量**（nicao p022 曾被 DP 覆蓋，靠重放套用逐位元組復原；lock 補丁已全數移除）；`align_kepan.py`／`align_xia_dp.py` 的 overrides 硬錨點加 schema 防護（`post_clamp`-only 條目不再誤當錨點）；歸檔 `定稿/對位結果_科判_20270102/`（align／overrides 快照＋83 案判定＋SHA1SUMS）；`validate_site.py` 基準 28767→29175 | 三書 0 錯、errors 0 |
| 研讀／排版／搜尋／離線升級 | 2027-01-02 | 書目中樞 `_src/books.json`（`site_assets.py` 共讀，`validate_site.py::check_cross_file_consistency()` 跨檔核對 nav／搜尋／篩選／下載頁，ZIP／offline 打包不以書代號誤判）；研讀：繼續閱讀／書籤、段別隱藏提示與一鍵全部顯示、原文／白話不可同時關、明亮／宣紙／深色三主題、段落編號與引用格式、`?` 快捷鍵說明；排版：繁體楷書補 `Kaiti TC`／`TW-Kai`、`text-justify: inter-character; line-break: strict`、雙欄窄欄原文左對齊（`.pair` 不套 `content-visibility`，避免干擾 `jumpToHash()`／`computeAutoLeftPct()`）；搜尋：`_hay` 快取、簡繁／異體／標點歸一、欄位與段別篩選、顯示更多、段別徽章、同篇下一筆（`pgList.indexOf(x)` 修正 `idx` 誤用）；離線單檔補主題／防空白／段別提示／`?` 說明；資源 v103、離線包重建、manifest 兩輪同步 | 8 書 0 錯、errors 0、QA ALL OK |
| 戒疏業疏 KP 與人工判斷收尾 | 2027-01-02 | `_人工判斷材料_三份稽核_20270102/AA.txt` 31 案（A01–B18）核對已全部套用，`apply_aa_reply.py` 加冪等判準；`map_kepan_tree.py::cross_vol_specs` 增列 X0713／X0727 非單調分支（業疏 `y01/1`–`y01/3` 所被事／弘法人／設法所、`y01/0/2` 批記；戒疏 `j01` 略教七佛偈 → p012），並由 `collapse_rescue(..., cross_exceptions)` 僅對合法跨卷子樹放寬窗口，堵塞「卷一 64 科傾倒進第 2 篇」與 150 科塌陷（業疏殘餘塌陷 3→1、錨點 4008→4135；戒疏 7→1、錨點 5690→5777）；`site_kepan.py` 補 18 案 X0727 科名／標數顯示校字與校勘註、`闕` 不再誤併為 `缺`（根治「院有闕缺→缺缺」）、`分分` 殘字、重複「原書排科」註、`.kp-head` 加 `role="heading" aria-level`（lv1/lv2 對應 h3/h4 語意與既有 id 錨點）；離線包與 manifest 同步 | 8 書 0 錯、errors 0、QA ALL OK |
| 行事鈔 KP 根源修復 | 2027-01-02 | 新增 `_src/fix_xingshichao_kepan.py` 並掛入 `extract_kepan_x0738.py`：X0738 三處多科同列造成的父子誤掛（自恣「三若下僧數具缺」、二衣「二十下釋」四科、「七四藥」二子科）同步修復樹與對位（11 路徑重映射、_aid 不變、冪等）；`site_kepan.py` 不嵌入 116 個尾綴 `○` 預告／懸科（根治 29 處劈開鈔記、跨篇傾倒，正文 7485→7369 科，URL 別名保總表有效）、`ORD_CORE` 否定前行排除「十誦／十住／十輪／十方／十戒／十三僧殘／十五出界／六聚／三下」並保留「第○門」的「第」；13 處 X0738 子科數不符／漏標以 `KP_TITLE_CORRIGES`＋校勘註顯示校正，更正「初遮性往分」誤判並補 18 案底本疑似訛字註、`#kp-notes` 回連；`applyFilter()` 篇名命中展開全篇、`data-cbeta` 按鈕正名「對照錨點」、`.kp-var`／`search.js` 異體字表擴充；資源 v104 | 8 書 0 錯、errors 0、QA ALL OK |
| 科判解析／對位／閱讀體驗根治（P0–P2） | 2027-01-02 | **P0**：`site_kepan.normalize_row_ord()` 以頁面 pair id 重算 `ord`（三鈔 align 舊 `ord` 漂移 185／2716 列根治，`--fix-ord` 寫回）；`reapply_kepan_reply.py::resolve_pair_id()` 以 `src_sha1`（含連續子段拼接）還原舊 manifest 段號，義鈔 736 筆回覆套回（搬移 447、退回 35、15 筆 `○` 目錄列改錨同名科分）；單調不變量改 pair 級；新增 `audit_kepan.py --strict`（五書稽核，白名單 `LEGACY_UNANCHORED` 35／`LEGACY_INVERSIONS` 4）並掛入 `build_all.py`；**P1**：`.kp-group` flex 單行合併「祖先 › 葉」、lv5–lv8 層級樣式（不靠深縮排）、建置期角色 `kp-role-mark`／`kp-role-qa`、精簡模式只留最深實質科；**P2**：麵包屑逐段可點／超 5 段省略「… ›」／hide 模式提示鈕、抽屜改巢狀可摺疊樹＋scroll-spy＋統一 `jumpTo`＋Esc／背景關閉＋焦點管理、`☰` 改 inline SVG、`kp-total-link`／`kp-copy-link`、`kp_mode` 提前至 `<head>` 消 FOUC、`kp-guide` 圖例、`role`／`aria` 修正；`validate_site.py` `SIZE_FAIL` 2.5→3.0MB（`jieshu/p008.html` 2.51MB）；資源 v105 | 8 書 0 錯、errors 0、稽核 0 錯 |
| 行事鈔 KP 邏輯樹自動還原＋影印版目錄 | 2027-01-02 | 認清 CBETA 排印樹 ≠ 邏輯樹，改由載入期自動還原：`site_kepan.derive_root_attachments()` 配對「尾綴 ○ 預告 ↔ 展開」自動接回 9 個單科分塊（`x257 第三批文` 為卷末批文不接）；`data-depth`／`lv`／`--d` 全站 1–8 一致；`split_label()` `fen` 旗標把「篇第…分(N)」懸空「分」移入「分2科」徽章；`strip_local()` 補清 `kp-drawer-backdrop` 消 34 筆 DUPID；`#kp-notes` 標未對應單一科文之 `[A8-3]` 並說明 `[A8-1][A6-2][A7-2][A8-2]` 原典未列定義；卷別「13 篇／7 篇」改「分頁」口徑；指南「↳ 續前」註「部分典籍適用」；`VARMAP` 由 `VARIANTS` 動態生成；影印版 `COL_RATIO['hebian']=(33,67)` 定案、內文前 4 層科判目錄縮排＋固定右緣頁碼對齊、內文只嵌末層科名同段接原文、封面超量改「每篇截斷＋……」保留階層；資源 v106 | 8 書 0 錯、errors 0、稽核 0 錯；33:67 下 4／5／6 層 1843／1847／1852 頁，最多 376／377／379 頁 |

| 四書科判前端／校注／樹結構根治 | 2027-01-02 | 五書共通：`data-dl` 改輸出真實邏輯深度（`--dl` 僅視覺上限 8）、新增 `buildAncestors()` 由抽屜樹重建麵包屑、`updateCrumb()` 不再猜 `.kp-group`、`QA_TITLE_RE` 補「以難／轉難」且只標葉科、`collapseAll()` 死碼清除、`\u2f835` 修為 `\U0002f835` 並以 `/gu` 動態生成 VARMAP 根除 `⾃5` 壞鍵；新增 `attach_kepan_notes.py` 由 CBETA HTML 抽 32 條校注錨點（jieshu 7／yeshu 10／nicao 11／yichao 4 全數定位回連）與 `fix_kepan_tree_structure.py`（戒疏三處層級錯掛＋空節點 tn-3273，同步重算 kepan.json／tree_align／notes）、`fix_kepan_align_points.py`（戒疏結章門跨篇、尼鈔 kp-nicao-26 地持錯劃）；`_jieshu_vol()` 修 X39/X40 冊界、`chap_tree_by_root` 修 vtoc-4 第10篇卷別誤連；補錄 X0713／X0727 底本疑似訛誤校勘註 26 條；v107 三大守門 0 錯 | 本版手冊 |

---

## 8. 常見錯誤對照表（先查這裡，再決定停手或繼續）

| 看到的狀況 | 原因 | 處理 |
|:--|:--|:--|
| `canonical_guard` 報錯或列數不符 | 定稿被手改／底本缺檔 | 停手，保留訊息回報；不要手改定稿湊數 |
| 找不到 `TXT_句讀校定\*.txt` | 只 clone 了 git 倉庫（底本不入版控） | 向交付者索取原文材料目錄 |
| `validate_site` errors > 0、pair 數變了 | 切段／錨點被動到 | 先查資料（篇題列／定稿順序），不要直接改 EXPECT 硬湊；改 EXPECT 須註明日期與原因（手冊 §2.7） |
| 回覆套用 dry-run `errors>0` | 回覆檔格式／代號問題 | 照手冊 §2.3 修回覆檔（先備份原件），errors 歸零前不要 `--apply` |
| dry-run warnings「內容不同者」 | 重複代號兩版內容不同 | 人工比對兩版，確認哪版乾淨再繼續 |
| 同步時說備份已存在而中止 | 同日已同步過、備份同名 | 把舊備份改名保留（如 `_pre_<tag>`），再重跑同步 |
| trim 報 `list index out of range`、kept=0 | 已知問題：剩餘 0 檔時 README 更新出錯 | 刪檔其實已完成，忽略此 error，手動補 README（手冊 §2.6） |
| `build_all` 在 PDF 步驟失敗 | 未裝 LibreOffice 或 OneDrive 佔位符未下載 | 裝 LibreOffice／右鍵「永遠保留在本裝置上」，再重跑 |
| `--release` 失敗找不到 token | 未設定 `GH_TOKEN` | 一般維護不用；需要時設在本機環境變數，不要寫進任何檔案 |
| 路徑錯誤、找不到專案資料夾 | 指令不在專案根目錄，或殘留舊版腳本 | 在專案根目錄重跑；搜尋 `lionc` 確認無殘留硬編字串 |
| 中文輸出變亂碼 | PowerShell 編碼問題 | 用 `python -X utf8 ...` 執行 |
| OneDrive 跳出同步衝突／檔案遺失 | 多裝置同時改檔或大量刪檔同步 | 停手，先在 OneDrive 網頁版確認版本；重要目錄另存專案外備份 |
| `validate_site` 報 ASSETDIFF／版本號不一致 | 改了 `_src/` CSS/JS 沒同步 `docs/`，或沒升 `ASSET_VERSION`／批次換 `?v=` | 照 §3.2 升版＋同步＋重出離線包，不要手改 HTML |
| 工具列段別按鈕看不到 | `.tb-readtools` 被放回 `.tb-right` 內壓縮、或改成兩行／變暗禁用 | 還原 §3.2 單行結構，無段別則 `hidden` |
| 影印版 ZIP 裡多出舊命名檔案 | 分冊變動後目錄殘留孤兒檔，`make_bundles.py` 用 `glob` 全收 | 比對 index 的 `base`／`cover_base` 與實際檔名，移掉孤兒檔再重打包 |
| PDF 罕見字「開天窗」 | 標楷體 `DFKai-SB` 未收該字 | 勿改底本／換字；確認三套共用 `EK.add_text` 的 `FONT_FALLBACK`（§3.1），重出 |
| Word/PDF 某段譯文吞併後續條目 | `segments[0].translation` 誤存整列譯文 | 查定稿 `segments[].translation` 長度是否異常膨脹並修正（§5 第 15 條），重出 |
| 奇偶頁頁眉一個靠外、一個靠內 | 未開 `odd_and_even_pages_header_footer` 或偶數頁頁眉未靠左 | 照 §3.1 修 `setup_document()`／`setup_body_section()` |
| 合編某冊末「有鈔無記」／雙欄比單欄多 1 冊 | `CUT_ANCHORS['hebian']` 非唯一或切在記文前／雙欄逾 400 頁自動對半切 | 改用唯一命中鈔文且落完整科判起點的錨點（`四明發戒多少`／`疑惱比丘戒六十三`），全量重出並比對 index |
| 戒疏突然由 3 冊變 4 冊 | `HDR_FTR_CM`／域字級變動使「卷首＋第1篇」逾 `CAP_PAGES=400`，`glue` 失效 | 檢查 `setup_document()` 的 `Header`／`Footer` 樣式字級與邊距（§3.1） |
| 翻譯材料字數太離譜／送翻後爆量 | 把審閱稿 LOW/HIGH 套到重翻材料，或白話留空時誤判「原文 < LOW 就 1 檔」，或一次生多字數版本 | 照 §2 表改用原文漢字數 1500 字／檔、單一版重出 |
| 該有白話的材料段不見「白話：」行 | 拆檔時把原文／白話內的空行當段落結束 | 以 `[key]`／`## <代號>` 為塊起點重切並逐行比對（§5 第 18 條） |
| 影印版突然從 26 冊變 33 冊、跨頁孤兒變少 | 有人加回 `EK.no_row_split(row)`（`w:cantSplit`） | 移除 `export_photocopy_books.py::add_two_col::emit_pair` 的 `no_row_split`（§3.1，使用者定案） |
| 頁首「原文｜白話對照」錯位或換行 | 頁首用兩個 tab 或 `w:pBdr` 排在 `w:tabs` 之後 | 照 `_add_two_col_header_line`／`bottom_border` 單一定位點與排序修（§5 第 20 條） |
| 影印版 QA 報段落數不足（如 8861／8869） | `qa_photocopy.py` 雙欄期望值未經 `EK.coalesce_diagram_items` | 與渲染器同源變換，單欄不變（§3.1） |
| ZIP 解得 `BadZipFile` | 重建中斷留下寫一半的 DOCX | 重出受影響冊並跑 `qa_photocopy.py`／`qa_all_outputs.py`（§5 第 22 條） |
| 找不到 `_src/REPORT_*.md` 或舊稽核腳本 | 2026-12-28 已清理退役報告／一次性工具 | 查 `git log`；原檔在專案外備份，不要復活進 `_src/` |

**總原則：看不懂的錯誤不要猜、不要硬改。保留完整錯誤訊息與當下指令，回報交付者；資料類檔案（定稿／底本）改壞救不回，產出（docs／PDF）重跑就能再生。**

---

## 9. 暫存檔防範與定期清理（避免堆垃圾）

本專案以前曾在根目錄與 `_src/` 堆出上千支 log／截圖／備份暫存檔（配合 OneDrive 同步更慢）。現行防範規則：

| 類型 | 放哪裡 |
|:--|:--|
| 一次性腳本、測試輸出、截圖、log | 系統暫存目錄 `%TEMP%`（專案外，不要把個人路徑寫進文件） |
| 等待處理的更新 Word | `待更新WORD/`（見 §10，不入版控） |
| 執行中間檔（非得留在專案內才用） | 用完當次清掉；`.gitignore` 已擋 `_log_*.txt` 等，不代表可永久留 |

`_src/` 已於 2027-01-01 收斂為 **50 檔**（43 支現行 py＋2 份手冊＋4 個靜態資源＋`hb_align.json`），歷史報告／log／一次性工具不再滯留；但若日後累積，依下表清理。

**收尾固定動作**：任何一批維護結束前，跑一次清理腳本（預設只列不刪）：

```powershell
python -X utf8 _src/cleanup_workspace.py            # 先看清單
python -X utf8 _src/cleanup_workspace.py --apply    # 確認無誤才刪 AUTO 清單
```

- 腳本只刪白名單暫存（`__pycache__`、`*.pyc`、`~$*`、`_src/` 的 log／截圖／審閱中間 txt、`定稿/` 的 `_舊_*`／`*_before_*`／`*.bak*`、`docs/**/*.new`、`_apply_log/` 等），自動排除 git 追蹤檔，不碰 §0.6 禁區。
- `_備份_*` 目錄、進行中審閱稿、底本同步備份、`_退役頁面/` 只列出提醒、不自動刪；大刪前先備份到專案外、優先走回收站。注意 `--apply` 用 `os.remove` **永久刪除**，要可復原請用 PowerShell 的 `[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile/DeleteDirectory(..., 'OnlyErrorDialogs', 'SendToRecycleBin')` 分批送回收站（不需 `Add-Type`）；大型目錄一次整包可能報「系統呼叫層級錯誤」，先逐檔／逐子目錄送再清空殼。
- `make_offline_site.py` 每次會把打包暫存搬到 `_退役頁面/offline_stage/`（約 17 MB），跑完可清。

---

## 10. Word 回流更新流程（使用者改好的 DOCX 怎麼進定稿）

情境：使用者拿「白話對照本」Word 自己改了譯文，把改好的 `.docx` 交回來。**Word 永遠不是權威來源**，改動必須經回覆檔套用進定稿，再由 `build_all.py` 重新產出 Word，兩邊才會一致。

### 10.1 修改規則（交給改 Word 的人看）

1. 只改「白話」段落的文字；**原文段落、標題、凡例、目錄都不要動**。
2. 不要增刪段落，不要把段落合併或拆開（會讓對位失敗，流程停下回報）。
3. 檔案名稱不要改（腳本靠檔名判斷書別；改名了要另外告訴 Agent 用 `--book` 指定）。
4. 只適用單書版 DOCX（單欄或雙欄皆可）；**合編版與行事鈔資持記合排版不支援**，請走審閱 txt 流程（§2）。

### 10.2 操作步驟（維護者／Agent 照序執行）

```powershell
# 1) 把改好的 docx 放進 待更新WORD/（先備份原件到專案外）

# 2) 轉回覆檔＋差異報告（只讀取，不寫定稿）
python -X utf8 _src/docx_to_reply.py 待更新WORD\<改好的檔名>.docx --book <書代號>

# 3) 人工看差異報告（同目錄 *_差異報告.md）：變更是否合理、警告是否為正常省略段

# 4) 用標準工具先 dry-run，errors=0 且 warnings 已確認，才正式套用
python -X utf8 _src/apply_reply_all.py --reply 待更新WORD\<檔名>_回覆.txt --book <書代號>
python -X utf8 _src/apply_reply_all.py --reply 待更新WORD\<檔名>_回覆.txt --book <書代號> --apply

# 5) 重出全部 PDF，跑驗收（要同步更新網站時加 --site）
python -X utf8 _src/build_all.py
python -X utf8 _src/canonical_guard.py
python -X utf8 _src/validate_site.py

# 6) 收尾清理（§9）
python -X utf8 _src/cleanup_workspace.py
python -X utf8 _src/cleanup_workspace.py --apply
```

- `--book` 對照（七書統一口徑）：`xingshichao|zhichi|jieshu|yeshu|nicao|yichao|beilan`（§2 審閱流程另有 `hebian`，Word 回流不支援）。不給 `--book` 時腳本依檔名推斷；合編檔名會被拒絕（exit 2），看到拒絕訊息不要硬改檔名繞過，改走審閱 txt 流程。
- 腳本特性：依定稿順序循序對位原文，白話有改才列入回覆；戒疏律文段政策為不翻譯，docx 裡就算有譯文也會略過（報告註明筆數）；警告過多（>20）時不要套用，先看報告。
- 常見停手情況：警告出現「對位失敗」＝多半改到了原文欄或增刪／合併段落——退回請改 Word 的人照 §10.1 重改，不要自己猜哪段對哪段。
- 套用後 Word 會被 `build_all.py` 重新產出覆蓋，原本手改檔完成使命即可；原件備份到專案外後，從 `待更新WORD/` 清除。
