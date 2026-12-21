# 南山三大部 · 五大部（白話對照網站）

道宣律師（南山）律學著作的白話譯本：六書原文＋白話逐段對照，網站與 Word/PDF 同步出版。

> （名數）南山律師之著書，行事鈔三卷，戒疏四卷，業疏四卷曰三大部。復加拾毘尼義鈔三卷，比丘尼鈔三卷稱為五大部。
> ——《佛學大辭典》「三大五部」條

## 收錄內容

| 編號 | 書名 | 通稱 | 底本 |
|:--:|:--|:--|:--|
| 01 | 四分律刪繁補闕行事鈔 | 行事鈔 | 大正藏 T40 no.1804 |
| 02 | 四分律含注戒本疏 | 戒疏 | 卍續藏 X39n0714、X40n0714（行宗記會本） |
| 03 | 四分律刪補隨機羯磨疏 | 業疏 | 卍續藏 X41n0728（濟緣記會本） |
| 04 | 四分律比丘尼鈔 | 尼鈔 | 卍續藏 X40n0724 |
| 05 | 四分律拾毘尼義鈔 | 義鈔 |卍續藏 X44n0747（下卷失傳） |
| 06 | 四分律行事鈔資持記 | 資持記 | 大正藏 T40 no.1805 |

另有《行事鈔・資持記》**句級合編本**（鈔文與記文逐段交錯對照），與六書並列發布。

- **三大部**＝行事鈔、戒疏、業疏。
- **五大部**＝三大部＋尼鈔、義鈔；另加資持記為六書。

## 線上閱讀（網站）

靜態網站位於 `docs/`，由 `定稿/*.jsonl` 唯一資料來源經生成器重建（禁止手改 HTML）：

- `docs/hebian/`：合編本，共 35 章（卷首＋第1–30篇；第14篇拆為五章）。
- `docs/jieshu/`、`docs/yeshu/`、`docs/nicao/`、`docs/yichao/`：單書頁。

全站驗收基準（2026-12-20）：111 頁（html 共 116）、24,917 組對照、搜尋索引 24,917 條、errors 0。

## 下載（Word / PDF）

標楷體（DFKai-SB）白話對照本，依章節分檔，四個資料夾各 32 檔（六書卷別＋合編本 12 卷）：

| 版型 | Word | PDF |
|:--|:--|:--|
| 單欄 | `白話對照本/標楷_單欄_DOCX/` | `白話對照本/標楷_單欄_PDF/` |
| 雙欄 | `白話對照本/標楷_雙欄_DOCX/` | `白話對照本/標楷_雙欄_PDF/` |

- 最新 Release：[`books-20261217-03e21ea`](https://github.com/UncleHandsome/nanshan-lingzhi-vinaya/releases/tag/books-20261217-03e21ea)（138 個 assets：128 個書檔＋8 個書籍 ZIP＋網站離線版 ZIP 與單一 HTML）。
- 下載頁：`docs/download.html`（由 `make_release.py` 與 `build_download_page.py` 同步產生）。
- 產生程式：`_src/export_kaiti_books.py`（六書）、`_src/export_hebian_books.py`（合編）、`_src/make_bundles.py`（ZIP）。
- 合編本逐章簡單 TXT（原文＋白話）可由 `_src/export_hebian_chapter_txt.py` 產生（本機產物，不納入版控）。

## 專案結構

```text
三大部/（GitHub 追蹤 521 檔）
├─ 定稿/                 唯一資料來源（六書 .jsonl 與對位索引；網站與書檔由此生成）
├─ _src/                 現行管線程式（45 支 py＋必要資產）
├─ docs/                 網站（hebian／jieshu／yeshu／nicao／yichao／search）
├─ 白話對照本/            Word/PDF 成品（標楷_單欄_DOCX 等 4 目錄，各 32 檔）
├─ README.md
├─ README_專案結構.md
├─ AGENTS.md
├─ LICENSE
└─ .gitignore
```

## 資料流程

```text
審閱流程（產審閱稿 → 外部翻譯／審閱回覆 → 套用寫回）→ 定稿（定稿/*.jsonl，唯一來源）
    → 網站（docs/<book>/）／Word/PDF → ZIP → GitHub Release → 下載頁
```

- 定稿維護走審閱流程（見 `AGENTS.md`）；回覆套用一律用標準工具（禁止一次性腳本）：`_src/apply_reply_all.py`（定稿寫回、底本同步、txt 精簡、網站重建、驗收）。
- 使用者改好的 Word（.docx）回流進定稿的流程見 `AGENTS.md` 第 10 節（`_src/docx_to_reply.py`）。
- 定稿 `source` 為準同步回寫底本（資持記無可靠底本，不同步）。

## 目前狀態（2026-12-20）

- 全站驗收：111 頁（html 共 116）、24,917 組對照、errors 0。
- Git 追蹤檔：521 檔（`_src` 僅保留現行管線的 45 支 py 與必要資產）。

## 體例說明

1. 文字以底本為準；疑訛須有版本依據，無依據者從底本，不擅改。
2. 戒疏、業疏採會本體例，段別標示【疏文】【記文】【律文】等。
3. 網站原文用句讀校定本，標點齊全。

## 資料來源

- 原文：CBETA 電子佛典（<https://cbeta.org>），大正藏／卍續藏。
- 白話：本專案自製（審閱流程產出並寫回定稿，見 `AGENTS.md`）。
- 引用請標明原書卷頁與 CBETA 出處。

## 授權（License）

本站與本書系之原文取自 CBETA 電子佛典（大正藏／卍續藏），白話語譯為本專案自製。
兩者均依 **CC BY-NC-SA 4.0**（姓名標示－非商業性－相同方式分享 4.0 國際）授權釋出，
與 CBETA 採用相同條款。

- 姓名標示：請保留「CBETA 電子佛典」與本專案出處。
- 非商業性：不得作商業使用。
- 相同方式分享：改作後須以相同條款釋出。

授權全文見 [LICENSE](LICENSE) 或
<https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hant>。
