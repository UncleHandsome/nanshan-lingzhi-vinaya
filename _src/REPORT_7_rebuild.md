# 第 7 項：`_src/rebuild_after_edit.py` 強化報告

- 日期：2026-12-01
- 基準 commit：`643ac98`（上一版 rebuild_after_edit.py，已測 yeshu／hebian 通過）
- 環境：Windows、Python 3.14.10、`python -X utf8`
- 檔案：只改 `_src/rebuild_after_edit.py`（22,805 B，LF、UTF-8 無 BOM）；另新增本報告
- 紀律：未改 `docs/`、`定稿/`、其他 generator、其他 agent 檔案；未 `git add`／`commit`／`push`；未實際重建網站

---

## 0. 一句話

保留既有「備份 → 重建 → validate → pair 數比對 → 失敗回滾」流程與指令順序，新增：
`--check` 逐書明細、`--dry-run` 只印計畫、`--book all` 跳過 UNSAFE 並彙總、
成功後 `git status --short -- docs/<page>`（只讀）列出更新檔、
回滾後重跑 validate 並記錄「已恢復到原狀態」、失敗保留備份並回傳非 0。

---

## 1. 沿用的既有流程（指令順序未改）

`rebuild_yeshu()` 與 `rebuild_hebian()` 的內容與 commit `643ac98` 相同，只做週邊強化。

| 定稿書 | 重建頁 | 步驟（順序固定） |
|:--|:--|:--|
| `xingshichao`／`zhichi`／`hebian` | `docs/hebian` | `site_hebian2.py` → `site_hebian_chapters.py` → `build_search_index.py --only hebian` |
| `yeshu` | `docs/yeshu` | 清空 `docs/yeshu/` → `render_canonical_cb.py --book yeshu --apply` → `nav_set_vols('yeshu', …)` → `split_by_section.py yeshu` → `site_chapters.py --book yeshu` → `build_search_index.py --only yeshu` |
| `jieshu`／`nicao`／`yichao` | — | UNSAFE：不自動重建（`--check` 判 UNSUPPORTED、`--book all` 跳過） |

---

## 2. 新增／強化功能

### 2.1 `--check`（只讀）

逐書輸出明細，不寫任何檔案：

- 定稿來源：每一來源檔的 mtime（hebian 會列 xingshichao、zhichi、pairs index 三檔）
- 來源最新 mtime 與檔名、`docs/<page>` 最新 html 的 mtime 與檔名
- 差距秒數（docs - 定稿）與 1 秒容忍
- 判定：
  - `STALE`：定稿比 docs 新（附單書重建指令）
  - `OK`：docs 不舊於定稿
  - `UNSUPPORTED`：`jieshu`／`nicao`／`yichao` 一律標 `[UNSAFE]`（仍顯示 mtime 與新舊，若過期會加註「需人工重建」）
  - 另設 `NO-SOURCE`／`NO-DOCS`：來源檔或 docs html 缺失時使用
- 最後輸出彙總：`STALE n、OK n、UNSUPPORTED n、NO-SOURCE n、NO-DOCS n`
- `--check` 固定回傳 rc=0（純報告；自動化請自行 grep `STALE`）

### 2.2 `--dry-run`（只印計畫，不寫任何檔案）

- 不執行任何 subprocess、不建立備份、不跑 validate、不跑 git status
- 每書印出：來源 mtime／新舊判定、目前 `pairs`、備份位置 pattern 與備份內容、
  固定步驟（含實際 `python -X utf8 …` 指令）、驗證計畫、回滾計畫
- 最後印 `DRY-RUN 彙總`（將重建幾本、跳過幾本與原因）
- 不建立 `_備份_rebuild_*` 目錄、不建立 `.tmp`

### 2.3 `--book all`

- 自動跳過 UNSAFE 書（記為 SKIP 並寫原因）
- 彙總「成功／跳過／失敗」與每書一行結果
- **同頁去重**：`xingshichao`／`zhichi`／`hebian` 共用 `docs/hebian`，同一次執行只重建一次
  （舊版 `--book all` 會把 hebian 連建 3 次）；其餘同頁書記為 SKIP 並註明由哪一本代表

### 2.4 成功後列出更新的檔案（只讀）

重建成功、validate 與 pair 數都通過後，執行並印出：

```text
git status --short -- docs/<page>
```

