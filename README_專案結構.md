# 專案結構（2026-12-15）

根目錄保持精簡（28 項）：**版控只留現行管線**，暫存／備份／舊工作副本全數歸檔至 `_清理歸檔_20261214/`（本機保留，可還原）。

## 根目錄

| 路徑 | 作用 | 版控 |
|:--|:--|:--|
| `定稿/` | **唯一資料來源**：各書 `.jsonl`（含對位索引）；`_舊_*_before_*.jsonl` 為本機備份 | 追蹤核心檔 |
| `_src/` | 現行管線程式（見下「核心程式」） | 追蹤 30 支 py＋必要資產 |
| `docs/` | 網站輸出（生成器產物，禁止手改） | 追蹤 |
| `TXT/`、`TXT_分卷/`、`TXT_分卷_標點/`、`TXT_句讀/` | 原文底本與分卷 | 本機（忽略） |
| `TXT_句讀校定/` | 網站原文句讀校定本（`sync_dinggao_raw.py` 回寫目標） | 本機（忽略） |
| `各篇txt_合併_20261203/` | 審閱回覆工作區（`xf*` 合編、`jf` 戒疏、`fix/` 修正報告等） | 本機工作區 |
| `白話對照本/` | WORD/PDF 成品父目錄：`標楷_單欄_DOCX/`、`標楷_單欄_PDF/`、`標楷_雙欄_DOCX/`、`標楷_雙欄_PDF/`（各 32 檔） | 追蹤 |
| `打包下載_ZIP/` | `make_bundles.py` 產出的 8 個 ZIP（549 MB） | 本機產物 |
| `合編本TXT_20261214/` | 合編本逐章簡單 TXT（35 章，本機產物） | 本機產物 |
| `_母本/` | 母本序列（`mother_corpus` 讀取） | 本機 |
| `_清理歸檔_20261214/` | 暫存、log、備份、舊報告、工作副本、`材料/` 與非核心 `_src` 腳本歸檔 | 本機 |
| `三大部_ARCHIVE_20261122/` | 2026-11-22 根目錄清理歸檔 | 本機 |
| `README.md`、`AGENTS.md`、`LICENSE`、`.gitignore` | 說明、手冊、授權、忽略規則 | 追蹤 |
| `.gh_token`、`.qwen_key`、`qwk.txt` 等 | 金鑰（禁止提交） | 本機（忽略） |

## 核心程式（`_src/`，版控保留）

| 類別 | 程式 |
|:--|:--|
| 回覆套用 | `apply_reply_all.py`、`apply_gepian_reply.py`、`sync_dinggao_raw.py`、`trim_gepian_txt.py` |
| 網站 | `rebuild_after_edit.py`、`validate_site.py`、`site_hebian.py`、`site_hebian2.py`、`site_hebian_chapters.py`、`site_chapters.py`、`build_search_index.py`、`site_assets.py` |
| 匯出／下載 | `export_kaiti_books.py`、`export_hebian_books.py`、`export_hebian_chapter_txt.py`、`make_bundles.py`、`make_release.py`、`build_download_page.py`、`compress_pdfs.py` |
| 審核輔助 | `qwen_local.py`、`book_config.py`、`book_consistency.py`、`check_final_merge.py`、`recheck_scan.py`、`canon_titles.py`、`note_render.py`、`structural_rows.py`、`local_corpus.py`、`mk_ju_rebuild_materials.py` |
| 資產／文件 | `nav.js`、`search.js`、`ui.js`、`site.css`、`pua_map*.json`、`seg_split_overrides.tsv`、`回覆套用標準流程_20261211.md` |

歷次一次性腳本與報告已歸檔至 `_清理歸檔_20261214/_src_tracked_archive/`，需要時還原即可。

## 資料流

```text
定稿/*.jsonl（唯一來源）
  ├─→ rebuild_after_edit.py → docs/<book>/（合編 35 章；戒疏/業疏/尼鈔/義鈔單書）
  ├─→ export_kaiti_books.py / export_hebian_books.py → 白話對照本/（WORD/PDF）
  ├─→ export_hebian_chapter_txt.py → 合編本TXT_20261214/（本機逐章 TXT）
  └─→ make_bundles.py → 打包下載_ZIP/ → make_release.py → GitHub Release
                          → build_download_page.py → docs/download.html
```

- 定稿 `source` 為準回寫底本 `TXT_句讀校定/`（資持記無可靠底本，不同步）。
- 回覆套用只用標準工具；同一份回覆不重跑。

## 目前狀態（2026-12-15）

- 全站驗收：117 頁、25,134 組對照、errors 0。
- 最新 Release：`books-20261215-1167f6a`（下載頁已同步）。
- Git 追蹤檔：428。
- 待辦：合編本文段結構重排剩 14 項（已完成 5 項），詳見 `README.md`「目前狀態」。
