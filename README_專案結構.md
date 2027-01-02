# 專案結構（GitHub，2027-01-02 版）

本文件只列版控內容；原文材料目錄（`TXT/`、`TXT_句讀校定/` 等）與 `打包下載_ZIP/` 不入版控，交接以整個工作資料夾為準。維護原則與流程見 `AGENTS.md` 與 `_src/審閱翻譯流程手冊_20261220.md`。

## 根目錄（追蹤，共 7 檔）

| 路徑 | 檔案數 | 作用 |
|:--|:--:|:--|
| `定稿/` | 156 | **唯一資料來源**：八書 `.jsonl`（`xingshichao`、`zhichi`、`jieshu`、`yeshu`、`nicao`、`yichao`、`beilan`、`t1895`）、對位索引 `對位結果_20261125/` 與各書科判資料 `*_kepan*.json` |
| `_src/` | 77（63 支 py＋2 份流程手冊＋5 份 REPORT／規劃紀錄＋4 個網站靜態資源＋`appendix_body.html`＋`books.json`、`hb_align.json`） | 現行管線，全部在執行鏈上；2026-12-28 已由 149 收斂，清掉 101 檔歷史報告／log／一次性工具並合併 2 個小模組 |
| `docs/` | 170 | 網站：`hebian/`（合編 35 章）、`jieshu/`（13）、`yeshu/`（13）、`nicao/`（32）、`yichao/`（18）、`beilan/`（7）、`t1895/`（22 章節）、`search/` 與首頁／下載／搜尋／提示詞等頁 |
| `白話對照本/` | 218 | 一般版 4 目錄（各 27 檔：13 單欄＋13 雙欄 DOCX／PDF 等）、黑白影印版 4 目錄（單欄各 28、雙欄各 24，含封面）＋`影印版_合訂/`（4 檔）、`影印版_index.json`、`說明.md` |
| `README.md`、`README_專案結構.md`、`AGENTS.md`、`交接文件_從GitHub註冊到Fork完整指南.md`、`LICENSE`、`.gitignore`、`requirements.txt` | 各 1 | 說明、手冊、授權、忽略規則、Python 套件需求 |

## `_src/` 分組（63 支 py，依實際執行鏈）

| 類別 | 程式 | 入口／用途 |
|:--|:--|:--|
| 總入口 | `build_all.py` | 守門→（`--site-only`／`--site`）靜態網站含五書科判嵌入→全部 PDF（一般版＋合編＋影印版＋合訂）→（可選）打包／離線／下載頁→QA→可選 `--release` |
| 定稿守門／稽核／QA | `canonical_guard.py`、`validate_site.py`、`audit_kepan.py`、`qa_photocopy.py`、`qa_all_outputs.py` | 八書受保護欄位與列數、網站 pair／錨點／資源、科判對位稽核（`--strict` 已掛進建置）、影印版 26 冊、全量產出 |
| 材料與回覆套用 | `render_prompt_page.py`、`mk_gepian_txt.py`、`apply_reply_all.py`、`apply_gepian_reply.py`、`sync_dinggao_raw.py`、`trim_gepian_txt.py`、`docx_to_reply.py`、`mk_t1895_materials.py`、`build_t1895_dinggao.py`、`mk_manual_split_material.py`、`apply_manual_split_reply.py`、`mk_kepan_match_txt.py`、`apply_kepan_split_match.py`、`reapply_kepan_reply.py`、`apply_ji_unit_remap.py`、`apply_aa_reply.py`、`mk_full_audit_material.py`、`audit_full_audit_material.py`、`mk_rejudge_materials.py` | 兩遍提示詞／審閱稿切分、回覆寫回定稿、底本座標同步（含 `source == raw` 就地核對）、已回覆稿清理、Word 回流、T1895 建稿、科判人工對位回覆（`src_sha1` 還原段號、pair 級單調守門）、記文拆列改掛 |
| 網站產生 | `render_canonical_cb.py`、`build_pian_volume_map.py`、`site_hebian.py`、`site_hebian2.py`、`yf22_rebuild_20261219.py`、`site_hebian_chapters.py`、`site_chapters.py`、`build_search_index.py`、`build_nav_data.py`、`split_by_section.py`、`rebuild_after_edit.py`、`render_static.py`、`align_kepan.py`、`align_xia_dp.py`、`extract_kepan_cbeta.py`、`extract_kepan_x0738.py`、`fix_xingshichao_kepan.py`、`map_kepan_tree.py`、`merge_kepan_wrap.py`、`site_kepan.py`、`fix_jieshu_data_defects.py` | 五書與合編卷頁／章節頁、搜尋與導航、局部重建、靜態首頁、尼鈔尾綴起字 DP、義鈔／行事鈔 X下 單調 DP（僅 T1804 鈔文流）、業疏／戒疏底本排科抽取與科判樹對齊、行事鈔 X0738 多科同列修復、科判樹合併與逐科嵌入（`normalize_row_ord`／`--fix-ord`）、戒疏資料缺陷修復 |
| 共用模組 | `extract_blocks.py`、`canon_titles.py`、`pian_link.py`、`structural_rows.py`、`site_assets.py`（含 `note_html`）、`retire_files.py` | 段譯文提取、卷題歸屬、篇連結、結構行索引、頁面骨架／補註輸出／資源版本、書目中樞 `books.json`、退役暫存 |
| Word/PDF 匯出 | `export_kaiti_books.py`、`export_hebian_books.py`、`export_photocopy_books.py`、`export_combined_books.py` | 一般版、合編、黑白影印版（單／雙欄）、影印版合訂 |
| 打包／下載／Release | `make_bundles.py`、`make_offline_site.py`、`make_single_file_site.py`、`build_download_page.py`、`make_release.py`、`yf30_sync_release_assets.py`、`cleanup_workspace.py` | ZIP、離線包、單檔站、下載頁、Release 資產同步與暫存清理 |

