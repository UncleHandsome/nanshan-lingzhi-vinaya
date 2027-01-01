# 交接文件：Agent 接手操作手冊

> **給使用者**：把這份文件全文貼給你的 AI Agent 即可，你不需要自己讀或照做。Agent 會自行處理，並用白話向你回報進度；只有涉及帳號登入、驗證碼、Token 原文或管理員權限安裝時，Agent 才會請你本人配合。
>
> **給 Agent**：這份文件是寫給你的操作指令，不是給使用者的教學。請自行消化、檢查環境、執行並回報；**不要叫使用者自己看文件照做**。需要使用者本人操作時，請用白話一步一步引導他，做完你再接手。開始前先讀專案根目錄 `AGENTS.md` 第 0、1、2 節；本文件與 `AGENTS.md` 衝突時，以 `AGENTS.md` 為準。

專案原倉庫：`UncleHandsome/nanshan-lingzhi-vinaya`（分支 `main`）。
權威資料是 `定稿/*.jsonl` 與底本 `TXT_句讀校定/*.txt`；`docs/`、`白話對照本/` 都是可由 `_src/build_all.py` 重建的產出，壞了重跑即可，不要手改。

---

## 0. 你（Agent）的規矩

1. **絕對不要動 `.workbuddy-ai/`**：不要刪、不要改、不要讀取後外傳（那是其他工具的資料，與本專案無關）。clone 後若不存在，**不要自行建立**；若使用者另行放置，一律不碰。
2. 不要手改 `docs/**/*.html`、不要手改 `定稿/*.jsonl` 格式（只能透過 `AGENTS.md` 第 2 節的標準工具寫回）。
3. 不要 `git add -A`；只 stage 本次真正改的檔案。不要提交金鑰／Token（`.gh_token` 等）、不要提交原文材料目錄（`.gitignore` 已擋，仍要用 `git status` 確認）。
4. 任何檢查報錯（errors > 0）就停手，保留完整錯誤訊息回報使用者，不要自行改資料硬湊通過。
5. **回報方式**：每個階段做完都用白話向使用者說「完成了什麼、結果如何、下一步需要他做什麼（若無就說沒有）」，不要只丟原始 log；但錯誤訊息要原文附上，不可簡寫成「有問題」。
6. 專案原本放在 OneDrive，大量檔案刪除／同步可能很慢且會同步到所有裝置。建議把 Fork clone 到**本機非 OneDrive 路徑**（例如 `C:\dev\nanshan-lingzhi-vinaya`）；若一定要放 OneDrive，先對資料夾右鍵選「永遠保留在本裝置上」。

---

## A. 開工前確認（由你檢查，缺了再告訴使用者）

Fork 只能複製**已 push 到 GitHub 的已提交內容**，且原文材料被 `.gitignore` 排除、不在任何 Fork／clone 裡。動手前先確認：

- [ ] **A-1 交付者已推送最新狀態**：交付者已選擇性 commit 並 push 到 `origin/main`（交接基準＝推送後的最新 commit，以 `git log` 為準；Release tag `books-20261220-67cda1b`，manifest 123 檔）。若使用者說還有未推送修改，先停下請他跟交付者確認。
- [ ] **A-2 原文材料 7 個目錄已取得**（U 盤／雲端連結），解壓後放專案**根目錄**、名稱一字不差：
  - `TXT/`（CBETA 原始純文字：5 個大檔＋`資持記/` 17 檔）
  - `TXT_句讀校定/`（底本 7 書：`jieshu.txt`、`yeshu.txt`、`xingshichao.txt`、`zhichi.txt`、`nicao.txt`、`yichao.txt`、`beilan.txt`，raw 座標來源，**最重要**）
  - `TXT_分卷/`、`TXT_分卷_標點/`、`TXT_句讀/`、`原文/`、`_母本/`
- [ ] **A-3 金鑰不移交**：`.gh_token`、`.cbeta_key` 等留在原維護者機器，由接手端自己產生（見 B-3）；不要跟交付者要金鑰、不要打包進交接資料。

以上任一未完成：直接告訴使用者「還缺哪一項、要跟交付者要什麼」，不要硬做。

---

## B. 只有使用者本人能做的事（你引導，不要丟文件給他）

