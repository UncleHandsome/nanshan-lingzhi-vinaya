# 專案結構（GitHub，2026-12-20 交接清理版）

本文件只列版控內容；原文材料目錄（`TXT/`、`TXT_句讀校定/` 等）不入版控，交接以整個工作資料夾為準。維護原則與流程見 `AGENTS.md` 與 `_src/審閱翻譯流程手冊_20261220.md`。

## 根目錄（追蹤）

| 路徑 | 檔案數 | 作用 |
|:--|:--:|:--|
| `定稿/` | 125 | **唯一資料來源**：六書 `.jsonl`（`xingshichao`、`zhichi`、`jieshu`、`yeshu`、`nicao`、`yichao`）及對位索引 `對位結果_20261125/` |
| `_src/` | 45 支 py＋資產 | 現行管線程式（含 `docx_to_reply.py`、`cleanup_workspace.py`、`hb_align.json`） |
| `docs/` | 136 | 網站：`hebian/`（合編 35 章）、`jieshu/`、`yeshu/`、`nicao/`、`yichao/`、`search/` |
| `白話對照本/` | 129 | WORD/PDF 成品：`標楷_單欄_DOCX/`、`標楷_單欄_PDF/`、`標楷_雙欄_DOCX/`、`標楷_雙欄_PDF/`（各 32 檔）＋`說明.md` |
| `README.md`、`README_專案結構.md`、`AGENTS.md`、`LICENSE`、`.gitignore` | 各 1 | 說明、手冊、授權、忽略規則 |

## 核心程式（`_src/`）

| 類別 | 程式 |
|:--|:--|
| 審閱稿產出 | `mk_gepian_txt.py` |
| 回覆套用 | `apply_reply_all.py`、`apply_gepian_reply.py`、`sync_dinggao_raw.py`、`trim_gepian_txt.py` |
| 網站 | `rebuild_after_edit.py`、`validate_site.py`、`site_hebian.py`、`site_hebian2.py`、`site_hebian_chapters.py`、`site_chapters.py`、`build_search_index.py`、`site_assets.py` |
| 匯出／下載 | `export_kaiti_books.py`、`export_hebian_books.py`、`export_hebian_chapter_txt.py`、`make_bundles.py`、`make_release.py`、`build_download_page.py`、`compress_pdfs.py` |
| 審核輔助 | `book_consistency.py`、`check_final_merge.py`、`recheck_scan.py`、`canon_titles.py`、`note_render.py`、`structural_rows.py`、`local_corpus.py` |
| 資產／文件 | `nav.js`、`search.js`、`ui.js`、`site.css`、`pua_map*.json`、`seg_split_overrides.tsv`、`hb_align.json`、`回覆套用標準流程_20261211.md`、`審閱翻譯流程手冊_20261220.md` |

## 資料流

```text
定稿/*.jsonl（唯一來源）
  ├─→ rebuild_after_edit.py → docs/<book>/
  ├─→ export_kaiti_books.py / export_hebian_books.py → 白話對照本/（WORD/PDF）
  └─→ make_bundles.py → ZIP → make_release.py → GitHub Release
                          → build_download_page.py → docs/download.html
```

完整入口為 `_src/build_all.py`（守門→網站→Word/PDF→打包→離線版→QA）。

## 目前狀態（2026-12-20）

- 全站驗收：111 頁、24,917 組對照、errors 0；定稿守門六書 0 錯。
- 最新 Release：`books-20261217-03e21ea`。
