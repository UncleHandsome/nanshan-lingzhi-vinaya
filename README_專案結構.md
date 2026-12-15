# 專案結構（GitHub，2026-12-15）

GitHub 追蹤 **429** 檔；本文件只列版控內容。

## 根目錄（追蹤）

| 路徑 | 檔案數 | 作用 |
|:--|:--:|:--|
| `定稿/` | 121 | **唯一資料來源**：六書 `.jsonl`（`xingshichao`、`zhichi`、`jieshu`、`yeshu`、`nicao`、`yichao`）及對位索引 `對位結果_20261125/` |
| `_src/` | 38 | 現行管線程式（30 支核心 py＋必要資產） |
| `docs/` | 136 | 網站：`hebian/`（合編 35 章）、`jieshu/`、`yeshu/`、`nicao/`、`yichao/`、`search/` |
| `白話對照本/` | 129 | WORD/PDF 成品：`標楷_單欄_DOCX/`、`標楷_單欄_PDF/`、`標楷_雙欄_DOCX/`、`標楷_雙欄_PDF/`（各 32 檔）＋`說明.md` |
| `README.md`、`README_專案結構.md`、`AGENTS.md`、`LICENSE`、`.gitignore` | 各 1 | 說明、手冊、授權、忽略規則 |

## 核心程式（`_src/`）

| 類別 | 程式 |
|:--|:--|
| 回覆套用 | `apply_reply_all.py`、`apply_gepian_reply.py`、`sync_dinggao_raw.py`、`trim_gepian_txt.py` |
| 網站 | `rebuild_after_edit.py`、`validate_site.py`、`site_hebian.py`、`site_hebian2.py`、`site_hebian_chapters.py`、`site_chapters.py`、`build_search_index.py`、`site_assets.py` |
| 匯出／下載 | `export_kaiti_books.py`、`export_hebian_books.py`、`export_hebian_chapter_txt.py`、`make_bundles.py`、`make_release.py`、`build_download_page.py`、`compress_pdfs.py` |
| 審核輔助 | `qwen_local.py`、`book_config.py`、`book_consistency.py`、`check_final_merge.py`、`recheck_scan.py`、`canon_titles.py`、`note_render.py`、`structural_rows.py`、`local_corpus.py`、`mk_ju_rebuild_materials.py` |
| 資產／文件 | `nav.js`、`search.js`、`ui.js`、`site.css`、`pua_map*.json`、`seg_split_overrides.tsv`、`回覆套用標準流程_20261211.md` |

## 資料流

```text
定稿/*.jsonl（唯一來源）
  ├─→ rebuild_after_edit.py → docs/<book>/
  ├─→ export_kaiti_books.py / export_hebian_books.py → 白話對照本/（WORD/PDF）
  └─→ make_bundles.py → ZIP → make_release.py → GitHub Release
                          → build_download_page.py → docs/download.html
```

## 目前狀態（2026-12-15）

- 全站驗收：117 頁、25,134 組對照、errors 0。
- 最新 Release：`books-20261215-df57efb`。
- 待辦：合編本文段結構重排剩 14 項，詳見 `README.md`「目前狀態」。