以下涉及帳號、密碼、2FA、Token 原文或系統管理員權限。**若你有瀏覽器／終端操作能力，能代做的（開頁面、檢查是否已安裝、跑指令）就由你代做；遇到登入、驗證碼、Token 顯示頁才請使用者接手**，並只給他當下需要的最少步驟。

### B-1 GitHub 帳號與 Fork
- 使用者還沒有 GitHub 帳號：請他到 <https://github.com> → Sign up 註冊（免費方案即可，完成 Email 驗證，建議開 2FA）。
- 把原倉庫 <https://github.com/UncleHandsome/nanshan-lingzhi-vinaya> Fork 到使用者帳號下：只複製 `main` 即可，名稱保持 `nanshan-lingzhi-vinaya`。完成後網址是 `https://github.com/<使用者帳號>/nanshan-lingzhi-vinaya`。
- 若看不到原倉庫或沒有 Fork 按鈕：原倉庫可能是私人，請使用者請交付者加為 collaborator；**不要另建空倉庫假裝 Fork**。

### B-2 本機軟體（你先自己檢查，缺了再引導安裝）
執行 `git --version`、`python --version`、`pip install -r requirements.txt`，並確認 LibreOffice（`soffice`）可用。需要：
- **Git for Windows**：<https://git-scm.com/download/win>，預設安裝即可。
- **Python 3.14**：<https://www.python.org/downloads/>，安裝時**務必勾「Add python.exe to PATH」**。網站／守門腳本只用標準函式庫；Word/PDF 產出、QA 與 Word 回流需要 `python-docx`、`pypdf`、`PyMuPDF`（`requirements.txt`）。本機若同時有 Python 3.13 且缺套件，可設環境變數 `PY314` 指向 3.14 的 `python.exe` 供 `build_all.py` 使用。
- **LibreOffice**：<https://www.libreoffice.org/download/>，`build_all.py` 的 PDF 轉檔需要；沒裝會在那一步失敗，不是資料壞掉。
- 你能代裝就代裝；需要管理員權限或 GUI 安裝時，請使用者操作後告訴你結果。

### B-3 GitHub Token（push／Release 用；不 push 可先略）
- 請使用者到 GitHub → 頭像 → Settings → Developer settings → Personal access tokens → **Fine-grained token**：
  Repository access 選「Only select repositories」→ 勾他的 Fork；Permissions 給 **Contents: Read and write**（push 與 Release 上傳用）、Metadata: Read-only。
- Token 只顯示一次，請使用者存進密碼管理器，**不要貼到聊天室給你看原文**。由使用者在本機設環境變數（PowerShell：`$env:GH_TOKEN = '<Token>'`）或放成本機 `.gh_token`（已在 `.gitignore`，絕不提交），你執行 push／Release 時讀取，回報中不要印出 Token。

---

## C. 你接手後要執行的步驟

> 每完成一步，先用一兩句白話告訴使用者進度，再進行下一步；不要全部做完才回報。

### 第 1 步：Clone Fork 並接上原倉庫

先向使用者確認他的 GitHub 帳號（若已給 Fork 網址就從中取用），然後：

```powershell
git clone https://github.com/<使用者帳號>/nanshan-lingzhi-vinaya.git C:\dev\nanshan-lingzhi-vinaya
cd C:\dev\nanshan-lingzhi-vinaya
git remote add upstream https://github.com/UncleHandsome/nanshan-lingzhi-vinaya.git
git fetch upstream
git status
git log --oneline -3
```

- 第一次 clone 會下載 `docs/` 與 `白話對照本/` 等產出（數百 MB），慢是正常的，等它跑完，不要中途關閉。
- 核對 A-1：`git log` 最新一筆應是交付者交接時推送的 commit；不符或使用者說還有未推送修改，停下回報。

### 第 2 步：放入原文材料（7 個目錄）

把 A-2 的打包檔解壓，將以下目錄放到專案**根目錄**（與 `docs/`、`_src/` 同層），名稱一字不差：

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

### 第 3 步：確認沒有硬編絕對路徑（已修正，只需驗證）

舊維護者寫死的本機路徑已全數改為「依腳本自身位置推導專案根目錄」，`build_all.py` 的 Word 步驟解譯器改為環境變數 `PY314` 或當前 Python；`_src/` 已收斂為 50 檔（43 支 py＋2 份手冊＋4 個靜態資源＋`hb_align.json`），分組見 `README_專案結構.md`。你只需驗證殘留為 0：

