# 業疏 補標點材料（2026-11-30）— 已完成

業疏 `原文材料/01_句讀/yeshu.txt` 的無句讀長段已全部補完並套用：

## 結果

- 第一輪（`ju.txt`）：110 段（初抽 110 段），已套用；其中 3 段回覆與底本字異
  （段015 報言/報云、段057 多「則得」2 字、段097 齋/齊），一律取底本字、只取標點。
- 剩 2 段（本文第 1141、1589 行，行內含 CJK Ext-A 罕用字 䟦、䦘）因舊抽段範圍漏 Ext-A 被截斷，
  已修正範圍重抽（`業疏補標點_001.md`），第二輪（`ju2.txt`）回覆後套用完成。
- 現在 `01_句讀/yeshu.txt` 已無 ≥80 字無句讀段；全檔漢字序列與套用前一致（只補標點、無改字）。
- 定稿 `定稿/yeshu.jsonl`：GAP 行（`YE-G02`、`業疏-G10-1/3/4/5`、`業疏-G21`）已補 `display_source`；
  第二輪兩段定稿本來就有句讀，無改動。定稿亦已無 ≥80 字無句讀段。
- 回覆標「（疑）」16 段：套用時剔除「（疑）」字樣，清單見 `疑_16段.md`（疑處未改字）。

## 檔案

- `ju.txt`：第一輪回覆（110 段）。
- `ju2.txt`：第二輪回覆（2 段，罕用字截斷者）。
- `疑_16段.md`：回覆標「（疑）」的 16 段清單。
- 材料已清空（`mk_yeshu_punct_materials.py` 重跑為 0 段）。

## 腳本

- 抽材料：`_src/mk_yeshu_punct_materials.py`（漢字範圍含 CJK Ext-A／Ext-B）。
- 套用：`_src/apply_yeshu_punct_materials.py`（第一輪）、`_src/apply_yeshu_punct2.py`（第二輪）。
- 定稿 GAP 行：`_src/fix_gap_punct_display.py`、`_src/propagate_gap_display.py`。