**資產與手冊（9 檔）**：`books.json`（全站書目中樞，`nav`／搜尋／下載頁／`validate_site.py` 共讀）、`hb_align.json`（合編對位）、`site.css`、`nav.js`、`search.js`、`ui.js`（網站靜態資源，由 `build_all.py` 同步到 `docs/`）、`appendix_body.html`（附錄內文）、`審閱翻譯流程手冊_20261220.md`、`翻譯流程_20261223.md`。

> 2026-12-28 清理：77 份 `REPORT_*.md`、7 份 `_log_*.txt`、2 份舊審閱紀錄、10 支一次性／舊稽核或被取代的腳本（`export_pian_txt.py`、`make_beilan_materials.py`、`mk_retranslate_materials.py`、`make_beilan_dinggao.py`、`book_consistency.py`、`compress_pdfs.py`、`export_hebian_chapter_txt.py`、`local_corpus.py`、`recheck_scan.py`、`check_final_merge.py`［第 1 項已併入 `sync_dinggao_raw.py`］）、1 份被取代的舊流程手冊（`回覆套用標準流程_20261211.md`）、3 個未被程式引用的舊資料asset（`pua_map.json`、`pua_map_extra.json`、`seg_split_overrides.tsv`），另把 `note_render.py` 併入 `site_assets.py`。原檔備份已依指示刪除，歷史以 `git log` 查，勿復活進 `_src/`。

## 資料流

```text
定稿/*.jsonl（唯一來源）
  ├─→ render_canonical_cb.py --map-only → 定稿/*_key_pian.json（影印版分篇依據）
  ├─→ export_kaiti_books.py / export_hebian_books.py → 白話對照本/（一般版 WORD/PDF）
  ├─→ export_photocopy_books.py → 白話對照本/影印版_*（黑白影印版）
  ├─→ export_combined_books.py → 白話對照本/影印版_合訂/（尼鈔・義鈔合訂本）
  └─（--site）render_canonical_cb.py / site_hebian2.py / yf22 / 章節頁 → docs/<book>/
       → make_bundles.py → ZIP → yf30_sync_release_assets.py → GitHub Release
                          → build_download_page.py → docs/download.html
```

完整入口為 `_src/build_all.py`：**預設只重出全部 PDF（一般版＋影印版＋合訂）＋QA，不動 `docs/`**；`--site-only` 只重建靜態網站（含五書科判逐科嵌入）；`--site` 另打包 ZIP／離線版／下載頁；`--release` 隱含 `--site` 並同步 Release。

## 目前狀態（2027-01-02）

- 全站驗收：`pages 146 (all html 151)`、`anchors 134`、`pairs 30076`、`search 30076`、`errors 0`、`warns 14`（SIZE 警告）、資源 v105；定稿守門八書 0 錯；`audit_kepan.py --strict` 五書 `errors 0`。
- 五書科判：`定稿/<book>_kepan.json`（義鈔 X0746／尼鈔 X0723／業疏 X0727／戒疏 X0713／行事鈔 X0738 的 CBETA 嵌套科判樹）＋`定稿/<book>_kepan_align.json`（義鈔／尼鈔／行事鈔錨點對位；業疏 2663、戒疏 3695 由底本 X0728／X0714 的 `[科NN]` 錨點直接抽取正文落點）＋業疏／戒疏 `定稿/<book>_kepan_tree_align.json`（科判樹與排科落點的卷內單調對齊）。`docs/<book>/kepan.html`（行事鈔在 `docs/hebian/kepan.html`）為真實嵌套樹狀總表；各篇對照正文逐科插入 `.kp-head`（同組祖先與葉合併單行、lv5–lv8 逐級降字級、精簡／隱藏模式），首頁書卡與側欄均有科判入口。align 的 `ord` 於載入時一律由頁面 pair id 重算，寫回用 `site_kepan.py --fix-ord`。
- 影印版：26 冊（單欄 14＋雙欄 12），內文最多 397 頁；`qa_photocopy.py` ALL OK。
- 最新 Release：`books-20261220-67cda1b`（manifest 123 檔）；main 最新 commit 以 `git log` 為準。
