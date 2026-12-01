# 業疏羯磨文合編重編材料（材料/09）

本目錄存《業疏》合編／羯磨文對位的**最終 units**（`最終units/`）與它們用到的
**舊 S 編號對照索引**（`s_index_old.json`）。

## `s_index_old.json` 用途

- 材料/09 的 units 與材料/10、材料/審閱版等舊材料裡的 `Sxxxx` 是**舊 S 編號**：
  它們是 2026-12-01 commit `cc6a7f3`（`03b_卷一之三_0016` 段0 段別由「疏文」改成
  「記文」）之前，依《業疏》定稿檔案序枚舉「疏文／序文」段得到的序號。
  改段別後再用同一枚舉會少算一段，舊 S0321 以後與現行枚舉差 1。
- 本索引由定稿**重建當時的枚舉**（把該段依 `raw_start` 位置插回）：
  `S0001`…`S2762`，每筆給出穩定的 `key` + `seg_index`。
- **key 穩定，S 只是舊代號。** 新程式一律只用本索引把 S 解成
  `{key, seg_index}`，再取該 segment 的原文（優先用 `display_source`，空才退回
  `source`）；**不得**再用「第 i 個疏文段」的現行枚舉解 S（會少一段而錯位）。
- 重建／驗證：`python -X utf8 _src/build_s_index_old.py`
  （驗證 537 行歸檔材料 S→key 全一致；1 種／4 行屬舊 09-10 材料產生器的
  「同 row 疏文段串接」格式，已在報告逐筆說明，非索引錯）。

## 目錄

| 路徑 | 內容 |
|:--|:--|
| `最終units/*.json` | 第01–10篇 J↔S 最終 units（`shu` 欄是舊 S 編號） |
| `s_index_old.json` | 舊 S 編號 → `{key, seg_index}`（由定稿推導、經歸檔材料驗證） |
| `最終units/README.md` | units 來源與狀態 |

## 相關程式

- `_src/build_s_index_old.py`：建索引＋驗證。
- `_src/mk_yeshu_hebian_materials.py`：`build_ys(display=…, old_enum=…)`；
  `load_seg_text_map()` 取每段 display/source 原文。
- `_src/mk_yeshu_jm_translate_materials.py`：產生材料/10 翻譯材料，S 參考行
  改用本索引取 key 與 `display_source`（`--out DIR` 可輸出到暫存目錄）。
- `_src/check_s_index_materials.py`：驗收產生器輸出（S 行＝定稿 display_source、
  與既有 7 個未回覆檔逐檔比對）。
