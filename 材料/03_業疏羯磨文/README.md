# 03 業疏羯磨文（材料）

兩個子階段（皆由 `定稿/yeshu.jsonl` 產生；`定稿` 仍是唯一來源）：

## 合編重編材料/

- 業疏「隨機羯磨十篇」↔ 業疏疏文段的合編對位。
- `最終units/`：8 個 units JSON（第01、02、03、04–06、07、08、09–10 等篇）。
- `s_index_old.json`：舊 S 編號 → `{key, seg_index}` 索引（2,762 筆；
  S 只是舊代號，key 才穩定）。產生器：`_src/build_s_index_old.py`。
- 產生器：`_src/mk_yeshu_final_units.py`、`_src/mk_yeshu_jm_rebuild_materials.py`。

## 翻譯材料/

- 羯磨文翻譯材料（只譯【羯磨文】，附參考疏文）；檔名 `第NN篇_翻譯材料_N.md`。
- 目前未回覆：第01篇_1/2、第02篇_1、第03篇_1/2、第04-06篇_1/4 共 7 檔。
- S 參考行由 `s_index_old.json` 解析到定稿 `display_source`（不再用現行 S 枚舉）。
- 產生器：`_src/mk_yeshu_jm_translate_materials.py`（`--out` 可指定輸出夾）。
- 索引／統計：`index_01-06.json`、`mapping.json`、`README_01-06.md`。

## 原編號

- 本夾＝原 `材料/09_業疏羯磨文合編重編材料` ＋ `材料/10_業疏羯磨文翻譯材料`（2026-12-01 合併連號）。
