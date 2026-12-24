# 七書定稿（唯一資料來源）

`定稿/*.jsonl` 是網站（`docs/`）、一般版 Word/PDF 與黑白影印版的唯一資料來源；由審閱流程（產審閱稿 → 回覆 → `apply_reply_all.py` 套用）寫回，不再從 `docs/` 反向抽。

## 檔案

| 書 | 定稿 | 列數 | 底本同步 |
|:--|:--|--:|:--:|
| 戒疏 | `jieshu.jsonl` | 4,609 | 有（`TXT_句讀校定/jieshu.txt`） |
| 業疏 | `yeshu.jsonl` | 2,799 | 有 |
| 行事鈔 | `xingshichao.jsonl` | 2,118 | 有 |
| 資持記 | `zhichi.jsonl` | 4,345 | **無可靠底本，不同步** |
| 尼鈔 | `nicao.jsonl` | 808 | 有 |
| 義鈔 | `yichao.jsonl` | 364 | 有 |
| 備覽 | `beilan.jsonl` | 2,601 | 有（`TXT_句讀校定/beilan.txt`） |

- 合編本（行事鈔＋資持記句級對照）由行事鈔／資持記兩書定稿生成，無獨立定稿檔。
- 輔助檔：`*_key_pian.json`（篇對應）、`對位結果_20261125/`（合編對位索引）、`索引.json` 等；`_舊_*`、`*.bak*` 是本機備份（已列入 `.gitignore`，可由 `cleanup_workspace.py` 清理）。

## 每筆欄位

```json
{
  "book": "戒疏",
  "book_id": "jieshu",
  "key": "01a_卷一之一_0007",
  "label": "疏文",
  "source": "原文",
  "translation": "白話",
  "display_source": "顯示用原文",
  "segments": [{"label": "疏文", "source": "…", "translation": "…", "display_source": "…"}],
  "raw_start": 1234,
  "raw_end": 1250,
  "vol": "卷一",
  "chunk": "…",
  "note": "",
  "revised": false
}
```

- `raw_start` / `raw_end`：底本漢字序（`[\u4e00-\u9fff]`）座標；`source` 的漢字序列須等於底本切片（`source == raw`）。
- 備覽代號為全書連續 `BL0001`…、`vol` 固定 `全書`；尼鈔／義鈔為純數字與 GAP 列。

## 規則

1. 改資料只透過標準工具（`_src/apply_reply_all.py`）或「備份＋同步＋驗證」腳本，不要用記事本手改格式、不要整檔覆蓋。
2. 材料與定稿衝突，以定稿為準。
3. 頁面由定稿重建（禁止手改 `docs/**/*.html`）。
4. 重建後跑驗收：
   ```powershell
   python -X utf8 _src/canonical_guard.py
   python -X utf8 _src/validate_site.py
   ```
   預期：`定稿守門通過：7 本、0 錯`、`errors 0`。

## 注意

定稿是「終審單位」，不是「網站 pair」：一個定稿單位可能含多個段別，重建頁面時要依 `segments` 拆分，不能直接把一個單位當一個 pair。
