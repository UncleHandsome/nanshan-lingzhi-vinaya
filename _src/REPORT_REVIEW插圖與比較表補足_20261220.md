# REVIEW 插圖與比較表補足（2026-12-20，yf111）

接續 `REPORT_排版體例全面落實_20261220.md` 末尾所列「未納入本輪」的插圖／內容增補類項目。
依使用者指示「上面回覆全部處理完」，本輪把先前列為未納入的圖表缺漏全部補入**定稿**，
並在 `canonical_guard.py` 加上存在性檢查防止後續重建時遺失。網站／ZIP／離線版／manifest／Release
依先前指示仍未重出；Word／PDF 只重出受影響卷別以驗證版面。

## 一、修正腳本與備份

- 腳本：`_src/yf111_fill_review_diagrams_20261220.py`（只改 `translation`，row 與 segments 同步；
  不動受底本座標保護的 `source`；冪等，重跑 0 處）。
- 備份：`_備份_定稿_before_yf111_20261220/`（yeshu／xingshichao／nicao／zhichi／jieshu）。

## 二、補入內容

| 書 | key | REVIEW 來源 | 補入內容 |
|---|---|---|---|
| 業疏 | `21b_卷四之四_0036` | `_REVIEW_new_38` p.255「文相難見，為圖示之」 | 原僅註「（原書此處附有科判圖表）」；改依下條疏文所列科判整理〈檀越施〉樹狀科判圖（現前／僧得、時／非時、常住處／約界得／隨僧得、一部／二部、一人法至五人以上、對面施／互施）。 |
| 業疏 | `16a_卷三之五_0021` | `_REVIEW_new_37` p.274 | 於〈立正義〉三宗辨體末尾補入「三宗戒體比較簡表」（實法宗／假名宗／圓教宗：所依論典、能造、作戒體、無作戒體、無色界有無戒、防非功用、形終戒謝）及「三誓・三聚・三行・三脫・三身・三德對照表」。註明為整理者依疏、記文義所製。 |
| 行事鈔 | `287` | `_REVIEW_new_42` p.131–133、`_REVIEW_new_44` | 原僅註「原書此處附有〈結界圖〉，本對照本未附圖」；改依鈔文方位整理〈結界圖〉文字示意（自然界朱圓、大界外相／內相、中隔自然界、戒場外相、戒場朱方；南北朱圓距中央六十三步、南北相距一百二十六步；東北小牆、西南繩標）。合編本卷上之二同步受惠。 |
| 尼鈔 | `47` | `_REVIEW_batch_21`／`_REVIEW_new_11` | 原「（原圖闕）」改為按語，並於段末補〈戒場大界圖〉文字示意。 |
| 資持記 | `10523` | `_REVIEW_new_18` p.434–435、`_REVIEW_new_21` | 「圖式從略，讀者可對照底本圖像」改為指向《行事鈔》卷上〈結界方法篇〉已補入的〈結界圖〉文字示意，並保留底本圖像參看。 |
| 戒疏 | `04c_卷一下之二_0037` | `_REVIEW_batch_01`／`_REVIEW_batch_02`／`_REVIEW_batch_40` | 「（原書此處附圖，本稿未收圖）」改為按語，指向下條可學九句三品表。 |
| 戒疏 | `04c_卷一下之二_0039` | 同上（p.429–430 可學九句三品圖相） | 依疏文補〈可學九句三品表〉（上品一句、中品四句、下品四句）。 |
| 戒疏 | `15c_卷三下之三_0060` | 原稿殘留 Markdown 表格 | 把 `| :--- |` 管線表格改為可讀文字表（第8日至第14日捨藥：過七日與守園人、正滿七日與僧、未滿七日還主；兼三用／但二用／唯一用）。 |

註：`_REVIEW_new_51` p.611／614 的「七藥配四諍九品表」已在前輪 yf94 於 `jieshu 21a_卷四下之三_0068`
以條列呈現，並改寫 `0072`「依上文所整理…一目了然」，不再指引不存在的圖表；`_REVIEW_batch_17`
的 `09a_卷二下之二_0025` 亦已有九十三戒算術按語。

