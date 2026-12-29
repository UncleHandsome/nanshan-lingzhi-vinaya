# 交接文件：從註冊 GitHub 到 Fork 專案並開始維護（完整指南）

**使用者用法**：把本文件**全文**複製，貼給你的 AI Agent（ChatGPT／Claude／Copilot／本機 Agent 等）。

**Agent 用法**：請讀完整份文件再動手。本文件分三部分：

- **A. 交付者（原維護者）交接前置**：使用者不用做，但你要先檢查是否完成，沒完成就停下告訴使用者缺什麼，不要硬做。
- **B. 使用者本人步驟**：註冊 GitHub、Fork、產生 Token、安裝軟體。這些涉及帳號與密碼，**只能使用者本人做，Agent 不要代註冊、不要碰密碼／Token 原文**。
- **C. Agent 執行指令**：A、B 完成後，Agent 依序執行並回報。

專案原倉庫：`UncleHandsome/nanshan-lingzhi-vinaya`（GitHub，分支 `main`）。

---

## A. 交付者（原維護者）交接前置

Fork 只能複製**已經 push 到 GitHub 的已提交內容**。交付者若有未提交修改，Fork 拿不到，必須先處理：

1. **推送最新狀態**：交付者在原工作區選擇性 `git add` 本次批次檔案（定稿、`docs/`、`_src/`、`白話對照本/` 與文件修改，**不要 `git add -A`**），commit 並 push 到 `origin/main`。若有新增必要檔案（如 `_src/hb_align.json`），一併納入。交接基準：交付者推送的 `origin/main` 最新 commit（以 `git log` 為準），Release tag `books-20261220-67cda1b`（manifest 123 檔）。
2. **打包原文材料（不入 git）**：以下 7 個目錄被 `.gitignore` 排除，不在任何 Fork／clone 裡，必須另外打包（U 盤／雲端連結）交給接手者，解壓後放在專案根目錄、名稱不可改：
   - `TXT/`（CBETA 原始純文字：5 個大檔＋`資持記/` 17 檔）
   - `TXT_句讀校定/`（底本 7 書：六書＋`beilan.txt`，raw 座標來源，**最重要**）
   - `TXT_分卷/`、`TXT_分卷_標點/`、`TXT_句讀/`、`原文/`、`_母本/`
3. **金鑰不移交**：`.gh_token`、`.cbeta_key` 等留在原維護者機器，接手者自己產生（見 B-4）。不要把金鑰打包進交接資料。

Agent 檢查點：開始執行 C 之前，先向使用者確認 A-1（最新 commit 已 push）與 A-2（原文材料已取得）是否完成。

---

## B. 使用者本人步驟（Agent 不能代做）

### B-1 註冊 GitHub 帳號

1. 到 <https://github.com> 點「Sign up」，用常用 Email 註冊並完成驗證信。
2. 免費方案即可。設定使用者名稱（之後 Fork 與 clone 路徑會用到）。
3. 到帳號設定開啟雙重驗證（2FA），用手機 App 或驗證碼方式都可以。

### B-2 Fork 專案

1. 前往 <https://github.com/UncleHandsome/nanshan-lingzhi-vinaya>。
2. 點右上角「Fork」，建立在**你自己帳號**底下，選「Copy the main branch only」即可（命名保持原名）。
3. Fork 完成後，你的倉庫網址是：`https://github.com/<你的使用者名稱>/nanshan-lingzhi-vinaya`。
   - 若原倉庫看不到或 Fork 按鈕不存在：原倉庫可能是私人倉庫，請交付者改邀請你為協作者（Repository → Settings → Collaborators），或請交付者在 GitHub 上把你加為 collaborator；不要自己另建空倉庫假裝 Fork。

### B-3 安裝本機軟體（Windows）

1. **Git for Windows**：<https://git-scm.com/download/win>，安裝時保持預設。
2. **Python 3.14**：<https://www.python.org/downloads/>，安裝時**務必勾選「Add python.exe to PATH」**。網站／守門腳本只用標準函式庫，但 Word/PDF 產出、QA 與 Word 回流步驟需要 `python-docx`、`pypdf`、`PyMuPDF`（見 `requirements.txt`；Python 裝好後執行 `pip install -r requirements.txt`）。本機若同時有 Python 3.13 且缺套件，可設環境變數 `PY314` 指向 Python 3.14 的 `python.exe` 供 `build_all.py` 使用，或直接用 3.14 跑 `_src/` 各腳本。
3. **LibreOffice**（選配但建議）：<https://www.libreoffice.org/download/>。`build_all.py` 的 PDF 轉檔步驟需要它；沒裝會在那一步失敗，其餘步驟不受影響，可事後補裝。
4. （選配）VS Code 或其他文字編輯器，方便看文件與修改路徑設定。

