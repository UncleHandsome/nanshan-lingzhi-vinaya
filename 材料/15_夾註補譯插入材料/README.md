# 夾註補譯＋插入白話材料（材料/15）

本目錄是「本次定稿夾註遷移（commit 0529ba4）新增的 〔…〕 夾註」的補譯材料：讓 AI 把每條夾註翻成白話，插入對應段的現行白話，用（夾註：…）包住。

**本目錄只含材料：未翻譯、未套用、未改 `定稿/` 或 `docs/`。**

## 一、總表

| 書 | 改動列 | 題（key＋seg） | 夾註 | 檔 | XML id | hash id |
|:--|--:|--:|--:|--:|--:|--:|
| 行事鈔（xingshichao） | 401 | 482 | 713 | 66 | 709 | 4 |
| 戒疏（jieshu） | 425 | 437 | 961 | 49 | 956 | 5 |
| 業疏（yeshu） | 201 | 212 | 380 | 31 | 376 | 4 |
| 尼鈔（nicao） | 286 | 331 | 406 | 35 | 405 | 1 |
| 義鈔（yichao） | 5 | 9 | 10 | 1 | 10 | 0 |
| **合計** | **1318** | **1471** | **2470** | **182** | **2456** | **14** |

- 判定方式：現行 `定稿/<book>.jsonl` 的 source 與遷移前備份不同時，逐字元同步走訪新舊字串：新字串遇到〔…〕整段跳過（＝新插入），其餘字元必須與舊字串逐字相同，走到尾舊字串剛好用完（insert-only；去〔〕後與舊 source 逐字元相同）。
- 每題＝一個 `key`＋`segments[seg]`；同一 row 若多段都有夾註，分成多題。
- 夾註總數 2470，與 `REPORT_15_定稿夾註版.md` 的「插入夾註」（行事鈔 713＋戒疏 961＋業疏 380＋尼鈔 406＋義鈔 10）一致。
- 母本 id：`T40n1804:123` 之類＝XML 母本 inline 夾註序號（與 `定稿/_夾註` 同制）；其中 14 條 XML 直接文字為空（巢狀標記，`定稿/_夾註` 未收錄），以 `h:<12碼>` hash 給 id。
- 資持記依政策不動（source 本來就含〔〕），不在本材料範圍。
- 範圍外：`REPORT_15_定稿夾註版.md` 人工清單 A／C／D 的「未插入」夾註（沒有進 source）不在本材料；日後若補插，需另產材料。

## 二、目錄與檔名

- 材料檔：`<book_id>_NNN.md`（一書多檔，不跨書；檔內題目依定稿順序）。
- `index.json`：套用核對用，`entries[]` 每筆＝一題：
  `{book, key, seg, ids, file, label, note_count, notes, white_sha1, white_has_note_marker}`。
  - `book`／`book_id`：書 id（同 `定稿/<book>.jsonl`）；`book_name`：中文書名。
  - `ids`：本題夾註的母本 id／hash，順序＝在原文出現順序。
  - `file`：材料檔名（同本目錄）。
  - `white_sha1`：材料所載【現行白話】的 sha1 前 16 碼，供套用端核對「是否拿對版本」。
  - `white_has_note_marker`：`原註標記`（白話有原註／原注／夾註／夾注字樣）、`有〔〕`（白話有〔〕）、或空字串；見第六節。
- 全目錄檔數：182。

## 三、如何餵 AI

1. 一檔一批，不要把多檔併成一次；照檔名順序跑（同一書相鄰檔較有連續性）。
2. 每檔開頭的「提示詞」就是完整指令；直接連同題目整檔送入即可。
3. 回覆要求：每題一段
   `## <key>｜seg<seg>` 換行 `【白話】……`，題間 `---` 分隔；只輸出白話，不要重抄原文／夾註清單。
4. 回覆檔存成同目錄同名的 `_回.md`（例 `xingshichao_001_回.md`），一檔一檔回。
5. 不確定位置就放最接近句末，並在該題最後列 `存疑：<id>`；套用端只跳過該註，不整題廢棄。
6. 提示詞要求「其他字一個都不能改」：白話只可多出（夾註：…）片段，其餘（含標點、換行、引號、`【鈔文】` 之類殘留）必須原樣保留。

