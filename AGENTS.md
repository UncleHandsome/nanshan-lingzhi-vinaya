# AGENTS.md — 南山律典白話專案：維護者手冊（交接版）

最後更新：2026-12-25（十輪校對修訂、產生器根源修復、雙欄合編第 14 篇重錨收斂 26 冊、全線重出與驗證）
對象：接手維護的人與 AGENT（不假設你是本專案專家）。
**第一次接手先看 §0.6 絕對禁區、§1.3 十五分鐘檢查、§2.1 操作指引；操作細節查 `_src/審閱翻譯流程手冊_20261220.md`，不要猜。**
專案現有 **七書**：六書（行事鈔、戒疏、業疏、尼鈔、義鈔、資持記）＋**南山律在家備覽略編（備覽，`beilan`）**；備覽只進一般版與網站，不在黑白影印版範圍（§3.1）。

| 章節 | 何時看 |
|:--|:--|
| §0 最高原則／§1 結構與檢查 | 開工前必讀（禁區、唯一資料來源、15 分鐘檢查） |
| §2 日常維護流程 | 收到回覆檔或要重出時 |
| §3 網站、出書與打包 | 改產生器／分冊／工具列／打包時 |
| §4 Git 紀律／§5 已知坑／§6 開工檢查 | 每次提交前、遇到怪象時 |
| §7 清理與修訂記錄／§8 錯誤對照表 | 查歷史口徑、先查錯誤再停手 |
| §9 暫存檔防範／§10 Word 回流 | 收尾清理、使用者改 Word 交回時 |

---

## 0. 最高原則

**從根源徹底解決問題：改造成因，不修表象、不打補丁、不繞過。**

> 遇到段落錯置、重複或提示外洩等問題，先定位錯誤落在資料流哪一層（見 §5 第 9 條），**改造成因的那一層，不在下游渲染器反覆修補**；若同一錯象改完渲染器重出仍在，即表示根源在資料層，應停手回源頭處理。

### 0.1 唯一資料來源

```text
定稿/*.jsonl              唯一資料來源（七書定稿，見第 1 節）
TXT_句讀校定/<book>.txt   底本原文（句讀校定本，raw 座標以此為準）
TXT/<書>.txt              CBETA 原始純文字（查證底本原字用）
```