- 無變更時明確顯示「無變更：重建結果與 git 追蹤內容一致」
- 另以同一 git status 指令補充列出 `docs/nav.json`、`docs/search/<page>.js`、`docs/search/manifest.js`
- git 不可用時只印「略過」，不影響重建結果

### 2.5 失敗回滾 + 回滾後再 validate

任何步驟失敗（指令 rc≠0、validate 失敗、pair 數異常）：

1. 還原備份（`docs/<page>/`、`docs/nav.json`、`docs/search/<page>.js`、`docs/search/manifest.js`）
2. **重跑 `validate_site.py`**：
   - 通過 → 印 `✅ 已恢復到原狀態：validate rc=0 pages=… pairs=… search=… errors=0`
   - 再跑一次 `git status --short -- docs/<page>` 確認回滾後狀態
   - 仍未通過 → 印警告、標明需人工處理
3. **保留備份**並印出備份路徑
4. **回傳非 0（rc=1）**

成功時預設刪除備份；`--keep-backup` 可保留。失敗時一律保留備份（即使 rollback 成功）。

### 2.6 來源缺失先在重建前擋下

開工前檢查該書所有定稿來源是否存在；缺失時直接 rc=1，不進重建、不建備份
（尚未寫入任何東西，無需回滾）。

### 2.7 既有參數

- `--allow-count-change`：pair 數變動時預設回滾；確認屬預期後加此參數放行（訊息不變）
- `--keep-backup`：成功後保留備份

---

## 3. 用法

```powershell
# 只檢查（只讀）
python -X utf8 _src/rebuild_after_edit.py --check
python -X utf8 _src/rebuild_after_edit.py --check --book yeshu

# 只印計畫（不寫檔）
python -X utf8 _src/rebuild_after_edit.py --dry-run --book yeshu
python -X utf8 _src/rebuild_after_edit.py --dry-run --book hebian
python -X utf8 _src/rebuild_after_edit.py --book all --dry-run

# 實際重建（本任務未執行）
python -X utf8 _src/rebuild_after_edit.py --book yeshu
python -X utf8 _src/rebuild_after_edit.py --book hebian
python -X utf8 _src/rebuild_after_edit.py --book xingshichao   # 改行事鈔定稿 → 重建合編
python -X utf8 _src/rebuild_after_edit.py --book zhichi        # 改資持記定稿 → 重建合編
python -X utf8 _src/rebuild_after_edit.py --book all
python -X utf8 _src/rebuild_after_edit.py --book yeshu --allow-count-change
python -X utf8 _src/rebuild_after_edit.py --book yeshu --keep-backup
```

---

## 4. 測試結果（2026-12-01 07:55–07:57，全部只讀／dry-run）

| # | 指令 | rc | 重點結果 |
|:--|:--|:--|:--|
| 1 | `python -X utf8 _src/rebuild_after_edit.py --check` | 0 | 7 書明細；`STALE 0、OK 4、UNSUPPORTED 3、NO-SOURCE 0、NO-DOCS 0`；UNSAFE：jieshu、nicao、yichao；xingshichao/zhichi/hebian 皆 OK（docs 07:50:49 晚於定稿 07:42:30） |
| 2 | `… --dry-run --book yeshu` | 0 | 步驟 1–6 全列；目前 `docs/yeshu pairs=5271`；備份 pattern `_備份_rebuild_yeshu_<YYYYmmdd_HHMMSS>`；未寫檔 |
| 3 | `… --dry-run --book hebian` | 0 | 步驟 1–3 全列；目前 `docs/hebian pairs=7364`；備份 pattern `_備份_rebuild_hebian_<YYYYmmdd_HHMMSS>`；未寫檔 |
| 4 | `… --book all --dry-run` | 0 | 將重建 2 本（`xingshichao`→hebian、`yeshu`）；將跳過 5 本（`zhichi`／`hebian` 同頁去重、`jieshu`／`nicao`／`yichao` UNSAFE）；未寫檔 |

附加驗證（仍為只讀／臨時目錄）：

| 項目 | 結果 |
|:--|:--|
| 真實模式 UNSAFE 路徑：`… --book jieshu` | rc=0；`SKIP jieshu：UNSAFE…`；`成功 0、跳過 1、失敗 0`；未寫檔 |
| 回滾機制 sandbox（`%TEMP%` 假 repo，測後刪除） | 備份 → 模擬重建改檔（新增頁、改頁、改 nav、改 search）→ `rollback()`：還原成功、重跑 validate 一次、印「已恢復到原狀態」→ 斷言檔案／nav／search 全數還原 → PASS |

