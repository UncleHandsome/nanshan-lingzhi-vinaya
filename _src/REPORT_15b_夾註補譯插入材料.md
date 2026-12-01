# REPORT_15b　夾註補譯＋插入白話材料

- 產生器：`_src/mk_note_translate_insert_materials.py`
- 材料目錄：`材料/15_夾註補譯插入材料/`（README.md、index.json、182 個 `.md`）
- 範圍：現行 `定稿/<book>.jsonl` 相對遷移前備份新增的〔…〕夾註（五書；資持記依政策不動）。
- **本步不翻譯、不套用、不改 `定稿/`／`docs/`、不重建網站。**

## 一、來源與判定

- 現行：`定稿/{xingshichao,jieshu,yeshu,nicao,yichao}.jsonl`
- 遷移前備份：`_備份_定稿夾註版_20261201/<book>.jsonl`
  （commit 0529ba4 套用前快照；zhichi 備份與現行完全相同）。
- 判定：同 key row.source 不同時，逐字元同步走訪新舊字串：新字串遇到〔…〕整段跳過（＝新插入），其餘字元必須與舊字串逐字相同；走到尾時舊字串必須剛好用完（insert-only、且 insert 全部是完整〔…〕）。
- 夾註落段：現行 `segments[i].source` 已含該〔…〕（各書 row 的〔〕數與 segments 的〔〕數相等，已驗），以 `key＋seg` 為一題。
- 母本 id：解析 `_src/xml/*.xml` 的 `<note place="inline">`（排除 cf1–cf4／mod；直接文字非空者依序編號，與 `定稿/_夾註/<book>.json` 同制），以「本次插入文字在 XML 全文序列中的對齊位置」逐條配 id；XML 直接文字為空者給 `h:<12碼>` hash（共 14 條）。
- 母本 id 核對 `定稿/_夾註`：key/seg 相同 2371 條；不同 85 條（索引把該註標 skipped_structural（key=null）或重複短註配到同文不同列，仍為同文母本 id）；hash 14 條。2456 個 XML id 的索引註文與本次夾註原文 prefix 相容（不符 0 條）。
- **範圍外**：`REPORT_15_定稿夾註版.md` 人工清單 A／C／D 的「未插入」夾註（未進 source）不在本材料；日後若補插，需另產材料。

## 二、總表

| 書 | 改動列 | 題（key＋seg） | 夾註 | 檔 | XML id | hash id |
|:--|--:|--:|--:|--:|--:|--:|
| 行事鈔（xingshichao） | 401 | 482 | 713 | 66 | 709 | 4 |
| 戒疏（jieshu） | 425 | 437 | 961 | 49 | 956 | 5 |
| 業疏（yeshu） | 201 | 212 | 380 | 31 | 376 | 4 |
| 尼鈔（nicao） | 286 | 331 | 406 | 35 | 405 | 1 |
| 義鈔（yichao） | 5 | 9 | 10 | 1 | 10 | 0 |
| **合計** | **1318** | **1471** | **2470** | **182** | **2456** | **14** |

- 合計：**1318 列／1471 題／2470 條夾註／182 檔**。
- 每題＝一個 `row key`＋`segments[seg]`；同 row 多段都有夾註者分題。
- 每檔（整檔含提示詞）漢字 ≤ 3000。

## 三、材料格式

每題：

```
## <key>｜seg<seg>
【原文（已含〔夾註〕）】<該段 source，夾註位置照〔…〕原樣>
【現行白話（未含夾註白話）】<該段 segments[seg].translation>
【待補譯夾註】
- <母本 id 或 hash>｜<夾註原文>
```

檔首附完整提示詞（要求逐條翻成白話、插入白話對應位置、用（夾註：…）包住、其他字不改、不確定放句末並列「存疑：<id>」）與回覆格式／輸出檔名。

## 四、index.json

- `entries[]` 每筆一題：`{book, key, seg, ids, file, label, note_count, notes, white_sha1, white_has_note_marker}`。
- `book`／`book_id`＝書 id（同 `定稿/<book>.jsonl`）；`book_name`＝中文書名。
- `ids` 順序＝〔…〕在原文出現順序；`notes` 給 id→夾註原文對照。
- `white_sha1`＝材料所載現行白話 sha1 前 16 碼（套用端核對版本用）。
- `white_has_note_marker`：`原註標記`（白話有原註／原注／夾註／夾注字樣）、`有〔〕`（白話有〔〕）、或空字串。