- `docs/**/*.html`、`白話對照本/`、ZIP／Release 資產都是**產出**，不得手改，必須由產生器重建（見第 3 節）。
- 舊工作區資料（翻譯材料、舊網站頁、舊批次回覆等）已於 2026-12-20 交接清理全數刪除（見第 7 節），不要再找、也不要拿任何產出反推原文。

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
canonical_guard.py 七書 0 錯
validate_site.py errors 0
```

### 0.5 網站禁則

- **禁止直接改 `docs/**/*.html`**，禁止 regex patch HTML、手工補錨點。
- 網站只能由 `build_all.py` 或手冊 §2.7 的單書流程重建；錨點由標題生成，原文句讀用 `display_source`。
- 舊生成器（如已刪除的 `site2.py`）有頂層 `build()` 陷阱：**不要 import、不要 runpy、不要復活舊腳本**；不確定先讀手冊再動。

### 0.6 絕對不要動（禁區）

以下路徑／檔案無論如何不要刪、不要改名、不要移動，除非交付者當面指示：

- `.workbuddy-ai/`：其他 AI 工具的記憶資料，與本專案無關，**不要刪、不要改、不要讀取後外傳**。
- 金鑰／Token 檔：`.cbeta_key`、`.gh_token`、`.gemini_key`、`.qwen_key`、`.deepseek_key` 等（留本機、不入版控、不打包對外）。
- `TXT_句讀校定/` 七書底本（`jieshu/yeshu/xingshichao/zhichi/nicao/yichao/beilan.txt`）與 `TXT/` 原檔：底本唯一實體在這裡（git 沒有備份）。
- `定稿/*.jsonl`：權威資料，只能透過第 2 節的標準工具寫回，不要用記事本手改格式、不要整檔覆蓋。
- `docs/`：不要手改任何 HTML（見 §0.5）。

刪除任何目錄前，先確認它不在上述清單、且已通過第 6 節檢查清單。**本專案放在 OneDrive：刪除會同步到所有裝置、無法從回收桶以外復原，大刪除前先備份到專案外。**

---

## 1. 專案結構（2026-12-20 交接後）

根目錄只剩現行維護所需：

| 路徑 | 作用 | 版控 |
|:--|:--|:--:|
| `定稿/*.jsonl` | 七書定稿，唯一資料來源 | 追蹤 |
| `_src/` | 現行管線腳本（`_src/*.py`，52 支）＋手冊／報告／資產 | 追蹤 |
| `docs/` | 網站輸出（生成器產出，禁手改） | 追蹤 |
| `白話對照本/` | Word／PDF 成品（一般版標楷 4 目錄＋黑白影印版 4 目錄＋`影印版_合訂/`） | 追蹤 |
| `TXT/` | CBETA 原始純文字（5 個大檔＋`資持記/` 17 檔，查證用） | 忽略* |
| `TXT_句讀校定/` | 底本 7 書（raw 座標來源） | 忽略* |
| `TXT_分卷/`、`TXT_分卷_標點/`、`TXT_句讀/`、`原文/`、`_母本/` | 原文材料（實體目錄） | 忽略* |
| `AGENTS.md`、`README.md`、`README_專案結構.md`、`交接文件_從GitHub註冊到Fork完整指南.md` | 文件 | 追蹤 |
| `打包下載_ZIP/` | 本機 ZIP 副本（可由 `make_bundles.py`／離線腳本重出；下載頁指向 Release） | 忽略* |

\* 標「忽略」的原文材料不入 git（見 `.gitignore`）。**交接以整個工作資料夾為準**；只拿 git 倉庫 clone 不會得到底本，必須連同這些目錄一起交接／備份。2026-12-20 已把原 junction 全數實體化為真實目錄（見第 7 節），不再依賴任何歸檔連結。

名詞速解：**定稿**＝權威譯文資料（`定稿/*.jsonl`）；**底本**＝句讀校定原文（`TXT_句讀校定/`）；**審閱稿**＝切出送審的 txt；**回覆**＝審閱者改好的 txt；**同步**＝把定稿原文對回底本座標；**trim**＝刪掉已回覆完的審閱檔；**守門**＝`canonical_guard.py` 的定稿檢查。

### 1.1 七書定稿現況

| 書 | 定稿 | 列數 | 底本同步 |
|:--|:--|:--:|:--:|
| 戒疏 | `定稿/jieshu.jsonl` | 4,609 | 有（`TXT_句讀校定/jieshu.txt`） |
| 業疏 | `定稿/yeshu.jsonl` | 2,799 | 有 |
| 行事鈔 | `定稿/xingshichao.jsonl` | 2,118 | 有 |
| 資持記 | `定稿/zhichi.jsonl` | 4,345 | **無可靠底本，不同步** |
| 尼鈔 | `定稿/nicao.jsonl` | 808 | 有 |
| 義鈔 | `定稿/yichao.jsonl` | 364 | 有 |
| 備覽 | `定稿/beilan.jsonl` | 2,601 | 有（`TXT_句讀校定/beilan.txt`；代號 `BL0001`…、`vol=全書`） |

- 戒疏補入律文段不翻譯（譯文留空、網站顯示「（本段尚未白話）」、羯磨文綠色標示），維持空譯文政策。
- 戒疏既有未解（unresolved）5 列，同步時需 `--allow-unresolved` 並在報告註明：`09a_卷二下之二_0023`、`11b_卷三上之二_0043`、`JE-G09`、`16a_卷四上之一_0052`、`16c_卷四上之一_0046`。
- 備覽（南山律在家備覽略編）2026-12-23 新增：只進網站與一般版 Word/PDF，**不在黑白影印版範圍**；其定稿 `source == raw` 對 `TXT_句讀校定/beilan.txt`。
- 合編本（行事鈔＋資持記句級對照）由行事鈔／資持記兩書定稿生成，無獨立定稿檔。

### 1.2 定稿模型與命名

- 列結構：`key/book/book_id/label/source/translation/display_source/segments[{label,source,translation,display_source}]/raw_start/raw_end/vol/chunk/note/revised`。
- `raw_start/raw_end` 是底本漢字序（`[\u4e00-\u9fff]`）座標；`source` 漢字序列須等於底本切片（即 `source == raw`）。
- key 格式依書而異：多數書 `<卷代號>_<卷名>_<段號>`（如 `01a_卷一之一_0001`，尾碼 `L` 表長段拆列、`-n` 表拆分段），尼鈔／義鈔為純數字與 GAP 列，備覽為全書連續代號 `BL0001`…（`vol=全書`）。
- 維護細節（段別、同步、已知例外）以 `_src/審閱翻譯流程手冊_20261220.md` 為準。

### 1.3 第一次接手檢查（15 分鐘，先跑完再動任何東西）

打開 PowerShell，進到專案資料夾（就是你看到這份文件的那個資料夾），依序貼上執行：

```powershell
python -X utf8 _src/canonical_guard.py
python -X utf8 _src/validate_site.py
git status --short
```

- 第 1 行應顯示七書列數（4609／2799／2118／4345／808／364／2601）並寫「定稿守門通過：7 本、0 錯」。
- 第 2 行應以 `errors 0` 結束（SIZE 警告可忽略）；目前基準：`pages 118 (all html 123) anchors 112 pairs 27768 brbr 0 punct 0 search 27768 searchbad 0 errors 0 warns 4 v93`。
- 第 3 行是尚未提交的修改清單：2026-12-25 交接時 `main` 與 `origin/main` 同步、工作區乾淨（見 §7.2）；日後若有未提交批次，**不要 `git add -A` 整包提交**，先看懂再選擇性提交。
- 任何一行報錯：先停手，保留完整錯誤訊息，回報交付者，不要自行改資料／改網頁硬湊通過。

**環境需求**：網站／守門腳本只用 Python 3 標準函式庫；Word/PDF 產出、QA 與 Word 回流（`docx_to_reply.py`）需 `python-docx`（`pip install -r requirements.txt`）。本機預設 Python 3.13 缺 `python-docx`，Word／PDF／影印版 QA 請用 Python 3.14：`C:\Users\lionc\AppData\Local\Programs\Python\Python314\python.exe`，或設環境變數 `PY314` 指向該解譯器供 `build_all.py` 使用（見 §4）。PDF 轉檔需本機裝 LibreOffice；發 GitHub Release（`build_all.py --release`）才需要 `GH_TOKEN` 環境變數，一般維護不用。專案在 OneDrive 時，檔案可能是雲端佔位符，執行前可對資料夾右鍵選「永遠保留在本裝置上」，避免慢速下載／缺檔錯誤。

---

## 2. 日常維護流程（審閱翻譯，現行唯一流程）

舊批量翻譯／審核管線已於 2026-12-20 退役刪除，不再執行、不記錄。現行只有審閱流程：

```text
產審閱稿 → 外部翻譯／審閱回覆 → 套用寫回定稿 → 底本同步 → trim → 重建 → 驗證
```

```powershell
python -X utf8 _src/mk_gepian_txt.py --dry-run   # 產審閱稿（先看統計）
python -X utf8 _src/mk_gepian_txt.py             # 實作，輸出 各篇審閱稿6000_20261220/
python -X utf8 _src/apply_reply_all.py --reply <回覆檔> --book <book>            # dry-run 只檢查
python -X utf8 _src/apply_reply_all.py --reply <回覆檔> --book <book> --apply    # 全套寫回
```

- 一律用標準工具 `apply_reply_all.py`（串接 `apply_gepian_reply.py` → `sync_dinggao_raw.py` → `trim_gepian_txt.py` → 重建 → `validate_site.py`），**不要手寫一次性 apply 腳本**。完整規則見 `_src/回覆套用標準流程_20261211.md` 與審閱手冊第 2 節。
- 底本同步方向固定「定稿 source → 底本」，只改定稿 `raw_*` 不改底本內容之外的東西；資持記不同步。同日重跑同步備份已存在會中止，先改名保留舊備份再跑（手冊 §2.5）。
- `--book` 對照：`hebian`=行事鈔+資持記、`yeshu`、`jieshu`、`nicao`、`yichao`、`beilan`（合編為預設，單書務必明寫）。
- 每批寫 `_src/REPORT_<tag>套用_<日期>.md`；回覆檔放自建的批次資料夾（舊 `各篇txt_合併_20261203/` 已隨交接清理刪除，需要時重建）。

### 2.1 非專業操作指引（兩種最常見情況）

**情況 A：收到審閱者回覆檔，要更新內容到網站**

1. 先備份回覆檔原件（複製一份留底，不要直接在原檔上亂改）。
2. 先跑檢查版（不會寫入任何資料）：`python -X utf8 _src/apply_reply_all.py --reply <回覆檔路徑> --book <書代號>`。看到 `errors>0` 就停手，把錯誤訊息抄下回報；看到 warnings 特別寫「內容不同者」也要人工看過再繼續。
3. 沒錯誤才跑正式版：同一指令最後加 `--apply`。跑完等它自己結束，中間不要關閉 PowerShell 視窗。
4. 最後跑 §1.3 的兩行驗證，errors 0 才算完成；並依第 4 節選擇性提交本批檔案。

**情況 B：沒有新回覆，只想把現有定稿重新產出網站／Word／PDF**

1. 跑 `python -X utf8 _src/build_all.py`，等全部跑完（含 Word/PDF 與影印版重出，影印版約 20+ 分鐘；不要中途關視窗）。只改網站不動定稿時，改用 §3.2 最小流程，不要跑全量。
2. 若在 PDF 步驟失敗，多半是沒裝 LibreOffice：裝好後重跑即可，不是資料壞掉。
3. 跑完用 §1.3 的 `validate_site.py` 確認 errors 0。

兩種情況共同原則：**出紅字錯誤就停手、保留訊息、不要自己改 `docs/` 或定稿湊數**；產出重新產生即可，資料改壞通常救不回來。

---

## 3. 網站、出書與打包

```powershell
python -X utf8 _src/build_all.py            # 守門→網站→Word/PDF→打包→離線版→QA
python -X utf8 _src/build_all.py --release  # 另同步 GitHub Release（需 GH_TOKEN 環境變數）
```

- `build_all.py` 串接順序（任一步失敗即中止，不要手改產出補洞）：

```text
① 定稿守門 canonical_guard.py（七書）
② 靜態資源同步 _src → docs
③ 網站：render_canonical_cb.py（五書：戒疏／業疏／尼鈔／義鈔／備覽）
   → build_pian_volume_map.py → site_hebian2.py（合編卷頁）
   → yf22_rebuild_20261219.py（五書）→ site_hebian_chapters.py（合編章節頁）
   → build_search_index.py → build_nav_data.py → validate_site.py
④ 一般版 Word/PDF：export_kaiti_books.py（六書＋備覽）、export_hebian_books.py（合編）
⑤ 黑白影印版：export_photocopy_books.py → qa_photocopy.py
⑥ 打包與下游：make_bundles.py → manifest／下載頁（兩輪）
   → make_offline_site.py／make_single_file_site.py → 全量 QA qa_all_outputs.py
⑦ 可選 --release：make_release.py＋yf30_sync_release_assets.py
```
- 單書局部重建、EXPECT 常數修改規則見手冊 §2.7。尼鈔／義鈔有人工切分（尼鈔已切 8/9、義鈔內嵌切分），重建前先備份 `docs/` 並驗證 pair 數與非目標內容。
- 打包／Release 腳本讀環境變數 Token，不入庫；金鑰檔（`.cbeta_key`、`.gh_token` 等）留本機，絕不打包對外、絕不提交。現行 Release tag 記在 `docs/download_manifest.json` 的 `tag`（現為 `books-20261220-67cda1b`，manifest 123 檔），同步用 `yf30_sync_release_assets.py`（`--local-only` 只更新本機 manifest 大小；設 `GH_TOKEN` 才上傳）。

### 3.1 黑白影印版（`export_photocopy_books.py`）

影印版與一般版（`export_kaiti_books.py`／`export_hebian_books.py`）是**不同產品、不同規則**，不要混用參數或連帶改到。

**範圍與產出**
- 只出 **5 部**：戒疏 `jieshu`、業疏 `yeshu`、尼鈔 `nicao`、義鈔 `yichao`、合編 `hebian`（行事鈔／資持記僅作合編來源，不單獨出）。**南山律在家備覽略編（備覽）不在影印版範圍**，只在一般版。
- 版本：單欄／雙欄各一套，字級都是**原文 13pt／白話 13pt**、標楷體、黑白、固定行距 15pt；**白話與原文同色**（`TR_INK = INK`，2026-12-27 改，不再變淺以利黑白影印）。邊距（2026-12-27 定案）：上 0.8cm／下 0.5cm（`MARGIN_T_CM`／`MARGIN_B_CM`，上邊距受 0.5cm 頁眉＋8pt 字高限制不能再縮；下邊距 0.5cm 由頁腳頁碼決定）、內側 1.5cm、外側 0.8cm、頁眉頁腳距紙邊 **0.5cm**（`MARGIN_IN_CM`／`MARGIN_OUT_CM`／`HDR_FTR_CM`）；`setup_document()` 須明設 `Header` 樣式 8pt／`Footer` 樣式 9pt，否則 LibreOffice 計算 `STYLEREF`／`PAGE` 域時會繼承 Normal 13pt 把內文上下頂高。內文 **18.7×28.7cm**；`COL_TOTAL_CM` 由邊距推導（21.0−1.5−0.8=18.7），表格 `<w:tblCellMar>` 左右 28 twips、右欄不設縮排以避免中央欄線兩側空白過多。雙欄 `COL_RATIO` 依第 001 冊逐整數實測最少頁：合編 31:69、戒疏 38:62、業疏 38:62，尼鈔／義鈔維持 40:60。封面恢復 `EK.version_line`（建置時間＋定稿 commit），本冊目錄左右均分並加大字級（一般 14pt、尼鈔 15pt）。
- 每本各自從 `第001冊` 編號，檔名 `<書名>_<單欄|雙欄>_第NNN冊_影印版_<篇範圍>`。**2026-12-27 封面與內文拆成兩個檔案**：內文 `<base>.docx/.pdf`（第 1 頁即正文第 1 頁）、封面＋本冊目錄 `<base>_封面.docx/.pdf`（單頁）。輸出為四個扁平資料夾：`白話對照本/影印版_{單欄,雙欄}_{DOCX,PDF}/`（每冊 2 DOCX＋2 PDF，26 冊共 52 DOCX＋52 PDF），索引在 `白話對照本/影印版_index.json`（`items[]` 含 `base`、`cover_base`、`cover_pages`、`pages`、`layout`、`book`、`no`、`heads`；`prune_stale` 須同時保留 `base` 與 `cover_base`）。合訂本另在 `影印版_合訂/`（`export_combined_books.py` 分別讀 `<base>_封面.pdf` 與 `<base>.pdf` 組裝）。
- **現況（2026-12-27 封面與內文拆檔／頁眉頁腳距 0.5cm／上下邊距分設／域字級修復／白話同色／封面版本行與目錄放大後重出）**：單欄 14 冊（戒疏 4、業疏 3、尼鈔 1、義鈔 1、合編 5）＋雙欄 12 冊（戒疏 3、業疏 2、尼鈔 1、義鈔 1、合編 5）＝**26 冊**，內文最厚 **397 頁**（雙欄戒疏第 1 冊，卷首＋第 1 篇不拆），另有 26 份單頁封面。單／雙欄合冊數會隨譯文長度微調而互換，**以 `影印版_index.json` 為唯一依據**；目錄內檔數須與 index 完全一致（目前單欄 DOCX／PDF 各 28＝14 內文＋14 封面，雙欄各 24＝12＋12）。

**分冊與版式規則**
- 頁數硬上限 `MAX_PAGES = 400`（**內文**上限；封面＋目錄另為單頁檔），裝冊上限 `CAP_PAGES = 400`（與 `MAX_PAGES` 對齊；`measure_pian_pages` 實測即內文頁數，與正式內文 PDF 一致）、DP 平衡目標 `TARGET_PAGES = 360`。超 400 頁自動對半切再產，單篇內容超 400 頁會報錯中止。
- 分冊單位：**整篇**為最小單位做 DP 平衡（不為平均而拆篇）；合編、業疏走 `CUT_ANCHORS` 語意錨點切分（合編 4 刀 5 冊、業疏 1 刀 2 冊切在「大門第五、明通塞者」），錨點用原文子串定位而非寫死索引。戒疏不走錨點，改以 `glue=('卷首','第1篇')` 綁定同冊（僅在兩篇合計 ≤`CAP_PAGES` 時生效；2026-12-27 修好 Header／Footer 域字級並分設下邊距後實測 397 頁，綁定成 399 頁完整不拆、3 冊），其餘交 DP 裝冊。
- **僅篇號變動時另起一頁**：`add_heading` 對非首個且 `pian_no` 變動的 `Heading 2` 設 `page_break_before`（首篇緊接封面分節，不重複分頁；同篇各卷接續排，避免卷尾孤行與大留白）；`measure_pian_pages` 量測時同步，否則分冊頁數估算偏低。一般版／合編本來就每篇（分卷）另起新頁，不用改。
- 雙欄圖表：`add_two_col` 以 `EK.is_diagram(src, tr)` 判定，跨兩欄**合併全寬一列**（原文框圖在上、白話在下，即上下堆疊），不擠窄欄。2026-12-25 擴充判據：白話中 ≥2 行、每行 ≥3 個全形 `｜` 的整理表格（如業疏三宗戒體比較簡表）亦走全寬獨立列，避免窄欄腰斬書名號與詞組。
- **封面與內文分檔（2026-12-27）**：`build_cover_docx()` 產單頁封面＋本冊目錄（實測頁碼，`EK._map_pages(..., offset=0)` 回填）；`build_body_docx()` 直接把 `s0` 設為正文節（不另加 `NEW_PAGE` 分節，否則多一張空白首頁），第 1 頁即印刷第 1 頁，無封面／空白頁。先產內文 PDF、由其書籤取篇頁碼回填封面目錄，內文不須重產；頁眉右上動態篇名 `STYLEREF "Heading 2"`、正文頁碼從 1 起、鏡像裝訂邊（實體奇頁＝右頁 recto 左側裝訂邊較寬、偶頁較窄）。`qa_photocopy.py` 分別驗證封面單頁／目錄頁碼與內文頁數／裝訂邊／標籤數。昔日「封面＋目錄同頁＋空白分節＋正文第 3 頁」設計已退役。

**重建指令**（在專案根目錄執行；Word→PDF 需 LibreOffice `soffice`）

```powershell
# 1) 全量重建（單＋雙欄，約 20+ 分鐘）；自動重寫影印版_index.json，並清掉不在本次 index 的舊命名孤兒檔
python -X utf8 _src/export_photocopy_books.py

# 局部重建：--book / --layout(single|double) / --edition / --vol；不帶 --official 時寫入測試目錄 白話對照本/影印版_測試/（不碰正式）
python -X utf8 _src/export_photocopy_books.py --book jieshu --layout double
python -X utf8 _src/export_photocopy_books.py --layout double --official   # 寫正式目錄並合併 index（只替換對應 (edition, layout)）

# 2) 影印版專屬 QA（需 pymupdf／python-docx／pypdf；本機用 Python 3.14 執行，見 §1.3 環境需求）
python -X utf8 _src/qa_photocopy.py

# 3) 重建後要接的下游（否則下載頁／ZIP／Release 仍是舊影印版）
python -X utf8 _src/make_bundles.py
python -X utf8 _src/yf30_sync_release_assets.py --local-only
python -X utf8 _src/build_download_page.py
python -X utf8 _src/make_offline_site.py
python -X utf8 _src/make_single_file_site.py
python -X utf8 _src/yf30_sync_release_assets.py --local-only
python -X utf8 _src/build_download_page.py
# 再用 Python 3.14 跑 _src/qa_all_outputs.py；要上傳 Release 則設 GH_TOKEN 後跑 yf30_sync_release_assets.py
```

- **影印版欄寬不要用一般版的自動欄寬**（`EK.auto_col_ratio`）：曾試用導致影印版雙欄分冊由 13 冊拆成 18 冊、命名大亂，已還原為上表的依書固定比。若要改欄寬，先評估對分冊與 400 頁上限的影響。
- `make_bundles.py` 以 `glob` 直接掃四個影印版資料夾，**目錄裡任何舊命名殘檔都會被打進 ZIP**；這也是全量重建要清孤兒檔的原因。部分重建（`--official`）刻意不清，避免誤刪未重建書籍的檔案。
- 下載頁的「黑白影印版」區塊讀 `影印版_index.json` 與對應 `影印版_*.zip` 大小；只重建 Word/PDF 而不跑下游，頁面上顯示的冊數與連結不會更新。
- 合訂本在 `白話對照本/影印版_合訂/`（尼鈔＋義鈔單／雙欄 PDF 各 1、封面 DOCX 2），不在 `make_bundles.py` 的 ZIP 來源內。

#### 關鍵實作約束（2026-12-24/25 修復，勿回退；欄寬比 `COL_RATIO` 一路未動）
- **罕見字缺字根治**：標楷體 `DFKai-SB`（`kaiu.ttf`，22,186 字形）未收七書定稿中 155 個不同字符／2,724 次，LibreOffice 轉 PDF 時會「開天窗」（文字層有字但視覺空白）。根治在 DOCX 層：`_src/export_kaiti_books.py` 的 `FALLBACK_GROUPS`／`FONT_FALLBACK`／`add_text` 對未收字逐字設 `w:eastAsia` 為確含該字形的系統字體（`SimSun`、`SimSun-ExtB`、`SimSun-ExtG`、`Noto Serif SC`）；**一般版、合編、影印版三套共用 `EK.add_text`**，不可只在單一產生器修。實測罕見字實例 0 空白。
- **封面**：一般版／合編／影印版三套封面一律走 `EK.version_line()` 印出建置時間與定稿 commit（2026-12-27 影印版恢復，與一般版同源）；影印版本冊目錄 `half=True` 左右均分、字級 14pt（尼鈔 15pt）。
- **圖表判據與全寬圖列**：`EK.is_diagram()` 收緊為「原文須有 ≥2 框線字或換行框結構；或白話須有 ≥2 行以框線字起頭」，避免散文被誤判全寬；`EK.split_diagram_block()` 把「原文散文＋白話重繪框圖」拆成一般雙欄對照列＋全寬獨立圖列，保留雙欄對照線。
- **奇偶頁頁眉／頁腳對稱**：影印版 `setup_document()` 開 `odd_and_even_pages_header_footer=True`、封面分節清空 `s0.even_page_header` 與 `s0.even_page_footer`，`setup_body_section()` 補偶數頁靠左頁眉**及偶數頁置中 `PAGE` 域**（`sec.even_page_footer`，否則偶數書頁無頁碼），並顯式 unlink `sec.even_page_header`，使奇偶頁眉皆落外側、每頁皆有頁碼。
- **卷題歸屬只修 key→篇映射**：`render_canonical_cb.py` 的 `pian_override` 在卷題列原文含「下一篇」篇名核心且 `chunk_of` 判給上一篇時，改歸下一篇，只更新 `KEY_PIAN`／`定稿/<book>_key_pian.json`（下載頁導航與影印版分篇同源），**不改網站頁面分節與 pair 數**；已修業疏 4 處卷題孤懸上一篇末（`03a_卷一之三_0003-g28718`、`10a_卷二之四_0003-g121337`、`20a_卷四之三_0003-g278646`、`22a_卷四之五_0003-g307940`）。
- **封面分檔與 QA（2026-12-27 改）**：封面＋目錄改為 `<base>_封面.docx/.pdf` 單頁獨立檔，內文 `<base>.docx/.pdf` 第 1 頁即印刷第 1 頁（無封面後空白分節），`emit_booklet()` 目錄偏移改 `offset=0`；`qa_photocopy.py` 分別驗證封面單頁／目錄頁碼與內文頁數／裝訂邊／標籤數。正文邏輯第 1 頁＝實體第 1 頁（奇頁 recto），裝訂邊奇偶與邏輯頁一致（實體奇頁左側裝訂邊較寬、偶頁較窄），故 `qa_photocopy.py` 的 `inner` 取 `p % 2 == 1`、`outer` 取 `p % 2 == 0`（未改此判據會在 26 冊全數誤報「裝訂邊未生效」）。分冊上限與頁數以 `影印版_index.json` 為唯一依據。
- **封面作者與副題**：`export_kaiti_books.py` 的 `BOOK_AUTHORS` 三書「撰記」統一為「述記」（與卷首序文「宋元照律師述記」一致）；`BOOK_SUBTITLES['yeshu']` 已明列《隨機羯磨》原文＋道宣《業疏》＋元照《濟緣記》三書合排，影印版封面亦應帶上此副題（見 `add_cover`）。
- **注音防跨行**：`EK.add_text()` 對連續注音符号片段（`ㄅ–ㄦ`＋聲調）內部插 `U+2060 WORD JOINER`，避免窄欄把 `ㄒㄧㄥˊ` 拆成 `ㄒㄧ`／`ㄥˊ` 兩行；LibreOffice 轉 PDF 文本層仍輸出完整連續音節。三套產生器共用，欄寬比不需改動。
- **分冊錨點歷史**：合編 `CUT_ANCHORS['hebian']` 第 1 刀錨在唯一命中鈔文的 `四明發戒多少`（第 14 篇大科起，鈔／記成對不拆）；第 2 刀 2026-12-26 移至真實戒條「疑惱比丘戒六十三」，收斂雙欄 5 冊。戒疏原「二、就戒本中，文有六句」拆第 1 篇錨點已移除；業疏 `CUT_ANCHORS['yeshu']` 新增「大門第五、明通塞者」大科切點收斂為 2 冊。昔日渲染器補丁 `HEBIAN_ORPHAN_TITLES`／`fix_hebian_orphan_titles`／`STALE_NOTE` 已於 2026-12-26 全數移除（同篇各卷不再強制分頁後，戒名留原位即與釋文同頁，定稿按語本即正確）。

### 3.2 網站閱讀工具列與靜態資源（v93，2026-12-24）

**架構與版式（改動前先讀）**
- 靜態資源以 `_src/` 為源：`site.css`→`docs/style.css`、`nav.js`、`search.js`、`ui.js`。`build_all.py` 開頭會自動同步；**只改網頁資源、不重出書時**要手動複製這幾支到 `docs/`。
- 資源版本號在 `_src/site_assets.py` 的 `ASSET_VERSION`（現 `'93'`）。升版流程：改 `ASSET_VERSION` → 同步資源到 `docs/` → 把 `docs/**/*.html` 內 `?v=<舊>` 與 `data-nav-version="<舊>"` 批次換新號 → 跑 `validate_site.py`（會核對版本／資源一致）→ 重出離線包並同步 Release。**只改網站時不要重出 Word/PDF**（會把已定版的書檔覆蓋）。
- 頂欄 `.topbar` **必須維持單行**（使用者明確要求，不可改回兩行）。`.tb-readtools` 是 `.topbar` 直接子元素、`flex: 0 0 auto` 不壓縮、不橫向捲動；段別按鈕組 `.tb-labelseg` 以 `order:-1` 排最前，任何寬度都不會被擠出視野。
- 讓位階梯（`site.css` 檔末，寬→窄）：縮搜尋框（≤1420）→ 收搜尋框改鈕（≤1320）→ 收品牌字／分卷名（≤1220）→ 收選書（≤1120）→ 收分卷導覽（≤960）→ 收 crumb，閱讀工具內部可橫滑但段別鈕仍在最前（≤720）。
- 字級與字體：正文統一標楷體 `DFKai-SB`（`--font-body`）；原文 `--fs-o: calc(var(--fs) * 1.06)`（預設約 19px）、白話 `--fs-t: var(--fs)`（18px），即白話比原文小一號；`--fs` 滑桿同步縮放兩者。圖表段保留 `NSimSun` 等寬維持框線對齊。
- 並排：預設 `38:62`；`ui.js` 自動欄寬上限 `44%`、`minPct` 讀原文 `fontSize`（不是縮小後的白話字級）。欄寬百分比選單 `.tb-colselect` 用語意色 `--accent2`／`--surface-3`，勿改回未定義的 `--border`（曾因此整個邊框失效、看起來很淡）。
- 段別按鈕（記文／註文／律文／序文／疏文／鈔文／羯磨）：**本頁無該段別就 `hidden` 隱藏（不佔位）**；有則可點擊切換。不要改成變暗禁用（會把工具列擠爆，已試過並還原，見 `b66861a`）。
- 下載頁兩欄：`build_download_page.py` 的 `left = ['合編','戒本疏']`、其餘 4 本在右欄，按卡片高度平衡；改分配後重出 `docs/download.html` 與離線包。
- 離線包會內嵌 `docs/download.html`（含 ZIP 大小），所以改了 ZIP 或下載頁就要重出 `make_offline_site.py`／`make_single_file_site.py`，再跑兩輪 manifest／下載頁；否則離線版與線上不一致。

**只改網站的最小流程**（不碰 Word/PDF）
```powershell
python -X utf8 _src/validate_site.py
python -X utf8 _src/make_offline_site.py
python -X utf8 _src/make_single_file_site.py
python -X utf8 _src/yf30_sync_release_assets.py --local-only
python -X utf8 _src/build_download_page.py
# 設 GH_TOKEN 後：python -X utf8 _src/yf30_sync_release_assets.py
```
- 跑完 `make_offline_site.py` 會留下 `_退役頁面/offline_stage/` 暫存，記得送回收站（見 §9）。

---

## 4. Git 紀律

- 只 stage 本次真正改的檔案，**不要 `git add -A`**；工作區常有未提交批次，先 `git status` 核對再 stage（2026-12-25 全量重建確認來源單一時，已先按頂層目錄核對 238 個檔案清單才整批提交）。
- `白話對照本/` 內 DOCX／PDF、ZIP 索引與 `docs/` 皆為**追蹤中的交付物**，由 `build_all.py` 重出後照常提交；不推的是 `.new`、暫存頁、log、備份目錄、生成審閱 txt、金鑰／Token。
- 推前確認：`canonical_guard.py` 0 錯、`validate_site.py` errors 0、頁面 pair 數正確、非目標內容仍在。
- remote：`origin/main`（GitHub `UncleHandsome/nanshan-lingzhi-vinaya`）。
- 路徑已於交接前改為相對推導：`_src/` 腳本以 `__file__` 推導專案根目錄（`B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`），換機器／換路徑不需改路徑，指令請在專案根目錄執行。若仍報路徑錯誤，先全域搜尋 `lionc` 確認無殘留舊字串。`build_all.py` 的 Word 步驟解譯器可用環境變數 `PY314` 指定，預設使用執行 `build_all.py` 的當前 Python。

---

## 5. 已知坑（勿重犯）

1. 把整頁 `<main>` 換成長段、或 import 有頂層 `build()` 的舊網站腳本 → 全站被蓋。正確：只替換目標段落範圍，由生成器重建。
2. 用檔案存在判定完成（曾有整批空殼定稿）→ 要查覆蓋率與稽核（`canonical_guard.py`／`check_final_merge.py`）。
3. 把底本原字標成疑訛 → 先查 `TXT/` 原檔（見 §0.2）。
4. 回覆套用時重複代號未複核、整列錯貼 → dry-run warnings「內容不同者」務必人工核對；結構修正（拆段／併段／改標籤）不能走回覆套用，須直接寫定稿腳本（備份＋同步＋驗證）。
5. 同日底本同步備份已存在就硬跑 → 改名保留舊備份再同步。
6. trim 對不到拆分代號（u 代號）、kept=0 時報錯 → 已知手動處理流程（手冊 §2.6）。
7. PowerShell 內嵌長 `python -c` 會吃引號 → 腳本寫成 `.py` 檔再跑；暫存腳本放 `C:\Users\lionc\AppData\Local\Temp\opencode\`，不要散落根目錄。
8. 在 OneDrive 上大量刪檔非常慢且同步刪除所有裝置 → 刪除前先備份到專案外；不要對不確定的目錄用遞迴刪除。
9. **合編段落錯置／整段重複／提示外洩：先定位資料流層級，勿在渲染器反覆修補**。合編段落的資料流分四層，改錯層即無法根治：
   - 顯示原文：`定稿/*.jsonl` 的 `source`／`display_source`（`display_source` 為去會本標籤的顯示切片；相鄰兩筆 row 若誤填同一段合併原文，會造成整段重複）。
   - 段落對位與交錯順序：`定稿/對位結果_20261125/pairs_v2_index.json` 的 `units`（`chao`＝鈔文句段、`ji`＝記文 row key）。`chao: []` 的「裸記文 unit」會被 `site_hebian2.py:emit_units` 歸到該篇第一卷（`first_vol_of_ch`），與原本相鄰的戒條拆散、集中堆到篇首。修法是將裸記文 `ji` 併入其邏輯宿主 unit（緊鄰前一個帶 `chao` 的 unit）並刪除裸 unit，且須保持 `seen_c`／`seen_j` 各不出現兩次。
   - 譯文：`定稿/*.jsonl` 的 `translation`／`segments[].translation`。審閱期殘留的「切斷／承接／接前」等獨立流程括號句須清除（「承接上文」多數是正文中正常的文義銜接，只刪獨立的流程括號句）。
   - 渲染器：`_src/site_hebian2.py`（卷頁）、`site_hebian_chapters.py`（章節頁）、`export_hebian_books.py:load_vol`（**合編 Word/PDF 的譯文來自 `docs/hebian/<卷>.html`，不是直接讀定稿**）。這層只負責照資料輸出。
   - **修對流程**：先 `canonical_guard.py` → 改定稿／對位資料（備份＋核對 `source==raw` 不變）→ 跑完整網站段（`render_canonical_cb` 五書→`build_pian_volume_map`→`site_hebian2`→`yf22`→`site_hebian_chapters`→`build_search_index`→`build_nav_data`；只單跑其中幾支會打亂索引）→ `validate_site.py errors 0` → 需要時重出合編 PDF／影印版 → `qa_photocopy.py ALL OK` → PDF 文本層逐項核對目標錯象歸零。
10. **改 CSS/JS 沒升 `ASSET_VERSION`／沒同步 `docs/` 副本** → 瀏覽器吃舊快取、`validate_site.py` ASSETDIFF 失敗、離線版仍是舊樣式。照 §3.2 升版＋同步＋重出離線包。
11. **把頂欄改回兩行、或把段別按鈕改成變暗禁用** → 使用者已明確要求單行、沒有就隱藏（`b66861a` 已還原一次）。改工具列前先讀 §3.2 的結構與讓位階梯。
12. **只改網站卻跑了 `build_all.py`／重出 Word/PDF** → 會把已定版書檔全部重出（影印版舊版欄寬／分冊可能被改掉）。只改網頁時照 §3.2 最小流程；只有改定稿內容才需要全量重建。
13. **影印版分冊／命名變動後目錄殘留舊檔**：`export_photocopy_books.py` 全量重建已加 `prune_stale` 自動清不在 index 的舊命名檔；但部分重建（`--official`）與從 git 還原後**不會**自動清，重打包前先比對 index 的 `base` 與四個目錄實際檔名（以 `影印版_index.json` 為準，見 §3.1），否則 `make_bundles.py` 的 `glob` 會把孤兒檔打進 ZIP（2026-12-24 已清掉 2 個舊命名 DOCX）。
14. **改完 ZIP／下載頁沒跑兩輪 manifest→下載頁→離線包** → 下載頁顯示的檔案大小與實際 Release 資產不符，離線包內的下載頁也是舊的。照 §3.1 下游鏈跑完整。
15. **只改 `row.translation` 沒同步 `segments[].translation`** → 網站四書走 `extract_blocks()` 實際讀 `segments[*].translation`，Word/PDF 亦可能取段譯文，造成「定稿已修、網站／書仍是舊文」。任何手改定稿譯文都要**同步改動 `row.translation` 與每個 `segments[].translation`，但兩者各自獨立變換、絕不可用 `''.join(seg.translation)` 覆蓋 `row.translation`**（`row.translation` 特有的 `\n\n` 段落換行會被抹掉，2026-12-25 曾因此誤傷 2,494 列）；`apply_reply_all.py` 標準流程會正確同步，手寫腳本不會。另：`segments[0].translation` 誤把整列譯文吞入（2026-12-25 已根治戒疏 `16a_卷四上之一_0016`、業疏 `22b_卷四之五_0068` 兩列）會造成 Word/PDF 整段重複吞併，修訂時以 `len(segments[0].translation)` 異常膨脹為線索全庫掃描。
16. **過度寬泛 regex 清顯示層標籤** → 曾因同時正規化換行誤觸 1,163 列。清 `display_source`／`translation` 只匹配舊式短標籤，並以 `assert han(new_source) == han(old_source)` 把關；`source` 含漢字的舊式 `【律】`／`【疏】`／`【註】` 受 `source == raw` 保護，不可直接刪。

---

## 6. 開工檢查清單

1. 先讀本文件與 `_src/審閱翻譯流程手冊_20261220.md`。
2. 確認要動的是原文、譯文、切點還是網站；先跑 `canonical_guard.py` 看現況。
3. 查 `TXT/` 原檔，不要先標錯字。
4. 動網站：先備份 `docs/`；產 `.new` 或走生成器，驗證後才覆蓋。
5. 只 stage 本次檔案，驗證後再 push。
6. 不確定就停下來查，不要猜測補洞。

---

## 7. 交接清理記錄（2026-12-20）

本次交接已完成大清理，專案不再依賴任何歸檔／連結：

- **Junction 實體化**（真實目錄取代連結，內容與入口數驗證一致）：`TXT`、`TXT_句讀校定`、`_母本`（原懸空連結已修復）、`TXT_分卷`、`TXT_分卷_標點`、`TXT_句讀`、`原文`。
- **已刪 legacy**：`_清理歸檔_20261214/`、工作區內 `三大部_ARCHIVE_20261122/`、同層兄弟資料夾 `XW\三大部_ARCHIVE_20261122/`（11 月舊工作區）、`各篇txt_合併_20261203/` 舊回覆（已套用入定稿）、`_src/` 孤兒中間資料（`cbeta_*.json`、`gap*.json`）、各類備份／暫存／log（見手冊 §4）。`.workbuddy-ai/`（AI 工具記憶）依指示保留，未動。
- **搬入保留**：兄弟歸檔的 `hb_align.json` 已複製到 `_src/hb_align.json`，`site_hebian.py` 的 `ARC_WORK` 已改指該副本。
- **保留產出**：`docs/` 與 `白話對照本/`（追蹤中，可由 `build_all.py` 重出）。
- 交接時工作區尚有先前批次的未提交修改（定稿／docs／`_src`／`白話對照本` 等）與本次文件修改（`AGENTS.md`、手冊、`.gitignore`、`README_專案結構.md`、`site_hebian.py`、`render_prompt_page.py`、`_src/hb_align.json` 新增）：接手後請先跑第 6 節檢查清單驗收，再決定選擇性提交，**不要 `git add -A`**。（此為 12-20 交接當下狀態；2026-12-25 已全部提交，見 §7.2。）

### 7.1 第二輪清理（2026-12-24）

- **回收站清除（不另備份，使用者確認）**：`_src/__pycache__/`、`_apply_log/`、`白話對照本/影印版_測試/`、`_src/_備份_beilan材料_before_mixedfix_20261223/`、`_備份_舊材料/`、`南山律在家備覽略編_翻譯材料1500字/`（144 檔、17.5 MB）；`_退役頁面/` 全部（7,597 檔、16.5 GB，分 87 批每批 ≤300 MB 確保進回收站）；`定稿/_舊_beilan_*` 與 `beilan.jsonl.bak`（9 檔、30.5 MB）。
- **影印版孤兒清理**：移除 `影印版_{單欄,雙欄}_DOCX/` 兩個舊命名 `第003冊_影印版_第4篇~第8篇.docx`（不在 index、PDF 已是第5篇~第8篇），重打包 ZIP（`影印版_戒疏.zip` 12 檔、`影印版_全部.zip` 52 檔）並同步 Release。（此為當時數字，現況見 §3.1。）
- **腳本修正**：`cleanup_workspace.py` 不再把 `_退役頁面` 列入 AUTO 自動刪（改只提醒，因為它是數 GB 的舊版成品）；`export_photocopy_books.py` 全量重建加回 `prune_stale`。
- **仍存在**：空目錄 `各篇txt_合併_20261203/`（0 檔；系統安全刪除機制攔截，無影響，可日後手動刪）。
- **Release 殘留資產已清除（2026-12-24）**：`books-20261220-67cda1b` 原有 28 個舊版殘留資產（`xingshichao-*`、`zhichi-*`、`photocopy-xingshichao.zip`、`photocopy-zhichi.zip`，共 218.5 MB，不在 manifest、不被下載頁引用）已全數從 Release 刪除，現 Release 恰好 123 個 assets，與 `download_manifest.json` 完全一致。

### 7.2 八輪校對修訂與全線重出（2026-12-25）

- **資料層**（全程 `source == raw` 不變、同步 `segments` 層）：資持記【記文】336 段補譯、戒疏 53 段＋12 行顯示層標籤、業疏／戒疏 2 行 `segments[0].translation` 誤拼接根治、第四批 7 段、第七輪括號錯配 26＋3 行與修訂日誌口吻 3 處、第八輪義鈔 6 行／尼鈔 8 行＋15 行 `display_source`。
- **產生器層**：見 §3.1「關鍵實作約束」；欄寬比 `COL_RATIO` 未動。
- **全線重出**：`build_all.py` 43 分 8 秒完成，守門 7 本 0 錯、網站 errors 0（pairs／search 27768、v93）、一般版 54 檔、合編 12 卷×2、影印版 27 冊最多 398 頁、ZIP 14 個 824.4 MB、離線包、manifest 123 檔、全量 QA `ALL OK`。
- **提交**：`91acc6e`（262 檔，+7014／−789）已推 `origin/main`，工作區乾淨；回覆檔留底 `校對修訂_20261224/`、補譯材料 `補譯材料_資持記記文_1500字_20261224/` 一併入庫。
- **同日續：手冊整理與標籤歸一**：整理本文件（見 §0 導覽、§7.2 各節）；回查「3,813 處」並完成確定性歸一 372 列／1,081 處（見下節），再跑 `build_all.py` 全量重出（27 冊、最多 398 頁、全量 QA `ALL OK`），單欄／雙欄合編冊數因譯文微調互換為 5／6。
- **校勘／夾註標籤歸一（回查後正名）**：早期「27 種形態、3,813 處」是字串直接計數（含子串重複、普通詞，約 63% 本已合凡例）。2026-12-25 以堆疊配對做確定性歸一 **372 列、1,081 處**（`（原註：…）`／`（夾註：…）`→`〔…〕`、`原注`→`原註`、`[按：…]`／`[註：…]`→正規括號），行／段譯文各自獨立變換、絕不以 `segments` 拼接覆蓋 `row.translation`（會抹掉段落換行），`source`／`raw_*`／換行零變動；守門 0 錯。餘約 180 處為凡例提及、普通詞或需語義判定者，保留人工審校。詳見 `白話對照本/說明.md` 凡例。
- **第九輪（2026-12-25）**：合編第 001 冊與戒疏第 001–003 冊四份報告逐條核查，絕大多數點名項屬舊版 PDF 已修；實修影印版偶數書頁頁碼（`even_page_footer`）、注音防跨行（`U+2060`）、8 行定稿（反引號外洩 2 行、過時「突入王宮」按語 2 條、`（案：`→`（按：` 4 處），行／段譯文各自獨立替換、換行零變動、守門 0 錯。詳見 `校對修訂_20261224/校對核查與修訂報告.md` 第九輪。
- **第十輪（2026-12-25）**：合編第 002 冊與業疏第 001／002 冊三份報告核查，實修 8 行定稿（業疏 `15a_卷三之四_0040` 左右欄不同步、卷四十四誤標〈說戒犍度〉、`08a_卷二之二_0033` 按語指代反了；資持記 3 處「反切」贅字、第 4–16 條按語位置、地獄年數省「萬」與布薩算法補註；行事鈔「你在作在家人」潤飾），換行零變動、守門 0 錯；並查明雙欄合編第 14 篇分兩冊係 408 頁超上限自動對半切（見 §3.1）。
- **第十一輪（2026-12-25，雙欄第 14 篇重拆）**：依使用者要求把雙欄合編由 6 冊收斂為 5 冊，並驗證各冊界皆為真實科判／戒條分界。`CUT_ANCHORS['hebian']` 第 1 刀由 `非色者，非塵大所成，以五義來證`（落在無作戒體「非色非心」論述中段）改為全書唯一且為大科起點的 `四明發戒多少`；試跑雙欄實測 389／389／387／397／398 頁（全 ≤400、不觸發自動對半切），逐冊核對四處冊界：第 7 篇→第 8 篇、第 14 篇「三明發戒緣境寬狹」收結→「四明發戒多少」大科起（鈔／記成對）、前戒「不犯者…」→「不受諫戒五十四」戒條起、第 17 篇→第 18 篇。影印版總冊數 26（單欄 13＋雙欄 13），與單欄合編一致；其餘尚未重建的產出一併由 `build_all.py` 全線重出。
- **第十二輪（2026-12-25，業疏第 001 冊 301 頁兩份細部報告）**：逐條比對 `定稿/yeshu.jsonl`、`TXT_句讀校定/yeshu.txt` 與 CBETA 原檔，絕大多數點名項屬舊版 PDF 已修（橫厲／猶闢、瞥念、十六千歲、若網目之在綱、互即是徧、聾聞聲者、徙出作也、苾芻、玉麈、分佉闍尼、窖窨、憒鬧、毗舍佉母、第 41 冊、p.296–298 殘留前綴、孤行卷題與卷二之四卷題歸屬等）；`䩭連`（CBETA 亦作「䩭連」，「䩭」為「羈」異體，非「鞫」）、`其止以美其作`、`動𦁊形網`、`柘迦羅`、`七盤陀／七槃陀`、`此謂羯磨一分…` 重出夾注等属底本原字，不逕改 `source`。實修 10 行定稿（略條目補頓號與末行標題誤併按語、以事陶治按語移回「十五」段、重出夾注改譯、反切「奴巧反」補讀音、柘迦羅／其止／動𦁊形網／七盤陀按語、羅閱城補注、三後報標點）＋`BOOK_AUTHORS`「撰記→述記」＋`qa_photocopy.py` 空白頁後裝訂邊奇偶判據。守門 7 本 0 錯、影印版 QA 26 冊 ALL OK。詳見 `校對修訂_20261224/校對核查與修訂報告.md` 第十二輪。
- **第十三輪（2026-12-25，業疏第 002 冊 305 頁兩份報告）**：報告點名 10 組新訛誤（`淪歷下地`、`二曰～五曰`、`六曰依止`、`婬母`、`二徧該生境`、`《玅玄》`、`霅川岳師`、`霅溪`、`劉勰` 等）與系統性「偏→徧」44 處在現行定稿**全部已修**；7 個高危字（`紗`／`雪`／`姪`／`闇`／`偏`／`日`／`己`）覆核無漏，剩餘 42 處「偏」皆為偏頗／偏袒正用。實修 5 行定稿（`display_source`「不與五、十，二戒」斷句、婆提贅語、「辡」字源說明、對照表「應身佛（化身佛）」、楊輦／楊都史地按語），守門 7 本 0 錯。詳見 `校對修訂_20261224/校對核查與修訂報告.md` 第十三輪。
- **第十四輪（2026-12-25，業疏第 003 冊 236 頁第 4～10 篇兩份報告）**：第一份 14 項左欄形訛（必非己分、紗縠、襜如、祇支、金粟、汝有是長衣、揵槌、沿隨、毘蘭若、昆→毘通檢等）與續報 11 項（跋闍、夾紵、蒲闍尼／佉闍尼、蕤、毘羅然、𨃓迦羅毘、劒珮、婬女、一徧／十萬徧、玅藥）在現行定稿與 PDF **全部已修**，封面空白頁、卷題錯位（pian_override 移至第 6／9 篇首）、科判圖註記、反切注音、做效／虛懷／不求脫離亦已修；腹破實為底本原字。實修 7 行定稿（非販博字義與「明」疑「非」按語、2 處括號後贅頓號、底本省「四、」按語、袈裟味 kaṣāya 澀味按語、濫褒／深褒「褒＝聚斂」按語），守門 7 本 0 錯。寡頁 p.219／p.235 為固定行距自然換頁，不單冊微調。詳見 `校對修訂_20261224/校對核查與修訂報告.md` 第十四輪。
- **第十五輪（2026-12-26，合編第 002 冊 389 頁第 8～14 篇四份報告）**：左欄形訛 30 餘處（羖羊、髮痶瘓、㿗、癭、澹癊、百二十六、慧風掩扇、潸然、嵓窟、廕覆、揲葉、榰腳、陛奚反、曇無讖、八分齋、須闍多、受想行識等）在現行定稿 **全部已修**；實修 17 列定稿（簡稱《多論》、九百千歲口徑統一、癲狂→顛狂、噆字注音與「匝」讀音、二字錯算數按語與千萬省寫提前、今本／底本／鈔文校記指涉改明、釋迦方志里數、楊通揚、元嘉十年互見、澡罐二斗互見、重複句號）並根源修復 `export_kaiti_books.py::clean()` 誤刪「【羯磨文】：」列舉子項標籤。守門 7 本 0 錯。詳見 `校對修訂_20261224/校對核查與修訂報告.md` 第十五輪。
- **第十六輪（2026-12-26，合編第 003 冊 387 頁卷中之一～之三四份報告）**：報告點名 17 種系統性轉碼訛誤（昆→毘、臾→耎、怯→佉、裏→裹、鼓→豉、敷→藪、銪→鏘、蒼→菴、餅→瓶、櫪→攊、氈→㲲、點→黠、蟲→蟁、華芨→蓽茇、檜→𥟠、西→酉、藥→糱）與逐頁硬傷在現行定稿 **全部已修**；實修 9 列定稿（底本切分邊界重複夾註 3 處只清 display_source／translation 以維持 source==raw；GAP41 〔此謂情礙〕左右欄位移；涶／婬校記、陶非窯異體字、周制三升三合按語、買→賣按語），守門 7 本 0 錯。兩大區塊鈔記未交錯源自 docs/hebian 對位表、孤行頁與章末留白源自固定行距與分冊硬切，均未擅動，待確認。詳見 `校對修訂_20261224/校對核查與修訂報告.md` 第十六輪。
- **第十七輪（2026-12-26，合編第 004 冊 397 頁第 14～17 篇三份報告）**：系統性「竝→啦」與 20 餘種形近／罕用字轉碼訛誤（粟散、噏飯、罯、眨、腨／縳、𣯊、笞、末代、徙、強、匕、髠頭、揩、抖擻、硨磲、匙筯、媟慢、幟、婆麤富羅、生絲繒、毘尼母、訃請、硫黃等）在現行定稿 **全部已修**；實修 7 列定稿（GAP32 〈僧網大綱篇〉誤校、757 底本切分邊界重複夾註只清顯示層、759 不犯開緣三／四拆分、967 偷蘭遮五十七億六十千歲按語、12580 校改措辭、9256 十六人各一表述、12546 歎叉／勑叉異文），守門 7 本 0 錯。10 處樹狀圖橫排錯位、跨頁斷列、章末短頁與全書體例統一待確認。詳見 `校對修訂_20261224/校對核查與修訂報告.md` 第十七輪。
- **第十八輪（2026-12-26，合編第 005 冊 398 頁第 18～30 篇三份報告）**：報告點名 12＋15 處「同字自釋／同字互校」與 `梅檀／梅延→栴檀／旃檀`、`氈→氎`、`捏→挃`、`麨麥→䵃麥`、`篷→籧`、`祖禮→徂禮`、`棍／硯→掍／鋧`、`泰斗→秦斗`、`ㄏㄧㄚˋ→ㄒㄧㄚˋ`、`騍→騲`、`撮→掇`、`岐峨→岥峨`、`勤→勦`、`不撲→不揲`、`畫夜→晝夜`、`自誰→自誑`、`刨→ㄆㄠˋ`、`戶鉤闢→𨷲`、`巾濮→巾𣾴`、`梗米→粳米`、`剟→剗`、`郝嘉賓→郗嘉賓` 等系統性訛誤在現行定稿 **全部已修**；Regex 全書掃描「同字自釋」0 真實殘留。實修 8 列定稿（13692 七日藥說淨律義誤釋、1131 誤貼𮒂贅註、13710 重複按語、13885／14216 牸牛／草馬釋義對位、13900 棲悽釋義、14506 批文缺鈔文按語以存底本之真、13869 十粟／六粟異文按語），守門 7 本 0 錯。未重出、未提交，依使用者指示「先不要重出」。**同日續修**：① 根源修復合編第 003 冊兩大段鈔記未交錯——`定稿/xingshichao.jsonl` 兩處卷界 `chunk` 標錯（卷中之二應起 key 617 誤從 620 起共 14 列；卷中之三應起 `GAP48-1` 誤從 681 起共 28 列），`site_hebian.py`／`export_hebian_books.py` 依 `chunk` 分卷致鈔記分離，已改正 42 列並重建 `docs/hebian`（p016/p017 最大同側連續段 20+→≤3）；② 影印版 `build_docx`／`measure_pian_pages` 改僅篇號變動時分頁（同篇各卷接續排）＋標題間距 3pt/0pt，消除孤行頁 p.333 與章末留白；③ `zhichi` 第 18～30 篇篇首導題 13 列統一為「解釋〈○○篇〉（卷下之○）：」；④ 依 §0 復查前幾輪渲染器補丁並回歸根源：移除 `export_photocopy_books.py` 的 `STALE_NOTE` 與硬編 `fix_hebian_orphan_titles`（同篇各卷不再分頁後，戒名留原位即同頁，`zhichi/12376` 按語本即正確），`xingshichao/508` 譯文 `【白文】：`／`【羯磨文】：` 改「白文」／「羯磨文」，`clean()` 改只去行首段別標籤（保留 102 處行內指涉，`docx_to_reply.py` 同步）。已依指示全線重出，`build_all.py` 全量完成：`validate_site.py` errors 0（pairs 27745）、影印版 QA 26 冊 ALL OK（最多 399 頁）、全量 QA ALL OK；合編第 003 冊雙欄 385 頁已恢復鈔記逐段交錯。詳見 `校對修訂_20261224/校對核查與修訂報告.md` 第十八輪。
- **待確認範圍**：孤立稀疏尾頁、戒疏頁眉／目錄粒度、9 處「CBETA 電子文本未附圖檔」按語與 4 圖補繪、「四諍九品×七滅諍法」簡表、注音／反切用字體例一致化（注音跨行斷裂已由 `U+2060` 根治）、封面「黑白影印」文案與收錄範圍／冊末終止標示、`JE-G01-8` 序末版本尾注、「衣主」改譯「淨施主」、淫／婬與呵責／訶責異體字全面一致化、上述約 180 處模糊標籤人工審校；GitHub Release 資產已於 2026-12-25 全數上傳（`books-20261220-67cda1b` 123 檔，名稱與大小與 manifest 完全一致；日後重出後設 `GH_TOKEN` 跑 `yf30_sync_release_assets.py` 同步）。明細見 `校對修訂_20261224/校對核查與修訂報告.md`。

---

## 8. 常見錯誤對照表（先查這裡，再決定停手或繼續）

| 看到的狀況 | 原因 | 處理 |
|:--|:--|:--|
| `canonical_guard` 報錯或列數不符 | 定稿被手改／底本缺檔 | 停手，保留訊息回報；不要手改定稿湊數 |
| 找不到 `TXT_句讀校定\*.txt` | 只 clone 了 git 倉庫（底本不入版控） | 向交付者索取原文材料目錄，放到專案根目錄同名資料夾 |
| `validate_site` errors > 0、pair 數變了 | 切段／錨點被動到 | 先查資料（篇題列／定稿順序），不要直接改 EXPECT 硬湊；改 EXPECT 須註明日期與原因（手冊 §2.7） |
| 回覆套用 dry-run `errors>0` | 回覆檔格式／代號問題 | 照手冊 §2.3 修回覆檔（先備份原件），errors 歸零前不要 `--apply` |
| dry-run warnings「內容不同者」 | 重複代號兩版內容不同 | 人工比對兩版，確認哪版乾淨再繼續，不要直接套用 |
| 同步時說備份已存在而中止 | 同日已同步過、備份同名 | 把舊備份改名保留（如加 `_pre_<tag>`），再重跑同步（手冊 §2.5） |
| trim 報 `list index out of range`、kept=0 | 已知問題：剩餘 0 檔時 README 更新出錯 | 刪檔其實已完成，忽略此 error，手動補 README 即可（手冊 §2.6） |
| `build_all` 在 PDF 步驟失敗 | 未裝 LibreOffice 或 OneDrive 佔位符未下載 | 裝 LibreOffice／對資料夾右鍵「永遠保留在本裝置上」，再重跑 |
| `--release` 失敗找不到 token | 未設定 `GH_TOKEN` 環境變數 | 一般維護不用 `--release`；需要時才向交付者索取並設在本機環境變數，不要寫進任何檔案 |
| 路徑錯誤、找不到專案資料夾 | 指令不在專案根目錄執行，或殘留舊版腳本 | 在專案根目錄重跑；再搜尋 `lionc` 確認無殘留硬編字串（現行腳本已改相對推導，見第 4 節） |
| 中文輸出變亂碼 | PowerShell 編碼問題 | 用 §1.3 指令形式（`python -X utf8 ...`）執行，不要改用其他呼叫方式 |
| OneDrive 跳出同步衝突／檔案遺失 | 多裝置同時改檔或大量刪檔同步 | 停手，先在 OneDrive 網頁版確認版本；重要目錄（`定稿/`、`TXT_句讀校定/`）建議另存一份專案外備份 |
| `check_final_merge.py --final` 第 5 項「缺開頭標籤」整項 FAIL、第 6 項待跑 | 該腳本是舊再審時代的檢查，第 5 項期待譯文以段別標籤開頭，與現行定稿格式不合；第 6 項要舊拆回計畫檔（已刪） | 已知落差，不要因此改定稿湊標籤；日常驗收以 `build_all.py` 內建的 `canonical_guard.py`＋`validate_site.py` 為準（兩者皆過才算完成）。該腳本第 1–4 項（source==raw、未定位、重疊、空白譯文）仍可作參考，五書有底本者應全過、資持記第 1 項未驗屬正常 |
| `validate_site` 報 ASSETDIFF／版本號不一致 | 改了 `_src/` 的 CSS/JS 沒同步到 `docs/`，或沒升 `ASSET_VERSION`／批次換 `?v=` | 照 §3.2 升版流程重做（同步資源＋全站版本號），不要手改 HTML 內容 |
| 工具列段別按鈕（記文／註文／律文／疏文）看不到 | `.tb-readtools` 被放回 `.tb-right` 內壓縮、或改成兩行／變暗禁用 | 還原為 §3.2 單行結構：`.tb-readtools` 直屬 `.topbar`、不壓縮、段別鈕 `order:-1` 最前、無段別則 `hidden` |
| 影印版 ZIP 裡多出舊命名檔案 | 分冊變動後目錄殘留孤兒檔，`make_bundles.py` 用 `glob` 全收 | 比對 `影印版_index.json` 的 `base` 與四個目錄檔名，移掉不在 index 的檔再重打包（全量重建已自動 `prune_stale`） |
| PDF 罕見字「開天窗」（文字層有字、視覺空白） | 標楷體 `DFKai-SB` 未收該字，LibreOffice 轉檔缺字形 | 勿改底本／換字；確認三套產生器共用 `EK.add_text` 的 `FONT_FALLBACK` 逐字回退（§3.1），重出 DOCX→PDF |
| Word/PDF 某段譯文吞併後續條目、左欄空白 | `segments[0].translation` 誤存整列譯文拼接 | 查定稿 `segments[].translation` 長度是否異常膨脹並修正（§5 第 15 條），重出；勿在渲染器反覆修 |
| 奇偶頁頁眉一個靠外、一個靠內 | 影印版未開 `odd_and_even_pages_header_footer` 或偶數頁頁眉未靠左 | 照 §3.1「奇偶頁頁眉對稱」修 `setup_document()`／`setup_body_section()` |
| 合編某冊末「有鈔無記」 | `CUT_ANCHORS['hebian']` 錨點非唯一，切在記文之前 | 改用唯一命中鈔文且落在完整科判起點的錨點 `四明發戒多少`（§3.1），全量重出並比對 `影印版_index.json` 冊數 |
| 合編雙欄比單欄多 1 冊 | 第 14 篇某段雙欄實測逾 `MAX_PAGES=400`，`emit_booklet()` 自動對半切 | 在該段內移動第 1 刀至真實科判／戒條分界（現為 `四明發戒多少`，前後鈔／記成對、不加上限），驗證各冊 ≤400 且與單欄同冊數（§3.1） |

**總原則：看不懂的錯誤不要猜、不要硬改。保留完整錯誤訊息與當下指令，回報交付者；資料類檔案（定稿／底本）改壞救不回，產出（docs／PDF）重跑就能再生。**

---

## 9. 暫存檔防範與定期清理（避免堆垃圾）

本專案以前曾在根目錄與 `_src/` 堆出上千支 log／截圖／備份暫存檔（配合 OneDrive 同步更慢）。現行防範規則：

**暫存只能放三個地方，不要隨手放根目錄：**

| 類型 | 放哪裡 |
|:--|:--|
| 一次性腳本、測試輸出、截圖、log | `C:\Users\lionc\AppData\Local\Temp\opencode\`（專案外） |
| 等待處理的更新 Word | `待更新WORD/`（見第 10 節，不入版控） |
| 執行中間檔（非得留在專案內才用） | 用完當次清掉；命名依 `.gitignore`  patterns（`_log_*.txt` 等本來就會被忽略，不代表可以永久留） |

**收尾固定動作**：任何一批維護結束前，跑一次清理腳本（預設只列不刪）：

```powershell
python -X utf8 _src/cleanup_workspace.py            # 先看清單
python -X utf8 _src/cleanup_workspace.py --apply    # 確認無誤才刪 AUTO 清單
```

- 腳本只刪白名單暫存（`__pycache__`、`*.pyc`、Word 鎖定檔 `~$*`、`_src/` 的 log／截圖／審閱中間 txt、`定稿/` 的 `_舊_*`／`*_before_*`／`*.bak*` 備份檔、`docs/**/*.new`、`_apply_log/` 等），且自動排除 git 追蹤檔，不會碰 `.workbuddy-ai/`、金鑰與底本（見 §0.6）。
- `_備份_*` 目錄、進行中審閱稿、底本同步備份、`_退役頁面/`（重建退役區，體積可達數 GB 的舊版成品）只會被「列出提醒」，不會自動刪——確認不再需要回滾再人工刪除（大刪前先備份到專案外、優先走回收站，見 §0.6）。注意腳本 `--apply` 用的是 `os.remove` **永久刪除**，不進回收站；要可復原請用回收站方式（`SHFileOperationW` + `FOF_ALLOWUNDO`，參考 2026-12-24 清理做法）。
- `make_offline_site.py` 每次執行都會把打包暫存搬到 `_退役頁面/offline_stage/`（約 17 MB），跑完可清；`_退役頁面/` 現不在 AUTO 白名單，要自己送回收站或確認後手動刪。
- `.gitignore` 已擋下上述 patterns，`git status` 不應出現這類檔案；若出現陌生暫存檔，先判斷來源（哪支指令產生的），跑清理腳本或移出專案，不要留置根目錄。

---

## 10. Word 回流更新流程（使用者改好的 DOCX 怎麼進定稿）

情境：使用者拿「白話對照本」Word 自己改了譯文（改錯字、潤句），把改好的 `.docx` 交回來。**Word 永遠不是權威來源**，改動必須經回覆檔套用進定稿，之後再由 `build_all.py` 重新產出 Word，兩邊才會一致。

### 10.1 修改規則（交給改 Word 的人看）

1. 只改「白話」段落的文字；**原文段落、標題、凡例、目錄都不要動**。
2. 不要增刪段落，不要把段落合併或拆開（合併／拆段會讓對位失敗，流程會停下回報）。
3. 檔案名稱不要改（腳本靠檔名判斷書別；改名了就另外告訴 Agent 用 `--book` 指定）。
4. 只適用單書版 DOCX（單欄或雙欄皆可）；**合編版與行事鈔資持記合排版不支援**，資持記／合編修改請走審閱 txt 流程（第 2 節）。

### 10.2 操作步驟（維護者／Agent 照序執行）

```powershell
# 1) 把改好的 docx 放進 待更新WORD/（先備份原件到專案外）