## 三、守門防回歸（`_src/canonical_guard.py`）

新增存在性檢查：

- `yeshu 21b_卷四之四_0036` 必須含「【科判圖：檀越施】」
- `yeshu 16a_卷三之五_0021` 必須含「【三宗戒體比較簡表】」與「【三誓・三聚・三行・三脫・三身・三德對照表】」
- `xingshichao 287` 必須含「【〈結界圖〉文字示意】」
- `nicao 47` 必須含「【〈戒場大界圖〉文字示意】」且不得再出現「（原圖闕）」
- `zhichi 10523` 不得再出現「圖式從略」
- `jieshu 04c_卷一下之二_0039` 必須含「【可學九句三品表】」
- `jieshu 15c_卷三下之三_0060` 不得再出現 `| :---`，且必須含「【附表說明】」

`python -X utf8 -m py_compile` 通過；`python -X utf8 _src/canonical_guard.py`：
六書 6 本、0 錯（jieshu 4611／yeshu 2799／xingshichao 2118／zhichi 4345／nicao 808／yichao 364）。

## 四、Word／PDF 驗證重出

以 Python314 執行 `export_kaiti_books.py` 與 `export_hebian_books.py`，只重出受影響卷別
（jieshu 卷一、卷三；yeshu 卷三、卷四；xingshichao 卷上；nicao 卷上；zhichi 卷上；合編 卷上之二；
各單欄／雙欄）。結果見 `_src/_log_export_yf111_20261220.txt`。

### 4.1 合編卷上之二一度仍是舊內容（已修）

首次驗證時，合編卷上之二的單／雙欄 PDF 仍作「圖式從略，讀者可對照底本圖像。」且無
「【〈結界圖〉文字示意】」。原因：`export_hebian_books.py` 的內容來源是
`docs/hebian/pNNN.html`（合編章節頁），而該批 HTML 是 12-15 產生的，未隨定稿更新；
`docs/hebian` 還殘留 12 個未清除的 `卷*.html` 與 nav 的 `vols`，導致 `rebuild_after_edit.py --book hebian`
在 pair 數比對（17739→8869，舊卷頁重複計數）時觸發回滾。

處理（依 AGENTS 0.8：不手改 HTML，由生成器重建）：

1. 備份 `docs/hebian`、`docs/nav.json`、`docs/search/hebian.js` → `_備份_hebian_html_20261220_142352/`。
2. `python -X utf8 _src/site_hebian2.py`（定稿 → 合編卷頁）。
3. `python -X utf8 _src/site_hebian_chapters.py`（卷頁 → 35 章節頁，清除卷頁與 nav 的 vols）。
4. `python -X utf8 _src/build_search_index.py --only hebian`。
5. `python -X utf8 _src/validate_site.py` → `pages 114 (all html 119) anchors 109 pairs 24924 brbr 0 punct 0 search 24924 searchbad 0 errors 0 warns 3`（通過）。
6. 重出合編卷上之二並以去空白 PDF 文字比對：單欄／雙欄均含「【〈結界圖〉文字示意】」與
   「本對照本已於《行事鈔》卷上〈結界方法篇〉相應段落補入…」，不再含「圖式從略」。

因合編 HTML 已整體重建（12-20 定稿的所有修正一併反映），其餘 11 卷合編 Word／PDF 同步全量重出，
避免交付物與 HTML／定稿不一致；日誌 `_src/_log_export_hebian_yf111_all.txt`。
（網站資料檔因重建 HTML 而更新，但網站部署／ZIP／離線版／manifest／Release 仍未重出。）

## 五、備註

- 圖表以文字樹狀／列狀示意呈現，係因底本 CBETA 純文字未附 GIF 圖檔；每處均以「（按：……）」註明原書有圖、
  電子文本未附，並說明係依文義整理，不冒充原圖。
- 網站部署、ZIP、離線版、manifest、Release 依先前指示仍未重出，待最後統一。