### 驗收證據（測試後檢查）

- `git status --short -- docs`：**0 筆變更**（無任何 docs 變更）
- `定稿/對位結果_20261125/hebian_chapters.json`、`定稿/xingshichao.jsonl`、`定稿/zhichi.jsonl`、`定稿/yeshu.jsonl`：git status 無變更
- repo 根目錄未新增 `_備份_rebuild_*` 目錄
- `_src/__pycache__` 未新增 `rebuild_after_edit*`（sandbox 測試已設 `PYTHONDONTWRITEBYTECODE=1`）
- 本次改動僅 `M _src/rebuild_after_edit.py`（＋本報告），未 stage、未 commit、未 push

---

## 5. 已知限制／注意事項

1. **pair 數變動需 `--allow-count-change`**：改定稿若造成 pair 數變化（正常切分／合併），
   預設會回滾並印出 `重建前 → 重建後` 數字；確認屬預期後加 `--allow-count-change` 重跑。
   `validate_site.py` 仍是全站檢查，任何一書壞了都會擋下（既有行為）。
2. **UNSAFE 書只能人工**：`jieshu`／`nicao`／`yichao` 有人工切分頁，腳本只報告（`--check` 標
   UNSUPPORTED）或跳過（`--book all`），不會自動重建；需人工重建並確認。
3. **判定依賴 mtime（容忍 1 秒）**：`--check` 只比對「定稿來源」與 `docs/<page>/*.html`，
   OneDrive 同步／複製／checkout 可能改 mtime，可能出現假 STALE 或假 OK。
   另：yeshu 重建會讀 `TXT/03_…`、hebian 會讀 `TXT/01_…`，**只改 TXT 原文而沒改定稿時
   `--check` 仍顯示 OK**，需手動重建。要做精確判定得改內容 hash（本版未做，避免每次讀大檔）。
4. **hebian 的重建會寫生成 manifest**：`site_hebian_chapters.py` 會更新
   `定稿/對位結果_20261125/hebian_chapters.json`（由章節頁反推的生成檔）。
   回滾只還原 `docs/<page>`、`nav.json`、search 索引，**不含此 manifest**；
   正常路徑優先讀 `定稿/zhichi.jsonl`，下次成功重建會重寫，風險低，但嚴格「原狀態」會有此一例外。
5. **`docs/xingshichao`／`docs/zhichi` 的保護**：`site_hebian_chapters.py` 會刪除這兩個單書目錄；
   目前兩目錄不存在（§6.3 確認已移除），備份只涵蓋目標頁。若日後有人先重建出這兩目錄，
   跑 hebian 重建時它們會被刪除且回滾不含它們。
6. **回滾流程未對真實 docs 觸發**：本任務禁止實際重建，故失敗／回滾路徑只用臨時目錄 sandbox
   驗證（還原＋重跑 validate）；成功路徑沿用原本已驗證的 yeshu／hebian 流程。
7. **`--book all` 同頁去重是行為調整**：舊版會依序把 `docs/hebian` 重建 3 次
   （xingshichao、zhichi、hebian），新版同一次執行只建一次；單書指定不受影響。
8. **`--check` rc 固定 0**：純報告；若要 CI 化，可 grep `STALE` 或另加參數（未做，維持簡單）。
9. **備份位置**：`_備份_rebuild_<page>_<YYYYmmdd_HHMMSS>/`（repo 根目錄）。成功預設刪除；
   失敗保留並在訊息與彙總印出路徑；`--keep-backup` 讓成功也保留。
10. **dry-run 的備份路徑是 pattern**：顯示 `_備份_rebuild_<page>_<YYYYmmdd_HHMMSS>`，
    實際時戳在執行當下才產生，dry-run 不建立目錄。

---

## 6. 檔案清單

| 檔案 | 變更 |
|:--|:--|
| `_src/rebuild_after_edit.py` | 強化（+361／-47 行）；既有重建函式與指令順序不變 |
| `_src/REPORT_7_rebuild.md` | 本報告 |

未執行 `git add`／`git commit`／`git push`；未實際重建網站。