## 五、驗收（本程式每次執行都跑）

```
新插入夾註總數 == 2470：PASS（實得 2470）
每條新插入夾註在 index／材料恰好一次：PASS（id 2470 個、全唯一）
每題〔〕數 == 【待補譯夾註】條數：PASS
每檔整檔漢字 ≤ 3000：PASS（182 檔，最大 2897 漢字）
未寫 定稿／docs：PASS（本程式只有 OUT 與本 REPORT 兩個寫入點）
```

## 六、疑似白話已含夾註白話（套用前先看）

- 依白話痕跡分兩級，完整清單見 `材料/15_夾註補譯插入材料/README.md` 第六節。

### 6.1 強候選（白話有「原註／原注／夾註／夾注」字樣）：31 題

- 幾乎確定白話已含該段夾註白話；照提示詞再插（夾註：…）會重複。建議先人工決定跳過或改寫。
- xingshichao｜76｜seg0｜T40n1804:17,T40n1804:18,T40n1804:19,T40n1804:20,T40n1804:21,T40n1804:22,T40n1804:23,T40n1804:24,T40n1804:25
- xingshichao｜77｜seg1｜T40n1804:26,T40n1804:27,T40n1804:28,T40n1804:29,T40n1804:30,T40n1804:31,T40n1804:32,T40n1804:33,T40n1804:34
- xingshichao｜114｜seg6｜T40n1804:37,T40n1804:38
- xingshichao｜120｜seg0｜T40n1804:40
- xingshichao｜122｜seg1｜T40n1804:41
- xingshichao｜405｜seg0｜T40n1804:79
- xingshichao｜406｜seg0｜T40n1804:80
- xingshichao｜409｜seg0｜T40n1804:81
- xingshichao｜409｜seg1｜T40n1804:82
- xingshichao｜418｜seg9｜T40n1804:90,T40n1804:91
- xingshichao｜GAP12｜seg3｜T40n1804:108
- xingshichao｜GAP64｜seg3｜T40n1804:427
- xingshichao｜1055｜seg2｜T40n1804:431
- xingshichao｜GAP66-13｜seg1｜T40n1804:459
- xingshichao｜GAP66-17｜seg0｜T40n1804:462,T40n1804:463
- xingshichao｜GAP66-20｜seg0｜T40n1804:464
- xingshichao｜GAP66-21｜seg1｜T40n1804:465
- xingshichao｜GAP66-21｜seg2｜T40n1804:466,T40n1804:467
- xingshichao｜GAP66-22｜seg0｜T40n1804:468
- xingshichao｜1075｜seg3｜T40n1804:488
- xingshichao｜1076｜seg0｜T40n1804:491,T40n1804:492,T40n1804:493,T40n1804:494,T40n1804:495,T40n1804:496
- xingshichao｜1080｜seg0｜T40n1804:500,T40n1804:501,T40n1804:502,T40n1804:503
- xingshichao｜GAP71-2｜seg0｜T40n1804:533
- xingshichao｜GAP71-3｜seg0｜T40n1804:534,T40n1804:535
- xingshichao｜1108｜seg1｜T40n1804:543
- xingshichao｜1109｜seg1｜T40n1804:545
- xingshichao｜GAP73-5｜seg2｜T40n1804:554
- xingshichao｜GAP73-6｜seg0｜T40n1804:555,T40n1804:556
- xingshichao｜GAP73-7｜seg1｜T40n1804:557
- xingshichao｜1122｜seg0｜T40n1804:559
- xingshichao｜1124｜seg0｜T40n1804:560

### 6.2 弱候選（白話只出現〔…〕）：19 題