## 四、套用端規則（給套用程式／人工）

1. **逐字驗證（硬規則）**：把回覆的【白話】移除所有 `（夾註：…）` 後，必須與材料該題的【現行白話】逐字元相同；不同就**不套用**，列人工複核（可先只 strip 首尾空白與 `\r`，其餘不可放寬）。
2. `（夾註：…）` 的內容＝對應 `ids` 那條夾註的白話；套用端不必判斷位置，位置已由 AI 在句中決定。
3. 套用目標：`定稿/<book>.jsonl` 該 row 的 `segments[seg].translation`。
4. row 級 `translation` 要同步重建（維持該 row 原本的串接方式）：
   - 原本 `row.translation == ''.join(seg.translation)` → 用 `''` 串接；
   - 原本是 `'\n\n'.join(...)` → 用 `'\n\n'` 串接；
   - 單段列而 row.translation 是 `【段別】\n` ＋ 段白話 → 保留該前綴重建。
5. 套用後 site／txt 一律只從 `定稿/*.jsonl` 抽；不要改 `docs/**`。
6. 套用端核對版次：可先比對該題 `white_sha1` 是否等於目前 `segments[seg].translation` 的 sha1 前 16 碼。

## 五、舊註（遷移前就有的夾註）現況

- 五書遷移前 source 既有〔…〕共 **3 條**（2 列，見第七節清單）：皆為校勘／異文標記，白話不把它們當正文譯，無須補（夾註：…）。
- 資持記 source 本來就含〔〕（本次未動；有夾註 1157 列／2444 條）。抽樣與關鍵詞掃描顯示其白話多已把夾註意思譯入（常見 `〔夾注：…〕`／`〔原注：…〕`／括號夾注），未見「明顯未翻」的內容型夾註。
- 舊註候選掃描：內容型夾註（漢字≥8、排除結構／校勘語）1217 條，以「同列白話完全沒有括注」的嚴格規則只篩出 2 條候選；逐條抽核後皆已在白話對應譯出（清單見 `_src/REPORT_15b_夾註補譯插入材料.md` 第七節），**不列入本次材料**。

## 六、疑似白話已含夾註白話的題目（先看再送）

先前重翻部分鈔文時，材料已帶夾註，白話可能已把夾註意譯進去；這些題再照提示詞插（夾註：…）會與舊意譯重複。依白話痕跡分兩級：

### 6.1 強候選（白話有「原註／原注／夾註／夾注」字樣）：31 題

- 幾乎確定白話已含該段夾註白話；建議先人工決定：(a) 跳過該題、或 (b) 送前把白話舊夾註意譯改成（夾註：…）再送（需另立材料版本）。
- 清單（`book｜key｜seg｜ids`）：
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

### 6.2 弱候選（白話只出現〔…〕，無原註字樣）：19 題

- 可能是夾註意譯，也可能是譯者自加的校勘／異文〔〕，需人工判斷；未判斷前照常送件即可（套用端逐字規則仍會把關）。
- 清單（`book｜key｜seg｜ids`）：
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

> 注意：白話若以「一般文字」方式譯出夾註（沒有〔〕／原註標記），本程式無法自動判別；這類題仍會要求 AI 加（夾註：…），可能出現語意重複。建議每書抽 2–3 檔回覆人工快檢。

## 七、五書遷移前既有夾註清單

- `行事鈔`｜`170`｜現行 source 仍含〔〕：是｜夾註：大正藏舊作「華」／大正藏舊作「華」
- `義鈔`｜`GAP17-1`｜現行 source 仍含〔〕：是｜夾註：＝園

## 八、檔案清單（含漢字數）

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

- 漢字數＝整檔（含標題、提示詞、題目）漢字；上限 3000，本目錄 182 檔中最大 2897 漢字。
- 驗收：每條新插入夾註在 `index.json` 與材料檔中恰好出現一次；題數／註數與字元走訪統計一致；未寫 `定稿/`、`docs/`。