```powershell
Select-String -Path _src\*.py -Pattern 'lionc'
```

結果應為 0 筆（無輸出）。若搜到殘留：停下回報（不要自行整批取代），把檔案與行號列入第 6 步回報。之後所有指令都在專案根目錄執行。

### 第 4 步：環境與第一次驗收（照跑，結果原樣核對）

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
- `validate_site.py` 結尾 `errors 0`（SIZE 警告可忽略）；2027-01-01 基準：`pages 120 (all html 125) anchors 112 pairs 27745 brbr 0 punct 0 search 27745 searchbad 0 errors 0 warns 4 v94`。
- `git status --short` 應乾淨，或僅列第 3 步若有修正的檔案；不應出現原文材料目錄、不應出現金鑰檔。

任何一項不符（缺檔、列數不同、errors > 0）：停手，把完整輸出貼給使用者，不要自行修定稿或 `docs/`。

### 第 5 步（選配但建議）：試跑重建一次

```powershell
python -X utf8 _src/build_all.py          # 只重出全部 PDF（一般版＋影印版＋合訂）＋QA
python -X utf8 _src/build_all.py --site-only # 只重建靜態網站（含義鈔科判嵌入）
python -X utf8 _src/build_all.py --site   # 另重建靜態網站與打包／離線／下載頁
```

- 預設只重出全部 PDF（約 19 分鐘），不動 `docs/`；加 `--site` 才會重新產生網站、ZIP 打包與離線版（全線約 21 分鐘）。都不要中途關視窗；中斷可能留下寫一半的損壞 DOCX，需重出並跑 QA。
- 跑完程式會自己印出「本次產出」與「接下來還可以」摘要，把它一併回報使用者。
- 若失敗在 PDF／LibreOffice 步驟：依 B-2 裝好 LibreOffice 後重跑即可；其餘步驟失敗先依 `AGENTS.md` 第 8 節對照表排查，查不到就停手回報。
- 有重建網站時，重跑後再執行 `validate_site.py` 確認 errors 0；產出差異若只是時間／排版造成且驗證通過，照第 4 步紀律選擇性回報，不要自動 commit 全部產出。

### 第 6 步：回報給使用者（先白話總結，再附固定格式）

先用 3–5 句白話告訴使用者：專案是否已就緒、驗證結果如何、目前有沒有需要他處理的事；再附上以下格式供留存：

```text
【交接設置完成回報】
- Clone 路徑：
- Fork 帳號：
- 原文材料放入情形：7 個目錄是否齊全（逐一勾）
- 硬編路徑殘留：檔案:行號（無則寫 0 處）
- canonical_guard 結果：
- validate_site 結果：
- 重建測試結果（若已跑）：
- git status 摘要：
- 未解決問題：無／（列出錯誤訊息原文，不要簡寫成「有問題」）
```

---

## D. 後續日常維護（你接手後的入口）

- 維護手冊：專案根目錄 `AGENTS.md`（原則、流程、禁區、常見錯誤對照表）；兩遍流程定義見 `_src/審閱翻譯流程手冊_20261220.md` 與 `_src/翻譯流程_20261223.md`。
- 使用者交回審閱回覆：照 `AGENTS.md` §2.2 情況 A，**先 dry-run 檢查、errors 歸零才 `--apply`**；完成後重出 PDF，並回報改了哪些列、驗證結果。
- 使用者說「重出 PDF」：`python -X utf8 _src/build_all.py`（預設只重出全部 PDF，不動網站）；要連網站一起更新加 `--site`；要發佈 Release 加 `--release`（需 `GH_TOKEN`，隱含 `--site`）。
- 只改網站不動定稿：照 `AGENTS.md` §3.2 最小流程，不要重出 Word/PDF。
- 影印版個別重建／只改網站資源：見 `AGENTS.md` §3.1、§3.2；上傳 Release 用 `yf30_sync_release_assets.py`。
- 提交修改：`git status` 先看懂，只 add 本次真改的檔案；push 前再跑 `canonical_guard.py`（有動網站再跑 `validate_site.py`）。
- 每批收尾固定跑 `python -X utf8 _src/cleanup_workspace.py`（先看白名單清單，確認再加 `--apply`）。