### B-4 產生 GitHub Token（給 Agent 本機 push 用）

1. GitHub → 頭像 → Settings → Developer settings → Personal access tokens。
2. 選 Fine-grained token：Repository access 選「Only select repositories」→ 勾你的 Fork 倉庫；Permissions 給 **Contents: Read and write**（push 與 Release 上傳用）、Metadata: Read-only（預設）。
3. 產生後**立刻複製保存到密碼管理器**。Token 只顯示一次。
4. **不要把 Token 貼到聊天室或貼給 Agent 看原文。** 正確做法：Token 產生後，由使用者在本機 PowerShell 設成環境變數給 Agent 使用，例如（在你自己的視窗執行，值換成你的 Token）：
   powershell: `$env:GH_TOKEN = '<你的Token>'`
   之後 Agent 執行 push／Release 時讀取該環境變數即可。只需要查閱程式碼、不 push 時，可以先不設 Token。

---

## C. Agent 執行指令（A、B 完成後照序執行）

> Agent：開始前先讀專案根目錄的 `AGENTS.md`（維護者手冊）第 0、1、2 節。以下總原則與 `AGENTS.md` 衝突時，以 `AGENTS.md` 為準。

### 總原則（Agent 必讀）

1. **絕對不要動 `.workbuddy-ai/`**：不要刪、不要改、不要讀取後外傳（那是其他工具的資料，與本專案無關）。若 clone 後發現它不存在，**不要自行建立**。注意：`.workbuddy-ai` 不在 Fork 內容裡，若本機出現是使用者另行放置，一律不碰。
2. 不要手改 `docs/**/*.html`、不要手改 `定稿/*.jsonl` 格式（只能透過 `AGENTS.md` 第 2 節的標準工具寫回）。
3. 不要 `git add -A`；只 stage 本次真正改的檔案。不要提交金鑰／Token（`.gh_token` 等）、不要提交第 2 步放入的原文材料目錄（`.gitignore` 已擋，仍要用 `git status` 確認）。
4. 任何檢查報錯（errors > 0）就停手，保留完整錯誤訊息回報，不要自行改資料硬湊通過。
5. 專案原本放在 OneDrive，clone 後的大量檔案刪除／同步可能非常慢且會同步到所有裝置。建議把 Fork clone 到**本機非 OneDrive 路徑**（例如 `C:\dev\nanshan-lingzhi-vinaya`）；若一定要放 OneDrive，先對資料夾右鍵選「永遠保留在本裝置上」。

### 第 1 步：Clone 你的 Fork，並接上原倉庫

```powershell
git clone https://github.com/<你的使用者名稱>/nanshan-lingzhi-vinaya.git C:\dev\nanshan-lingzhi-vinaya
cd C:\dev\nanshan-lingzhi-vinaya
git remote add upstream https://github.com/UncleHandsome/nanshan-lingzhi-vinaya.git
git fetch upstream
git status
git log --oneline -3
```

- 路徑中的 `<你的使用者名稱>` 由使用者提供（B-2 的 Fork 帳號名）。
- 第一次 clone 會下載 `docs/` 與 `白話對照本/` 等產出（共數百 MB），慢是正常的，耐心等完，不要中途關閉。
- 確認 A-1：`git log` 最新一筆應是交付者交接時推送的 commit；若使用者或交付者說還有未推送修改，停下回報，不要繼續。

### 第 2 步：放入原文材料（底本等 7 個目錄）

向使用者取得 A-2 的打包檔，解壓後把以下目錄放到專案**根目錄**（與 `docs/`、`_src/` 同層），名稱一字不差：

```text
TXT\            （至少應看到 04_四分律比丘尼鈔.txt 等 5 個大檔＋資持記\ 子目錄 17 檔）
TXT_句讀校定\   （應有 7 書：jieshu.txt、yeshu.txt、xingshichao.txt、zhichi.txt、nicao.txt、yichao.txt、beilan.txt）
TXT_分卷\
TXT_分卷_標點\
TXT_句讀\
原文\
_母本\
```

