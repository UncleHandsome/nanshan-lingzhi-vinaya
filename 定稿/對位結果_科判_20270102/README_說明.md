# 對位結果_科判_20270102 — 三鈔科判↔正文人工對位歸檔

歸檔日期：2027-01-02。性質：**快照＋判定紀錄**（與 `定稿/對位結果_20261125/` 的合編配對表同級保存）。

## 這是什麼

三鈔（行事鈔／義鈔／尼鈔）的**科判嵌入正文對照表**，經 2027-01-01 兩批四欄回覆
（`xx2.txt`：義鈔 p001–p006 +121 段、行事鈔 p015–p018 +88 段；`xx3.txt`：義鈔
p007/p010 +51 段、尼鈔 p022 +143 段）與**行事鈔第 14 篇記文拆段 83 案逐案判定**
（留首段 22／拆記文 6／移位加⚠ 55）套用後的已驗證狀態。

## 權威檔在哪裡

**唯一資料來源仍是 `定稿/<book>_kepan_align.json`**（live 檔，網站渲染直接讀取），
配套 `<book>_kepan_overrides.json`（人工硬錨點／post_clamp 豁免）。
寫入權唯一：`apply_kepan_split_match.py` 驗收四欄回覆後寫回；DP 草稿腳本
（`align_kepan.py`／`align_xia_dp.py`）只寫 `定稿/<book>_kepan_align.dp.json`，
`build_all.py` 只讀不跑 DP——**路徑分離，無 lock、無跳過開關**；
`canonical_guard.py::align_source_guard()` 守這個不變量。
本資料夾是防覆蓋的**快照備份**，不做渲染輸入；下次套用回覆後，
live 檔更新，應同步刷新本資料夾快照並更新 `SHA1SUMS.txt`。

## 檔案清單

| 檔案 | 內容 |
|:--|:--|
| `<book>_kepan_align.json` ×3 | 尼鈔 1,526 科／義鈔 2,131 科／行事鈔 7,485 科的逐科 stem／ord／off／warn 對位 |
| `<book>_kepan_overrides.json` ×3 | 硬錨點（含 stem/ord）與 post_clamp 單調豁免條目 |
| `審閱回覆_20270101.txt` | 記文拆段 83 案審閱者權威判定（留首段／拆至第 2 段／維持並加⚠） |
| `改掛判定_20270101.json` | 83 案的機器可讀判定（action／target／reason），`_src/apply_ji_unit_remap.py` 依此從備份冪等重建 |
| `SHA1SUMS.txt` | 全部檔案 sha1 |

## 相關腳本

- `_src/apply_kepan_split_match.py`：四欄回覆驗收＋套用（唯一寫回 align.json）
- `_src/apply_ji_unit_remap.py`：記文 units 逐案改掛（冪等，依 `審閱回覆_20270101.txt`）
- `_src/align_kepan.py`（尼鈔）／`_src/align_xia_dp.py`（義鈔／行事鈔）：離線 DP 草稿工具，只寫 `.dp.json`，不在 build 鏈上

## 口徑文件

`_src/三鈔科判人工配對規劃_20270101.md`（材料切分、硬驗收、句首硬驗收）。
