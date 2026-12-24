# 專案結構（GitHub，2026-12-24 版）

本文件只列版控內容；原文材料目錄（`TXT/`、`TXT_句讀校定/` 等）與 `打包下載_ZIP/` 不入版控，交接以整個工作資料夾為準。維護原則與流程見 `AGENTS.md` 與 `_src/審閱翻譯流程手冊_20261220.md`。

## 根目錄（追蹤，共 578 檔）

| 路徑 | 檔案數 | 作用 |
|:--|:--:|:--|
| `定稿/` | 126 | **唯一資料來源**：七書 `.jsonl`（`xingshichao`、`zhichi`、`jieshu`、`yeshu`、`nicao`、`yichao`、`beilan`）及對位索引 `對位結果_20261125/` |
| `_src/` | 139（51 支 py＋73 支 md＋資產） | 現行管線程式、手冊與歷史報告 |
| `docs/` | 140 | 網站：`hebian/`（合編 35 章）、`jieshu/`（13）、`yeshu/`（13）、`nicao/`（32）、`yichao/`（18）、`beilan/`（7）、`search/` 與首頁／下載／搜尋／提示詞等 5 頁 |
| `白話對照本/` | 166 | WORD/PDF 成品：`標楷_單欄_DOCX/`、`標楷_單欄_PDF/`、`標楷_雙欄_DOCX/`、`標楷_雙欄_PDF/`（各 27 檔）、`影印版_單欄_DOCX/`、`影印版_單欄_PDF/`、`影印版_雙欄_DOCX/`、`影印版_雙欄_PDF/`（各 13 檔）、`影印版_合訂/`（4 檔）、`影印版_index.json`、`說明.md` |
| `README.md`、`README_專案結構.md`、`AGENTS.md`、`交接文件_從GitHub註冊到Fork完整指南.md`、`LICENSE`、`.gitignore`、`requirements.txt` | 各 1 | 說明、手冊、授權、忽略規則、Python 套件需求 |

## 核心程式（`_src/`）

| 類別 | 程式 |
|:--|:--|
| 總入口 | `build_all.py`（守門→資源同步→網站→一般版 Word/PDF→影印版→打包→離線版→下載頁→QA→可選 Release） |
| 審閱稿產出 | `mk_gepian_txt.py`、`render_prompt_page.py` |
| 回覆套用 | `apply_reply_all.py`、`apply_gepian_reply.py`、`sync_dinggao_raw.py`、`trim_gepian_txt.py`、`docx_to_reply.py` |
| 網站 | `render_canonical_cb.py`、`build_pian_volume_map.py`、`site_hebian2.py`、`yf22_rebuild_20261219.py`、`site_hebian_chapters.py`、`site_chapters.py`、`split_by_section.py`、`rebuild_after_edit.py`、`build_search_index.py`、`build_nav_data.py`、`validate_site.py`、`site_assets.py` |
| 匯出／下載 | `export_kaiti_books.py`（六書＋備覽）、`export_hebian_books.py`（合編）、`export_photocopy_books.py`（黑白影印版）、`export_combined_books.py`（影印版合訂）、`export_hebian_chapter_txt.py`、`make_bundles.py`、`make_offline_site.py`、`make_single_file_site.py`、`make_release.py`、`yf30_sync_release_assets.py`、`build_download_page.py`、`compress_pdfs.py` |
| 檢查／QA | `canonical_guard.py`、`check_final_merge.py`、`qa_photocopy.py`、`qa_all_outputs.py`、`book_consistency.py`、`recheck_scan.py`、`canon_titles.py`、`note_render.py`、`structural_rows.py`、`local_corpus.py`、`cleanup_workspace.py` |
| 資產／文件 | `nav.js`、`search.js`、`ui.js`、`site.css`、`pua_map*.json`、`seg_split_overrides.tsv`、`hb_align.json`、`回覆套用標準流程_20261211.md`、`審閱翻譯流程手冊_20261220.md`、`翻譯流程_20261223.md`、`REPORT_*.md` |

## 資料流

```text
定稿/*.jsonl（唯一來源）
  ├─→ render_canonical_cb.py / site_hebian2.py / yf22 / 章節頁 → docs/<book>/
  ├─→ export_kaiti_books.py / export_hebian_books.py → 白話對照本/（一般版 WORD/PDF）
  ├─→ export_photocopy_books.py → 白話對照本/影印版_*（黑白影印版）
  └─→ make_bundles.py → ZIP → yf30_sync_release_assets.py → GitHub Release
                          → build_download_page.py → docs/download.html
```

完整入口為 `_src/build_all.py`（守門→網站→一般版→影印版→打包→離線版→QA）。

## 目前狀態（2026-12-24）

- 全站驗收：118 頁（html 共 123）、27,768 組對照、errors 0、資源 v93；定稿守門七書 0 錯。
- 影印版：26 冊（單欄 13＋雙欄 13），最多 398 頁。
- 最新 Release：`books-20261220-67cda1b`（manifest 123 個 assets）。