放好後執行 `git status --short`：這些目錄應被 `.gitignore` 擋下、**不應出現在狀態清單中**。若出現，代表放錯位置或 `.gitignore` 被改，停下回報，不要 commit。

### 第 3 步：確認硬編絕對路徑（交付前已預先修正，只需驗證）

交付前已把舊維護者寫死的本機絕對路徑（`B = r'C:\Users\lionc\...'`，共 16 支腳本）全數改為「依腳本自身位置推導專案根目錄」的相對推導，換機器／換路徑不需改程式碼；`build_all.py` 的 Word 步驟解譯器也改為環境變數 `PY314` 或當前 Python。`_src/` 已清理收斂為 48 檔（41 支現行 py＋2 份手冊＋4 個靜態資源＋`hb_align.json`），分組見 `README_專案結構.md`。Agent 只需驗證殘留為 0：

```powershell
Select-String -Path _src\*.py -Pattern 'lionc'
```

結果應為 0 筆（無輸出）。若搜到殘留：停下回報（不要自行整批取代），把檔案與行號列入第 6 步回報。後續所有指令請在專案根目錄執行。

### 第 4 步：環境與第一次驗收（照抄執行，結果原樣回報）

```powershell
python --version
git --version
pip install -r requirements.txt
python -X utf8 _src/canonical_guard.py
python -X utf8 _src/validate_site.py
git status --short
```

預期結果：

- `canonical_guard.py` 顯示七書列數 4609／2799／2118／4345／808／364／2601 並寫「定稿守門通過：7 本、0 錯」。
- `validate_site.py` 結尾 `errors 0`（SIZE 警告可忽略）；2026-12-28 基準為 `pages 118 (all html 123) anchors 112 pairs 27745 brbr 0 punct 0 search 27745 searchbad 0 errors 0 warns 4 v93`。
- `git status --short` 只應是乾淨或僅列第 3 步若有修正的檔案；不應出現原文材料目錄、不應出現金鑰檔。

任何一項不符（含缺檔、列數不同、errors > 0）：停手，把完整輸出貼回報給使用者，不要自行修定稿或 `docs/`。

### 第 5 步（選配但建議）：試跑重建一次

```powershell
python -X utf8 _src/build_all.py          # 只重出全部 PDF（一般版＋影印版＋合訂）＋QA
python -X utf8 _src/build_all.py --site   # 另重建靜態網站與打包／離線／下載頁
```

- 預設只重出全部 PDF（約 19 分鐘），不動 `docs/`；加 `--site` 才會重新產生網站、ZIP 打包與離線版（全線約 21 分鐘）。都不要中途關視窗；中斷可能留下寫一半的損壞 DOCX，需重出並跑 QA。
- 若失敗在 PDF／LibreOffice 步驟：B-3 裝好 LibreOffice 後重跑即可；其餘步驟失敗先依 `AGENTS.md` 第 8 節對照表排查，查不到就停手回報。
- 有重建網站時，重跑後再次執行 `validate_site.py` 確認 errors 0；產出差異若只是時間／排版造成且驗證通過，照第 4 節紀律選擇性回報，不要自動 commit 全部產出。

### 第 6 步：回報給使用者（固定格式）

```text
【交接設置完成回報】
- Clone 路徑：
- Fork 帳號：
- 原文材料放入情形：7 個目錄是否齊全（逐一勾）
- 硬編路徑修正清單：檔案:行號（無則寫 0 處）
- canonical_guard 結果：
- validate_site 結果：
- git status 摘要：
- 未解決問題：無／（列出錯誤訊息原文，不要簡寫成「有問題」）
```

### 日常維護入口（設置完成後）

- 操作手冊：專案根目錄 `AGENTS.md`（原則、流程、禁區、常見錯誤對照表）。
- 收到審閱回覆要更新網站：照 `AGENTS.md` §2.2 情況 A，**先 dry-run 檢查、errors 歸零才 `--apply`**。
- 只想重新產 PDF：`python -X utf8 _src/build_all.py`（預設只重出全部 PDF，不動網站）；要連網站一起重建加 `--site`（見 `AGENTS.md` §2.2 情況 B；只改網頁不動定稿時用 §3.2 最小流程，不要重出 Word/PDF）。
- 影印版重建／只改網站資源的流程見 `AGENTS.md` §3.1、§3.2；打包上傳 Release 用 `yf30_sync_release_assets.py`（需 `GH_TOKEN`）。
- 提交程式／文件修改：`git status` 先看懂，只 add 本次真改的檔案，push 前再跑一次兩個驗證腳本。

