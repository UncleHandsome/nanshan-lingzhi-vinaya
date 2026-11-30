# 定稿/_夾註 — 雙行夾註索引

由 `_src/mk_inline_notes_index.py` 從 `_src/xml/*.xml` 的
`<note place="inline">`（排除 cf1–cf4／mod 校注）對位到 `定稿/<book>.jsonl` 產生。

## 欄位

- `key`：定稿 row key；`seg`：段 index（segments[i]）。
- `pos_han`：夾註應插在該段「第 pos_han 個漢字之前」（0 = 段首）。
  註：2026-11-30 修正舊版 split/context 對位的 pos_han 偏早（未加前文長度）問題，
  重跑本生成器時會保留 method 含 `ai`／`manual` 的人工判定。
- `status`：
  - `in_source`：定稿該段文字已含此夾註（不需補）。
  - `mapped`：已定位，材料／網站／txt 可依 key/seg/pos_han 插入。
  - `skipped_structural`：卷題／卷末標記（之二、之三、終…），不譯。
  - `unmapped`：自動對位失敗（未能定位清單見下）。
- `method`：context10/8/6/5（含 multi）、manual（人工定位）。
- `reason`：狀態說明。

## 統計

| book | XML | inline 數 | in_source | mapped | skipped | unmapped |
|:--|:--|--:|--:|--:|--:|--:|
| `xingshichao` | T40n1804 | 764 | 25 | 700 | 38 | 1 |
| `zhichi` | T40n1805 | 2662 | 2622 | 28 | 12 | 0 |
| `yeshu` | X41n0728 | 388 | 5 | 379 | 1 | 3 |
| `jieshu` | X39n0714、X40n0714 | 1063 | 4 | 1048 | 10 | 1 |
| `nicao` | X40n0724 | 411 | 4 | 406 | 1 | 0 |
| `yichao` | X44n0747 | 11 | 0 | 11 | 0 | 0 |

## 未定位（unmapped）

### xingshichao（1 條）

- `咸金`　（找不到上下文）

### zhichi（0 條）


### yeshu（3 條）

- `卍欠`　（找不到上下文）
- `欠`　（找不到上下文）
- `竟`　（找不到上下文）

### jieshu（1 條）

- `余`　（找不到上下文）

### nicao（0 條）


### yichao（0 條）