- 可能是夾註意譯，也可能是譯者自加的校勘／異文〔〕，需人工判斷；未判斷前照常送件即可。
- xingshichao｜60｜seg1｜T40n1804:11,T40n1804:12,T40n1804:13,T40n1804:14,T40n1804:15
- xingshichao｜986｜seg0｜T40n1804:398,T40n1804:399
- xingshichao｜1056｜seg3｜T40n1804:432,T40n1804:433
- xingshichao｜GAP69-3｜seg0｜T40n1804:505
- xingshichao｜GAP69-4｜seg0｜T40n1804:506,T40n1804:507
- xingshichao｜GAP69-5｜seg0｜h:2f458aef2789
- xingshichao｜GAP69-10｜seg0｜T40n1804:509
- xingshichao｜GAP69-14｜seg0｜T40n1804:510
- xingshichao｜GAP69-15｜seg0｜T40n1804:511
- xingshichao｜1082｜seg0｜T40n1804:512,T40n1804:513
- xingshichao｜1148｜seg0｜T40n1804:599,T40n1804:600,T40n1804:601
- xingshichao｜1167｜seg0｜T40n1804:624
- jieshu｜09d_卷二下之二_0016｜seg1｜X39n0714:403
- yeshu｜17b_卷三之六_0064｜seg1｜X41n0728:350,X41n0728:351
- yeshu｜22a_卷四之五_0056｜seg1｜X41n0728:386,X41n0728:387
- nicao｜210｜seg0｜X40n0724:99
- nicao｜216｜seg0｜X40n0724:104
- nicao｜GAP09-1｜seg13｜X40n0724:196
- nicao｜619｜seg2｜X40n0724:314

## 七、舊註（遷移前既有夾註）掃描

### 7.1 五書既有的〔…〕（2 列／3 條）

- `行事鈔`｜`170`：大正藏舊作「華」／大正藏舊作「華」（現行 source 含〔〕：是；白話前 200 字：其次說明「別眾」（意即同住於一個界內，但在外在相狀上有所乖違，不符合僧團和合的法度，所以稱為別眾）。內容分為兩部分：第一先說明別眾的種種相狀，第二說明構成別眾後法事成不成立。）
- `義鈔`｜`GAP17-1`：＝園（現行 source 含〔〕：是；白話前 200 字：第一，解釋名稱與排列的先後。這一類戒名為「捨」。所應捨的有三種：財物、相續不斷的貪心，以及罪，這三者都必須捨。所捨雖有三種，但這一類之所以立名為「捨」，是就捨財物而說的，並不是就其餘兩種而立名。【鈔文】
若不是這樣，九十單墮也有捨心、捨罪這兩種捨，為什麼不名為「捨」呢？三十捨墮與九十單墮雖然條文各別，編排先後與是否捨財也有差異，但兩者所犯的罪體均等，懺悔之法相同，輕重的義理也齊一，所以這一百二十條）

判讀：皆為校勘／異文標記（如「＝園」「大正藏舊作『華』」），白話已就文意處理（義鈔該處白話作「守園人」），**不列入本次（夾註：…）補譯清單**。

### 7.2 資持記（source 原有〔〕；本次未動）

- 有夾註的列 1157 列／夾註 2444 條（其中 1 列白話為空，屬卷末／結構列）。白話多已把夾註意譯進正文或以 `〔夾注：…〕`／`〔原注：…〕`／括號夾注方式呈現（例：6003、6012、6014 等抽樣）。
- 嚴格候選掃描：內容型夾註（漢字≥8、排除結構／校勘語）1217 條，以「同列白話完全沒有任何括注（（〔）」當作可能未翻的嚴格候選，得 2 條。逐條抽核結果：皆已在白話對應譯出，**未發現「明顯未翻」的內容型舊註**；不納入材料。候選如下：
- `2577`｜夾註：佛在舍衛，十七群在阿耆羅婆提河中嬉戲澆潛，匿王與未利夫人在樓上見，夫人令以石蜜奉佛，便呵責而制。｜白話：【記文】｜佛陀在舍衛城時，十七群比丘在阿耆羅婆提河中嬉戲，潑水、潛水，波斯匿王與末利夫人在樓上看見了。夫人便派人將石蜜奉獻給佛陀，佛陀於是呵責那些比丘而制定此戒。｜｜制戒的用意中，第一是敗壞佛法，第二是損害他人，第三、第四是損害自己。佛陀慈悲制定此戒，反而將這些損害轉成利益。犯緣中，第二條是沒有正當因緣，因為趕路、渡水
- `2912`｜夾註：生草木非生草木想吉　　　　　　　　非生草木生草木想吉｜白話：實際是生草木，作生草木想，犯波逸提。｜實際是生草木，對是否為生草木存疑，犯突吉羅。｜實際是生草木，作非生草木想，犯突吉羅。｜實際不是生草木，作生草木想，犯突吉羅。｜實際不是生草木，對是否為生草木存疑，犯突吉羅。｜｜十九、用蟲水戒四句｜｜實際水中有蟲，作有蟲想，犯波逸提。｜實際水中有蟲，對是否有蟲存疑，犯突吉羅。｜實際水