---

## D. 常見問題速查

| 狀況 | 處理 |
|:--|:--|
| 看不到原倉庫／Fork 失敗 | 原倉庫可能私人：請交付者邀請你為 collaborator，或請交付者公開／轉移，不要另建空倉庫 |
| clone 到一半停住很久 | 倉庫含 `docs/`＋`白話對照本/` 共數百 MB，慢屬正常；等候期間不要重複 clone |
| push 時 403／要求輸入密碼 | Token 未設定、過期或權限不足：回 B-4 重新產生並在本機設 `GH_TOKEN`；不要把 Token 貼給 Agent |
| `canonical_guard` 說底本找不到 | 第 2 步原文材料沒放對位置或只 clone 了 git：依 A-2 向交付者索取並核對 7 目錄名稱 |
| 腳本報找不到路徑 | 指令不在專案根目錄執行，或第 3 步搜尋發現殘留硬編字串 | 在專案根目錄重跑；搜尋 `lionc` 確認殘留（現行腳本已改相對推導，正常應為 0 筆） |
| Fork 上執行 `--release`／Release 同步失敗 | Fork 沒有原倉庫的 Release tag `books-20261220-67cda1b` | 先在自己 Fork 建立同名 Release／tag，或先略過 Release 同步；不影響本機重建與驗證 |
| PDF 步驟失敗 | 未裝 LibreOffice：依 B-3 安裝後重跑，不是資料損壞 |
| OneDrive 同步衝突、檔案變慢或消失 | 第 C 節總原則第 5 點：改放本機非 OneDrive 路徑；重要目錄另存專案外備份 |

## E. 日常更新注意事項（暫存防範與 Word 回流）

維護一段時間後最容易出問題的是「堆垃圾」與「改好的 Word 怎麼進資料」。交接時已先做好工具與規則，Agent 與使用者都要遵守（細節見倉庫內 `AGENTS.md` 第 9、10 節）：

### E-1 暫存檔防範（不要留一堆垃圾）

- 暫存一律放專案外（系統暫存目錄 `%TEMP%`）或指定的 `待更新WORD/` 收件夾，**不要在專案根目錄、`_src/`、`docs/`、`定稿/` 隨手建 txt／log／截圖**。`_src/` 已於 2026-12-28 清掉所有歷史 `REPORT_*.md`、`_log_*.txt` 與 9 支退役腳本，勿再累積。
- 每批維護收尾固定跑：`python -X utf8 _src/cleanup_workspace.py`（先看清單）→ 確認後加 `--apply`。腳本只刪白名單暫存且排除已追蹤檔案，絕不碰 `.workbuddy-ai/`、金鑰與底本；大型清理先備份到專案外，再以 PowerShell 回收站分批送刪（`--apply` 是永久刪除）。
- `_備份_*` 等回滾備份不會自動刪，只會被列出提醒；確認不再需要後才人工刪，大刪前先備份到專案外（OneDrive 刪除會同步所有裝置）。

### E-2 使用者改好 Word 的更新流程

1. 使用者把改好的單書版 DOCX（只改白話段落，不要動原文、不要增刪／合併段落、檔名不要改）放進專案根目錄的 `待更新WORD/`，並告訴 Agent 書別。
2. Agent 跑 `python -X utf8 _src/docx_to_reply.py 待更新WORD\<檔名>.docx --book <書代號>`，產生回覆 txt 與差異報告。
3. Agent 先看差異報告（變更合理、警告可接受）→ 跑 `apply_reply_all.py` dry-run（errors 0）→ 沒問題才 `--apply` 寫回定稿。
4. Agent 跑 `build_all.py` 重出全部 PDF（需要時加 `--site` 重建網站），再跑 `canonical_guard.py`（有重建網站時再跑 `validate_site.py`）驗收，最後跑 E-1 的清理收尾。
5. 合編版 DOCX 不支援此流程（腳本會拒絕），資持記／合編的修改改走審閱 txt 流程（`AGENTS.md` 第 2 節）。

---

**最後提醒**：本專案的權威資料是 `定稿/*.jsonl` 與底本 `TXT_句讀校定/`；`docs/` 與 PDF 隨時可由腳本再生。維護時保護好前兩者，產出壞了重跑即可，不需要慌張手改。