---

## E. 常見問題速查（給你排查用）

| 狀況 | 處理 |
|:--|:--|
| 看不到原倉庫／Fork 失敗 | 原倉庫可能私人：請使用者請交付者加為 collaborator，或請交付者公開／轉移；不要另建空倉庫 |
| clone 到一半停住很久 | 倉庫含 `docs/`＋`白話對照本/` 共數百 MB，慢屬正常；等候期間不要重複 clone |
| push 時 403／要求輸入密碼 | Token 未設定、過期或權限不足：依 B-3 請使用者重新產生並設好 `GH_TOKEN`；不要把 Token 貼給你看 |
| `canonical_guard` 說底本找不到 | 第 2 步原文材料沒放對位置，或只 clone 了 git：請使用者向交付者索取並核對 7 個目錄名稱 |
| 腳本報找不到路徑 | 指令不在專案根目錄執行，或第 3 步搜尋發現殘留硬編字串；在專案根目錄重跑，並搜尋 `lionc` 確認殘留（現行腳本應為 0 筆） |
| Fork 上執行 `--release`／Release 同步失敗 | Fork 沒有原倉庫的 Release tag `books-20261220-67cda1b`：先在使用者的 Fork 建立同名 Release／tag，或先略過 Release 同步；不影響本機重建與驗證 |
| PDF 步驟失敗 | 未裝 LibreOffice：依 B-2 安裝後重跑，不是資料損壞 |
| OneDrive 同步衝突、檔案變慢或消失 | 依第 0 節第 6 點改放本機非 OneDrive 路徑；重要目錄另存專案外備份 |

---

## F. 日常更新注意事項（你與使用者都要知道）

維護一段時間後最容易出問題的是「堆垃圾」與「改好的 Word 怎麼進資料」。規則細節見 `AGENTS.md` 第 9、10 節。

### F-1 暫存檔防範
- 暫存一律放專案外（系統暫存目錄 `%TEMP%`）或指定的 `待更新WORD/` 收件夾，**不要在專案根目錄、`_src/`、`docs/`、`定稿/` 隨手建 txt／log／截圖**。`_src/` 已於 2026-12-28 清掉所有歷史 `REPORT_*.md`、`_log_*.txt` 與退役腳本，勿再累積。
- 每批收尾固定跑 `python -X utf8 _src/cleanup_workspace.py`（先看清單）→ 確認後加 `--apply`。腳本只刪白名單暫存且排除已追蹤檔案，絕不碰 `.workbuddy-ai/`、金鑰與底本；大型清理先備份到專案外，再用 PowerShell 回收站分批送刪（`--apply` 是永久刪除）。
- `_備份_*` 等回滾備份不會自動刪，只會被列出提醒；確認不再需要後才人工刪，大刪前先備份到專案外（OneDrive 刪除會同步所有裝置）。

### F-2 使用者改好 Word 交回時
1. 請使用者把改好的單書版 DOCX（只改白話段落，不要動原文、不要增刪／合併段落、檔名不要改）放進專案根目錄的 `待更新WORD/`，並告訴你書別。
2. 你跑 `python -X utf8 _src/docx_to_reply.py 待更新WORD\<檔名>.docx --book <書代號>`，產生回覆 txt 與差異報告。
3. 先看差異報告（變更合理、警告可接受）→ 跑 `apply_reply_all.py` dry-run（errors 0）→ 沒問題才 `--apply` 寫回定稿。
4. 跑 `build_all.py` 重出全部 PDF（需要時加 `--site` 重建網站），再跑 `canonical_guard.py`（有重建網站時再跑 `validate_site.py`）驗收，最後做 F-1 清理收尾，並用白話回報改了哪些內容。
5. 合編版 DOCX 不支援此流程（腳本會拒絕），資持記／合編的修改改走審閱 txt 流程（`AGENTS.md` 第 2 節）。

---

**最後提醒（給你）**：本專案的權威資料是 `定稿/*.jsonl` 與底本 `TXT_句讀校定/`；`docs/` 與 PDF 隨時可由腳本再生。保護好前兩者，產出壞了重跑即可，不需要慌張手改；有疑慮就停手，把現況與錯誤原文回報使用者。