# 2) 轉回覆檔＋差異報告（只讀取，不寫定稿）
python -X utf8 _src/docx_to_reply.py 待更新WORD\<改好的檔名>.docx --book <書代號>

# 3) 人工看差異報告（同目錄 *_差異報告.md）：變更是否合理、警告是否為正常省略段

# 4) 用標準工具先 dry-run，errors=0 且 warnings 已確認，才正式套用
python -X utf8 _src/apply_reply_all.py --reply 待更新WORD\<檔名>_回覆.txt --book <書代號>
python -X utf8 _src/apply_reply_all.py --reply 待更新WORD\<檔名>_回覆.txt --book <書代號> --apply

# 5) 重建網站與 Word/PDF，跑驗收
python -X utf8 _src/build_all.py
python -X utf8 _src/canonical_guard.py
python -X utf8 _src/validate_site.py

# 6) 收尾清理（第 9 節）
python -X utf8 _src/cleanup_workspace.py
python -X utf8 _src/cleanup_workspace.py --apply
```

- `--book` 對照（七書統一口徑）：`xingshichao|zhichi|jieshu|yeshu|nicao|yichao|beilan`（§2 審閱流程另有 `hebian`＝行事鈔＋資持記，Word 回流不支援）。不給 `--book` 時腳本依檔名推斷；合編檔名會被拒絕（exit 2），看到拒絕訊息不要硬改檔名繞過，改走審閱 txt 流程。
- 腳本特性：依定稿順序循序對位原文，白話有改才列入回覆；戒疏律文段政策為不翻譯，docx 裡就算有譯文也會略過（報告會註明筆數）；警告過多（>20）時不要套用，先看報告。
- 常見停手情況：警告出現「對位失敗」＝多半改到了原文欄或增刪／合併段落——退回請改 Word 的人照 §10.1 重改，不要自己猜哪段對哪段。
- 套用後 Word 會被 `build_all.py` 重新產出覆蓋，原本的手改檔完成使命即可；原件備份到專案外後，從 `待更新WORD/` 清除。
- **第十九輪（2026-12-26，影印版版面實測與分冊收斂）**：以三大部第 001 冊逐一實測確定新版面並根源寫入 `export_photocopy_books.py`：① 邊距 C（上下 0.8／內 1.5／外 0.8／頁眉頁腳 0.30cm，內文 18.7×28.1cm，`COL_TOTAL_CM` 由邊距推導、`emit_full` 改用變數）；② 白話 12→13pt（原文仍 13pt、固定行距 15pt）；③ 表格 `<w:tblCellMar>` 左右 28 twips＋移除右欄 0.1cm 縮排，中央欄線兩側空白 0.86→0.26cm、行事鈔第 001 冊再省 4 頁；④ `COL_RATIO` 依第 001 冊逐整數實測最少頁定案：合編 31:69、戒疏 38:62、業疏 38:62（加測 28/29、34/35、36/37 無更低）；⑤ 分冊收斂：戒疏移除拆第 1 篇錨點、改 `glue=('卷首','第1篇')`（雙欄 399 頁完整不拆、仍 3 冊；單欄因卷首較長仍需拆為 4 冊），業疏新增語意錨點「大門第五、明通塞者」雙欄收斂為 2 冊（386／345 頁），`CAP_PAGES` 對齊 `MAX_PAGES=400`；⑥ `qa_photocopy.py` 裝訂邊判據改中位數比較，避免縮排／全寬圖表列誤報。全線重出：`canonical_guard` 七書 0 錯、`validate_site` errors 0、影印版 QA 26 冊最多 399 頁 ALL OK、全量 QA `ALL OK`（DOCX／PDF 54、ZIP 14、manifest 123 檔相符）。
- **第二十輪（2026-12-27，頁眉頁腳距 0.5cm／白話同色／封面版本行與目錄放大）**：`export_photocopy_books.py` 四項調整：① `HDR_FTR_CM` 由 0.30→**0.5cm**（頁眉距上紙邊、頁腳頁碼距下紙邊；上下內文邊距 `MARGIN_TB_CM` 維持 0.8cm）；② `TR_INK = INK`，白話不再比原文淡；③ `add_cover` 恢復 `EK.version_line(two, BODY_PT, TR_PT, mono=True)` 印建置時間與定稿 commit；④ 本冊目錄改 `half=True` 左右均分、字級 14pt（尼鈔 15pt）。⑤ 上下邊距分設 `MARGIN_T_CM=0.8`／`MARGIN_B_CM=0.5`，並在 `setup_document()` 明設 `Header` 8pt／`Footer` 9pt 樣式，根治 LibreOffice 計算 `STYLEREF`／`PAGE` 域時繼承 Normal 13pt 把內文上下頂高的問題；戒疏「卷首＋第1篇」由 404 頁回到 397 頁，`glue` 恢復生效、雙欄戒疏回到 3 冊。全量重出 26 冊最多 399 頁，影印版 QA ALL OK；下游打包／下載頁／離線包／manifest／全量 QA 同步更新。另 `yf30_sync_release_assets.py::req()` 增暫時性網路中斷指數退避重試。
- **第二十一輪（2026-12-27，影印版封面與內文拆成兩個檔案）**：`export_photocopy_books.py` 拆出 `build_cover_docx()`（單頁封面＋本冊目錄，`<base>_封面.docx/.pdf`）與 `build_body_docx()`（直接以 `s0` 為正文節、第 1 頁即印刷頁 1，無封面／空白分節，`<base>.docx/.pdf`）；`emit_booklet()` 先產內文 PDF 取書籤頁碼（`offset=0`）回填封面目錄，內文不須重產；`prune_stale` 同時保留 `base` 與 `cover_base`；`影印版_index.json` 增 `cover_base`／`cover_pages`。同步改 `qa_photocopy.py`（封面單頁／目錄頁碼＋內文頁數／裝訂邊／標籤數分別驗證）、`export_combined_books.py`（分別讀封面與內文 PDF，並修正封面字級為 13/13pt）、`build_download_page.py` 說明。全量重出 26 冊（52 份 DOCX＋52 份 PDF），內文最多 397 頁，影印版 QA、合訂本、打包／下載頁／離線包／full QA 皆 ALL OK。