## 八、檔案清單（含整檔漢字；共 182 檔、最大 2897 漢字）

| 檔 | 題 | 夾註 | 漢字（整檔） |
|:--|--:|--:|--:|
| `xingshichao_001.md` | 16 | 37 | 2788 |
| `xingshichao_002.md` | 11 | 15 | 2892 |
| `xingshichao_003.md` | 5 | 8 | 2638 |
| `xingshichao_004.md` | 7 | 10 | 2789 |
| `xingshichao_005.md` | 7 | 7 | 2668 |
| `xingshichao_006.md` | 11 | 23 | 2811 |
| `xingshichao_007.md` | 4 | 4 | 2490 |
| `xingshichao_008.md` | 8 | 10 | 2447 |
| `xingshichao_009.md` | 8 | 10 | 2257 |
| `xingshichao_010.md` | 5 | 6 | 2758 |
| `xingshichao_011.md` | 5 | 6 | 2677 |
| `xingshichao_012.md` | 9 | 15 | 2618 |
| `xingshichao_013.md` | 5 | 7 | 2796 |
| `xingshichao_014.md` | 7 | 7 | 2267 |
| `xingshichao_015.md` | 7 | 13 | 2838 |
| `xingshichao_016.md` | 9 | 12 | 2674 |
| `xingshichao_017.md` | 7 | 8 | 2586 |
| `xingshichao_018.md` | 8 | 8 | 2862 |
| `xingshichao_019.md` | 11 | 17 | 2795 |
| `xingshichao_020.md` | 8 | 12 | 2709 |
| `xingshichao_021.md` | 9 | 16 | 2812 |
| `xingshichao_022.md` | 6 | 10 | 2172 |
| `xingshichao_023.md` | 5 | 14 | 2615 |
| `xingshichao_024.md` | 5 | 9 | 2706 |
| `xingshichao_025.md` | 6 | 8 | 2887 |
| `xingshichao_026.md` | 8 | 8 | 2791 |
| `xingshichao_027.md` | 8 | 8 | 2781 |
| `xingshichao_028.md` | 8 | 12 | 2623 |
| `xingshichao_029.md` | 6 | 8 | 2653 |
| `xingshichao_030.md` | 8 | 16 | 2892 |
| `xingshichao_031.md` | 7 | 9 | 2566 |
| `xingshichao_032.md` | 5 | 10 | 2414 |
| `xingshichao_033.md` | 3 | 6 | 2417 |
| `xingshichao_034.md` | 7 | 14 | 2554 |
| `xingshichao_035.md` | 12 | 12 | 2777 |
| `xingshichao_036.md` | 12 | 16 | 2660 |
| `xingshichao_037.md` | 8 | 9 | 2798 |
| `xingshichao_038.md` | 7 | 10 | 2845 |
| `xingshichao_039.md` | 8 | 14 | 2378 |
| `xingshichao_040.md` | 7 | 8 | 2446 |
| `xingshichao_041.md` | 4 | 9 | 2349 |
| `xingshichao_042.md` | 9 | 14 | 2856 |
| `xingshichao_043.md` | 7 | 12 | 2564 |
| `xingshichao_044.md` | 9 | 10 | 2849 |
| `xingshichao_045.md` | 11 | 11 | 2535 |
| `xingshichao_046.md` | 8 | 9 | 2840 |
| `xingshichao_047.md` | 8 | 13 | 2481 |
| `xingshichao_048.md` | 4 | 4 | 2813 |
| `xingshichao_049.md` | 5 | 10 | 2609 |
| `xingshichao_050.md` | 11 | 13 | 2779 |
| `xingshichao_051.md` | 5 | 11 | 2494 |
| `xingshichao_052.md` | 5 | 12 | 2760 |
| `xingshichao_053.md` | 10 | 15 | 2721 |
| `xingshichao_054.md` | 9 | 13 | 2752 |
| `xingshichao_055.md` | 6 | 7 | 2470 |
| `xingshichao_056.md` | 5 | 7 | 2741 |
| `xingshichao_057.md` | 5 | 6 | 2890 |
| `xingshichao_058.md` | 9 | 10 | 2779 |
| `xingshichao_059.md` | 7 | 9 | 2666 |
| `xingshichao_060.md` | 7 | 12 | 2851 |
| `xingshichao_061.md` | 5 | 13 | 2728 |
| `xingshichao_062.md` | 8 | 9 | 2670 |
| `xingshichao_063.md` | 6 | 13 | 2868 |
| `xingshichao_064.md` | 7 | 10 | 2720 |
| `xingshichao_065.md` | 5 | 5 | 2831 |
| `xingshichao_066.md` | 4 | 4 | 2278 |
| `jieshu_001.md` | 11 | 13 | 2422 |
| `jieshu_002.md` | 5 | 17 | 2498 |
| `jieshu_003.md` | 6 | 17 | 2792 |
| `jieshu_004.md` | 3 | 5 | 2043 |
| `jieshu_005.md` | 4 | 5 | 2122 |
| `jieshu_006.md` | 7 | 25 | 2391 |
| `jieshu_007.md` | 5 | 10 | 2822 |
| `jieshu_008.md` | 4 | 24 | 2319 |
| `jieshu_009.md` | 4 | 13 | 2625 |
| `jieshu_010.md` | 6 | 18 | 2493 |
| `jieshu_011.md` | 8 | 13 | 2798 |
| `jieshu_012.md` | 6 | 10 | 2699 |
| `jieshu_013.md` | 6 | 16 | 2679 |
| `jieshu_014.md` | 10 | 11 | 2817 |
| `jieshu_015.md` | 6 | 13 | 2856 |
| `jieshu_016.md` | 6 | 7 | 2583 |
| `jieshu_017.md` | 9 | 13 | 2812 |
| `jieshu_018.md` | 8 | 11 | 2509 |
| `jieshu_019.md` | 8 | 17 | 2609 |
| `jieshu_020.md` | 6 | 14 | 2347 |
| `jieshu_021.md` | 8 | 37 | 2876 |
| `jieshu_022.md` | 8 | 12 | 2628 |
| `jieshu_023.md` | 9 | 17 | 2730 |
| `jieshu_024.md` | 5 | 12 | 2519 |
| `jieshu_025.md` | 9 | 13 | 2881 |
| `jieshu_026.md` | 11 | 17 | 2489 |
| `jieshu_027.md` | 6 | 19 | 2395 |
| `jieshu_028.md` | 9 | 14 | 2814 |
| `jieshu_029.md` | 15 | 23 | 2559 |
| `jieshu_030.md` | 9 | 11 | 2197 |
| `jieshu_031.md` | 11 | 23 | 2875 |
| `jieshu_032.md` | 11 | 80 | 2891 |
| `jieshu_033.md` | 6 | 21 | 2607 |
| `jieshu_034.md` | 6 | 14 | 2676 |
| `jieshu_035.md` | 12 | 25 | 2795 |
| `jieshu_036.md` | 14 | 30 | 2853 |
| `jieshu_037.md` | 13 | 22 | 2860 |
| `jieshu_038.md` | 11 | 27 | 2860 |
| `jieshu_039.md` | 5 | 26 | 2446 |
| `jieshu_040.md` | 9 | 18 | 2708 |
| `jieshu_041.md` | 14 | 34 | 2792 |
| `jieshu_042.md` | 14 | 26 | 2533 |
| `jieshu_043.md` | 9 | 22 | 2872 |
| `jieshu_044.md` | 8 | 18 | 2726 |
| `jieshu_045.md` | 15 | 25 | 2487 |
| `jieshu_046.md` | 14 | 26 | 2849 |
| `jieshu_047.md` | 33 | 33 | 2814 |
| `jieshu_048.md` | 10 | 37 | 2496 |
| `jieshu_049.md` | 5 | 7 | 1673 |
| `yeshu_001.md` | 9 | 20 | 2869 |
| `yeshu_002.md` | 5 | 14 | 2546 |
| `yeshu_003.md` | 5 | 8 | 2688 |
| `yeshu_004.md` | 9 | 14 | 2829 |
| `yeshu_005.md` | 9 | 16 | 2886 |
| `yeshu_006.md` | 9 | 10 | 2362 |
| `yeshu_007.md` | 5 | 8 | 2642 |
| `yeshu_008.md` | 8 | 9 | 2820 |
| `yeshu_009.md` | 9 | 12 | 2846 |
| `yeshu_010.md` | 8 | 12 | 2818 |
| `yeshu_011.md` | 6 | 10 | 2719 |
| `yeshu_012.md` | 8 | 10 | 2790 |
| `yeshu_013.md` | 6 | 7 | 2372 |
| `yeshu_014.md` | 4 | 9 | 2526 |
| `yeshu_015.md` | 5 | 23 | 2394 |
| `yeshu_016.md` | 5 | 9 | 2546 |
| `yeshu_017.md` | 7 | 13 | 2593 |
| `yeshu_018.md` | 9 | 10 | 2671 |
| `yeshu_019.md` | 7 | 15 | 2811 |
| `yeshu_020.md` | 6 | 17 | 2509 |
| `yeshu_021.md` | 6 | 10 | 2607 |
| `yeshu_022.md` | 6 | 14 | 2590 |
| `yeshu_023.md` | 7 | 15 | 2860 |
| `yeshu_024.md` | 10 | 15 | 2888 |
| `yeshu_025.md` | 7 | 15 | 2696 |
| `yeshu_026.md` | 5 | 13 | 2815 |
| `yeshu_027.md` | 10 | 14 | 2878 |
| `yeshu_028.md` | 6 | 8 | 2440 |
| `yeshu_029.md` | 5 | 12 | 2682 |
| `yeshu_030.md` | 8 | 14 | 2675 |
| `yeshu_031.md` | 3 | 4 | 1370 |
| `nicao_001.md` | 15 | 15 | 2531 |
| `nicao_002.md` | 8 | 12 | 2608 |
| `nicao_003.md` | 22 | 23 | 2884 |
| `nicao_004.md` | 9 | 19 | 2685 |
| `nicao_005.md` | 11 | 12 | 2888 |
| `nicao_006.md` | 15 | 17 | 2884 |
| `nicao_007.md` | 9 | 9 | 2750 |
| `nicao_008.md` | 8 | 9 | 2810 |
| `nicao_009.md` | 16 | 18 | 2843 |
| `nicao_010.md` | 10 | 14 | 2670 |
| `nicao_011.md` | 10 | 10 | 2442 |
| `nicao_012.md` | 8 | 8 | 2897 |
| `nicao_013.md` | 8 | 8 | 2803 |
| `nicao_014.md` | 7 | 10 | 2399 |
| `nicao_015.md` | 11 | 14 | 2833 |
| `nicao_016.md` | 7 | 9 | 2550 |
| `nicao_017.md` | 6 | 11 | 2208 |
| `nicao_018.md` | 5 | 6 | 2380 |
| `nicao_019.md` | 8 | 12 | 2882 |
| `nicao_020.md` | 5 | 5 | 2591 |
| `nicao_021.md` | 5 | 9 | 2338 |
| `nicao_022.md` | 4 | 9 | 2859 |
| `nicao_023.md` | 8 | 10 | 2783 |
| `nicao_024.md` | 4 | 6 | 2686 |
| `nicao_025.md` | 10 | 10 | 2311 |
| `nicao_026.md` | 9 | 13 | 2696 |
| `nicao_027.md` | 11 | 12 | 2794 |
| `nicao_028.md` | 12 | 12 | 2894 |
| `nicao_029.md` | 10 | 13 | 2640 |
| `nicao_030.md` | 8 | 13 | 2422 |
| `nicao_031.md` | 10 | 13 | 2638 |
| `nicao_032.md` | 10 | 13 | 2796 |
| `nicao_033.md` | 13 | 13 | 2776 |
| `nicao_034.md` | 8 | 8 | 2365 |
| `nicao_035.md` | 11 | 11 | 2862 |
| `yichao_001.md` | 9 | 10 | 1324 |

## 九、重現

```powershell
python -X utf8 _src/mk_note_translate_insert_materials.py --dry-run
python -X utf8 _src/mk_note_translate_insert_materials.py
```

- 材料是產物：要改就改本程式重跑，不要手改材料檔。
