# 報告：材料／審閱稿由定稿重產（task-4）

- 日期：2026-12-01
- 前置：task-2（定稿 177 段 display_source 補句讀，commit `566a335`）、task-3（S→key 索引＋key-based 產生器，`_src/REPORT_S_index.md`）
- 執行者：lead（原 owner sindex 執行前失敗；root 接手完成）
- 唯一來源：`定稿/yeshu.jsonl`（S→key→取該段 `display_source`，空才退回 `source`）

## 1. 產生器

- `_src/mk_yeshu_hebian_materials.py`：`build_ys(display=False, old_enum=False)`；`old_enum` 依
  `raw_start` 把 `03b_卷一之三_0016` 段0 插回，重建改段別前的舊 S 編號；`display=True` 取句讀版。
- `_src/mk_yeshu_jm_translate_materials.py`：S 參考行改用 `材料/09.../s_index_old.json`
  （S→key+seg_index）→ 定稿該段 `display_source`，不再用現行枚舉；新增 `--out DIR`。
- `_src/mk_review_by_source.py`：x1 來源 glob 限定 `X1_KEEP` 12 檔（歸檔目錄後來收了
  x2 的 105 檔，不能一起重產）。

## 2. 重產結果

| 對象 | 檔數 | 驗證 |
|:--|--:|:--|
| `材料/10_業疏羯磨文翻譯材料` 未回覆 7 檔 | 7（6 檔內容有變、第04-06篇_4 不變） | S 行 1,319／1,319 == 定稿 display_source |
| `材料/審閱版` 44 份（tr3 19＋x1 12＋je 13） | 44（4 份 je 有變，其餘內容相同） | je 537 行：533 行 == display；4 行 S2675（YE-G03）為 row 級疏文串接舊格式，索引報告已解釋 |
| x2 105 份審閱材料 | 105（保護，未被重產覆蓋） | 無「〈無回覆〉」 |

## 3. 網站

`python -X utf8 _src/validate_site.py --book yeshu`：

```
pages 14 (all html 0) anchors 13 pairs 5632 brbr 0 punct 0 search 5632 searchbad 0 errors 0 warns 1 v87
```

（`docs/yeshu` pairs = 5,632；全站 23,428。）

## 4. 未回覆材料（仍在 `材料/10` 以外的 24 檔）

第15篇_重翻材料_7/9/10–15、第24篇_重翻材料_2、第28篇_重翻材料_2–7、第29篇_重翻材料_1–6、第30篇_重翻材料_1–3。

## 5. 未 git commit（root 統一提交；x2/四書原檔未被覆蓋）
