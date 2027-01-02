# -*- coding: utf-8 -*-
"""產生「重新人工判」科判配對材料（只讀，不寫回定稿）。

依審查報告列出的「科判 ID → 建議目標段落 u... 錨點」，
以 mk_kepan_match_txt.py 的同一套【正文段落】（P 編號／原文／白話）產出材料，
由人工逐條確認後再按既有 apply_kepan_split_match.py 流程套用。
本腳本不在網站／PDF 建置鏈上，只產材料。
"""
import io
import json
import os
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
import mk_kepan_match_txt as MK  # noqa: E402

# (科判 ID, 建議目標 u 錨點或 None, 審查備註)
# 全部取自人工審查報告，未經程式猜測；目標為 None 者表示需人工自行判讀。
AUDIT = {
    'nicao': [
        ('kp-nicao-12', 'u6-8', '二末後漸將訛善(洎如)：目前與 11–16 堆在 u6-7 前'),
        ('kp-nicao-13', 'u6-9', '三今師遂伸撰述(余忝)'),
        ('kp-nicao-14', 'u6-9', '初師承有據(余忝)'),
        ('kp-nicao-15', 'u6-11', '二遮煩取要(若文)'),
        ('kp-nicao-16', 'u6-12', '三正立宗本(今所)'),
        ('kp-nicao-67', 'uGAP01-1-14', '二辨隨(二隨)'),
        ('kp-nicao-68', 'uGAP01-1-14', '初總釋名義(二隨)'),
        ('kp-nicao-127', 'u74-2', '二自然攝'),
        ('kp-nicao-128', 'u74-2', '初明可分別'),
        ('kp-nicao-142', 'uGAP02-1-8', '二簡辨應法是非(義云十)'),
        ('kp-nicao-143', 'uGAP02-1-8', '初未言開足(義云十)'),
        ('kp-nicao-144', 'uGAP02-1-9', '二示自言相(義云自)'),
        ('kp-nicao-145', 'uGAP02-1-12', '三避惡離過(義云若)'),
        ('kp-nicao-155', 'u81-2', '二問答(問無)'),
        ('kp-nicao-162', 'u86', '二通問(問欲)'),
        ('kp-nicao-165', 'u86-3', '二別問現相(問餘)'),
        ('kp-nicao-168', 'u92', '二問答(四)'),
        ('kp-nicao-169', 'u92', '二問答(四) 子科'),
        ('kp-nicao-170', 'u92-2', '子科'),
        ('kp-nicao-171', 'u92-3', '子科'),
        ('kp-nicao-182', 'u104-2', '四嚴地施座(清淨／正文清信)'),
        ('kp-nicao-202', 'u133-4', '三明式叉對首'),
        ('kp-nicao-229', 'uGAP03-1-12', '二辨年十二(相造，見於段中)'),
        ('kp-nicao-230', 'uGAP03-1-12', '初正明(相造)'),
        ('kp-nicao-270', 'uGAP05-1-11', '二正問遮難(一汝)'),
        ('kp-nicao-271', 'uGAP05-1-11', '初問難(一汝)'),
        ('kp-nicao-298', 'u201-4', '二問不得(問云)'),
        ('kp-nicao-363', None, '目前以 kp-inline 嵌在 u285「真實希」前，早於「今且明展轉法」7 字'),
        ('kp-nicao-364', None, '同上；且非 .kp-head 會被頁內導覽跳過'),
        ('kp-nicao-414', 'u363', '初牒篇名置於作者行 u362 前，略早於篇名'),
        ('kp-nicao-425', 'uGAP08-1-4', '二引證(故五)：審查建議 uGAP08-1-4「見論云」或 uGAP08-1-7「五分云」，請人工定'),
        ('kp-nicao-443', 'u377-7', '二問遇難不還(問遇)'),
        ('kp-nicao-482', 'u404-2', '二集欲問宗(問僧)'),
        ('kp-nicao-515', 'u432-7', '二師過須離'),
        ('kp-nicao-531', 'uGAP09-1', '二列釋：目前置於 u441「此篇大門有十」前，應在 u441 後、uGAP09-1 前'),
        ('kp-nicao-532', 'uGAP09-1', '初敬寺：同上'),
        ('kp-nicao-539', 'u442-4', '二規模應法(又佛)'),
        ('kp-nicao-542', 'u442-6', '二雙非失祐(問居)'),
        ('kp-nicao-544', 'u443', '初人法變訛：晚了兩段'),
        ('kp-nicao-545', 'u443', '初學習忘本：晚了兩段'),
        ('kp-nicao-571', 'uGAP11-1-26', '三問答(闕何)'),
        ('kp-nicao-656', None, '二僧殘○：審查建議移除（已另有 s-n21／s-n22／s-n23），目前誤塞八事戒內'),
        ('kp-nicao-657', None, '三捨墮○：同上'),
        ('kp-nicao-658', None, '四單提○：同上'),
        ('kp-nicao-659', 'u576', '五提舍○：目前誤塞第 37 條'),
        ('kp-nicao-660', 'u577', '六眾學○：目前誤塞第 38 條前'),
        ('kp-nicao-661', 'u578', '七滅諍○：目前誤塞第 38 條內'),
        ('kp-nicao-662', 'u579', '二結示○：目前誤塞第 39 條前'),
        ('kp-nicao-1094', 'u583', '二列釋：目前置於 u582「此篇大門有五」前'),
        ('kp-nicao-1095', 'u583', '初教有興廢：同上'),
        ('kp-nicao-1162', 'uGAP19-1-2', '五翻淨：目前以 kp-inline 腰斬 uGAP19-1 句中'),
        ('kp-nicao-1164', 'uGAP19-1-7', '二問答顯過(問比)'),
        ('kp-nicao-1168', 'uGAP19-4-4', '二對器以明'),
        ('kp-nicao-1169', 'uGAP19-4-8', '三約人雜辨'),
        ('kp-nicao-1170', 'uGAP19-4-11', '二自煮'),
        ('kp-nicao-1172', 'uGAP19-4-13', '四內煮'),
        ('kp-nicao-1177', 'u600-5', '二淨一通成'),
        ('kp-nicao-1178', 'u600-9', '三問答種相'),
        ('kp-nicao-1182', 'u603', '二別釋：目前置於 u602「此篇大門有六」前'),
        ('kp-nicao-1183', 'u603', '初藥體：同上'),
        ('kp-nicao-1186', 'u603-5', '三七日'),
        ('kp-nicao-1190', 'u604-2', '二合釋(初手)'),
        ('kp-nicao-1194', 'u607-2', '三七日(三受)'),
        ('kp-nicao-1198', 'u611-2', '二開忘非觸(初若)'),
        ('kp-nicao-1204', 'uGAP20-1', '二別解：目前置於 u615「此篇大門有十一」前'),
        ('kp-nicao-1205', 'uGAP20-1', '初簡請：同上'),
        ('kp-nicao-1216', 'uGAP20-1-10', '二離明：審查建議 uGAP20-1-10 或 -11，請人工定'),
        ('kp-nicao-1217', 'uGAP20-1-10', '初寺上：同上'),
        ('kp-nicao-1218', 'uGAP20-1-10', '初約人別分：同上'),
        ('kp-nicao-1226', 'u616-8', '三佐給請家(僧祇)'),
        ('kp-nicao-1256', None, '五食時離過：以 kp-inline 塞在 uGAP21-1-16 句中，建議拆段改區塊標題'),
        ('kp-nicao-1260', 'u623-2', '二兩食隨明(此律粥)'),
        ('kp-nicao-1261', 'u623-2', '初小食(此律粥)'),
        ('kp-nicao-1262', 'u623-4', '二大食(此律若)'),
        ('kp-nicao-1267', 'u627', '二列釋：目前置於 u626「此篇大門有二」前'),
        ('kp-nicao-1268', 'u627', '初入寺：同上'),
        ('kp-nicao-1275', 'uGAP22-1-4', '初向奉行住法(僧祇云頭)：目前堆在 uGAP22-1 前'),
        ('kp-nicao-1276', 'uGAP22-1-4', '同上'),
        ('kp-nicao-1277', 'uGAP22-1-10', '二離非坐臥法(僧祇云不)'),
        ('kp-nicao-1278', 'uGAP22-1-17', '二策勤三業(母論)：目前誤配 uGAP22-1-7 的《母論》'),
        ('kp-nicao-1282', 'uGAP23-1', '第一波：整組晚 6 段'),
        ('kp-nicao-1283', 'uGAP23-1', '同上'),
        ('kp-nicao-1284', 'uGAP23-1', '同上'),
        ('kp-nicao-1285', 'uGAP23-1-2', '第一懺'),
        ('kp-nicao-1286', 'uGAP23-1-2', '同上'),
        ('kp-nicao-1287', 'uGAP23-1-2', '同上'),
        ('kp-nicao-1288', 'uGAP23-1-7', '阿毗：維持原落點'),
        ('kp-nicao-1289', 'uGAP23-1-7', '同上'),
        ('kp-nicao-1296', 'u636-2', '二別明(一不)'),
        ('kp-nicao-1298', 'u637', '二僧殘：晚了 1 段'),
        ('kp-nicao-1299', 'u637', '初標章分別：晚了 1 段'),
        ('kp-nicao-1311', 'u648', '三告客(若行)'),
        ('kp-nicao-1329', 'u662-2', '初方便：目前 inline 塞在 u662 句中'),
        ('kp-nicao-1330', 'u662-2', '初牒章分敘：同上'),
        ('kp-nicao-1337', 'u664-2', '二獨頭'),
        ('kp-nicao-1338', 'u664-2', '初合明三品'),
        ('kp-nicao-1345', 'u666-2', '二別明(七)(如文)'),
        ('kp-nicao-1348', 'u678', '二一人法'),
        ('kp-nicao-1350', 'u680', '四二提：整組晚 2 段'),
        ('kp-nicao-1351', 'u680', '同上'),
        ('kp-nicao-1352', 'u680-2', '同上'),
        ('kp-nicao-1353', 'u680-2', '同上'),
        ('kp-nicao-1354', 'u680-2', '同上'),
        ('kp-nicao-1355', 'u681', '維持原落點'),
        ('kp-nicao-1356', 'u681', '維持原落點'),
        ('kp-nicao-1357', 'u681', '維持原落點'),
        ('kp-nicao-1370', 'u692', '四明告誡(懺主)'),
        ('kp-nicao-1384', 'u698', '三告誡責護(懺己)'),
        ('kp-nicao-1394', 'u705-6', '三問答'),
        ('kp-nicao-1418', 'u722-3', '三覆屍(五百)：目前 inline 塞在 u722-2 句中且早一句'),
        ('kp-nicao-1437', 'u729-4', '二分門隨位別解'),
        ('kp-nicao-1442', 'u730', '初絲麻毛綿：略早半句'),
        ('kp-nicao-1443', 'u730', '初褥氈繡綺：略早半句'),
        ('kp-nicao-1461', 'u737-4', '二亡別負貸(十誦)'),
        ('kp-nicao-1475', 'u740', '二依位別明'),
        ('kp-nicao-1476', 'u740', '初羯磨'),
        ('kp-nicao-1480', 'u740-2', '二集物普召(今之)'),
        ('kp-nicao-1490', 'u752-2', '二問答釋疑'),
        ('kp-nicao-1500', 'u768', '二列釋：目前置於 u767「此篇大門有八」前'),
        ('kp-nicao-1501', 'u768', '初僧物：同上'),
        ('kp-nicao-1506', 'u771', '四說法：目前 inline 錯插 u770 句中'),
        ('kp-nicao-1516', 'uGAP26-1-6', '四大小洗漱(五分)：目前 inline 塞 uGAP26-1-8'),
        ('kp-nicao-1519', 'uGAP26-1-16', '七履用嚴浴(僧祇)：目前誤配 uGAP26-1-12'),
        ('kp-nicao-1520', 'uGAP26-1-20', '八營主須宜(此律)：目前誤配 uGAP26-1-14'),
        ('kp-nicao-1523', None, '○三流通(三)：對應 X0724 結尾偈頌，目前從略／堆在 uGAP26-19 前，需決定補文或標缺'),
        ('kp-nicao-1524', None, '初申敬三寶(稽首)：同上'),
        ('kp-nicao-1525', None, '二敘往發今(自惟)／三紀年發願(蠶綠)：同上'),
    ],
    'yichao': [
        ('kp-yichao-129', None, '其餘 15 篇目錄科名全部 inline 塞在 uGAP04-4，且 kepan.html 標 u28，需人工重判'),
        ('kp-yichao-760', 'u54', '二第下隨釋：目前掉到 u54 之後堆在 uGAP12-1'),
        ('kp-yichao-761', 'u54', '初立時非時：同上'),
        ('kp-yichao-767', 'uGAP12-2', '二非時二種：與 766 堆在 uGAP12-1-2 前'),
        ('kp-yichao-769', 'uGAP12-3', '三作法有異'),
        ('kp-yichao-770', 'uGAP12-3-2', '初二種現前'),
        ('kp-yichao-771', 'uGAP12-3-2', '同上'),
        ('kp-yichao-772', 'uGAP12-3-2', '同上'),
        ('kp-yichao-780', 'uGAP12-3-9', '七科全擠在 uGAP12-3-7 前'),
        ('kp-yichao-781', 'uGAP12-3-9', '同上'),
        ('kp-yichao-782', 'uGAP12-3-9', '同上'),
        ('kp-yichao-783', 'uGAP12-3-11', '同上'),
        ('kp-yichao-784', 'uGAP12-3-13', '同上'),
        ('kp-yichao-791', 'uGAP12-13-2', '初檀越施'),
        ('kp-yichao-792', 'uGAP12-13-2', '初總分多位'),
        ('kp-yichao-800', 'uGAP12-13-8', '初用法不同'),
        ('kp-yichao-801', 'uGAP12-13-8', '初首師三法'),
        ('kp-yichao-817', 'uGAP12-13-20', '三十誦'),
        ('kp-yichao-823', 'uGAP12-13-24', '二亡比丘物'),
        ('kp-yichao-824', 'uGAP12-13-24', '初標章'),
        ('kp-yichao-826', 'uGAP12-13-25', '初僧法'),
        ('kp-yichao-827', 'uGAP12-13-25', '初正示'),
        ('kp-yichao-853', 'uGAP13-1-8', '堆在 uGAP13-1-7 前'),
        ('kp-yichao-854', 'uGAP13-1-8', '同上'),
        ('kp-yichao-855', 'uGAP13-1-10', '同上'),
        ('kp-yichao-860', 'uGAP13-1-15', '二釋妨'),
        ('kp-yichao-861', 'uGAP13-1-17', '三大妄'),
        ('kp-yichao-865', 'uGAP13-1-19', '初自作教人：應移至段首，目前插段中'),
        ('kp-yichao-872', 'uGAP13-1-23', '八科全堆在 uGAP13-1-22 前'),
        ('kp-yichao-873', 'uGAP13-1-23', '同上'),
        ('kp-yichao-874', 'uGAP13-1-23', '同上'),
        ('kp-yichao-875', 'uGAP13-1-24', '同上'),
        ('kp-yichao-876', 'uGAP13-1-26', '同上'),
        ('kp-yichao-877', 'uGAP13-1-26', '同上'),
        ('kp-yichao-878', 'uGAP13-1-30', '同上'),
        ('kp-yichao-879', 'uGAP13-1-32', '同上'),
        ('kp-yichao-884', 'uGAP13-5-2', '初錯誤：插在段尾，應移至段首'),
        ('kp-yichao-885', 'uGAP13-5-2', '初略分二義：同上'),
        ('kp-yichao-888', 'uGAP13-5-4', '二盜'),
        ('kp-yichao-889', 'uGAP13-5-4', '初漫心'),
        ('kp-yichao-898', 'uGAP13-5-11', '三釋妨'),
        ('kp-yichao-899', 'uGAP13-7', '四妄整組'),
        ('kp-yichao-900', 'uGAP13-7', '同上'),
        ('kp-yichao-902', 'uGAP13-7-3', '同上'),
        ('kp-yichao-912', 'uGAP13-7-10', '二引首解'),
        ('kp-yichao-918', 'uGAP13-7-13', '堆在 uGAP13-7-12 前'),
        ('kp-yichao-919', 'uGAP13-7-15', '同上'),
        ('kp-yichao-920', 'uGAP13-7-15', '同上'),
        ('kp-yichao-921', 'uGAP13-7-17', '同上'),
        ('kp-yichao-925', 'uGAP13-7-21', '堆在 uGAP13-7-19 前'),
        ('kp-yichao-926', 'uGAP13-7-23', '同上'),
        ('kp-yichao-927', 'uGAP13-7-24', '同上'),
        ('kp-yichao-935', 'uGAP13-11-4', '堆在 uGAP13-11-5 前'),
        ('kp-yichao-936', 'uGAP13-11-4', '同上'),
        ('kp-yichao-944', 'uGAP13-12-3', '堆在 uGAP13-12-2 前'),
        ('kp-yichao-945', 'uGAP13-12-3', '同上'),
        ('kp-yichao-946', 'uGAP13-12-4', '同上'),
        ('kp-yichao-955', 'uGAP13-14-2', '二背下隨釋：滑過 uGAP13-14-2'),
        ('kp-yichao-956', 'uGAP13-14-2', '初婬'),
        ('kp-yichao-957', 'uGAP13-14-2', '初對五八不同'),
        ('kp-yichao-971', 'uGAP13-14-8-2', '堆在 uGAP13-14-6 前'),
        ('kp-yichao-975', 'uGAP13-14-13', '五問下簡境想整組堆在 uGAP13-14-16'),
        ('kp-yichao-976', 'uGAP13-14-13', '同上'),
        ('kp-yichao-977', 'uGAP13-14-13', '同上'),
        ('kp-yichao-978', 'uGAP13-14-14', '同上'),
        ('kp-yichao-979', 'uGAP13-14-15', '同上'),
        ('kp-yichao-980', 'uGAP13-14-16', '同上'),
        ('kp-yichao-981', 'uGAP13-14-17', '同上'),
        ('kp-yichao-984', 'uGAP13-14-18', '九科全堆在 uGAP13-14-24'),
        ('kp-yichao-985', 'uGAP13-14-18', '同上'),
        ('kp-yichao-986', 'uGAP13-14-19', '同上'),
        ('kp-yichao-987', 'uGAP13-14-21', '同上'),
        ('kp-yichao-988', 'uGAP13-14-21', '同上'),
        ('kp-yichao-989', 'uGAP13-14-21-2', '同上'),
        ('kp-yichao-990', 'uGAP13-14-22', '同上'),
        ('kp-yichao-991', 'uGAP13-14-24', '同上'),
        ('kp-yichao-992', 'uGAP13-14-24', '同上'),
        ('kp-yichao-1005', 'uGAP13-14-32', '全堆在 uGAP13-14-31-2'),
        ('kp-yichao-1006', 'uGAP13-14-32', '同上'),
        ('kp-yichao-1007', 'uGAP13-14-32', '同上'),
        ('kp-yichao-1008', 'uGAP13-14-33', '同上'),
        ('kp-yichao-1009', 'uGAP13-14-34', '同上'),
        ('kp-yichao-1010', 'uGAP13-21', '四問獨安自言：掉到 uGAP13-21 之後，應移至其前'),
        ('kp-yichao-1186', 'uGAP15-1-2', '堆在 uGAP15-1-2 前（第 10 篇 1206–1212 順序錯亂）'),
        ('kp-yichao-1209', 'u65-4', '初引婆論難'),
        ('kp-yichao-1210', 'u65-5', '二舉立治難'),
        ('kp-yichao-1227', 'uGAP16-1-10', '二問治人差別：6 科全堆在 uGAP16-1-12 前'),
        ('kp-yichao-1228', 'uGAP16-1-10', '同上'),
        ('kp-yichao-1229', 'uGAP16-1-10', '同上'),
        ('kp-yichao-1230', 'uGAP16-1-10', '同上'),
        ('kp-yichao-1231', 'uGAP16-1-10', '同上'),
        ('kp-yichao-1232', 'uGAP16-1-10', '同上'),
        ('kp-yichao-1281', 'uGAP17-1-27', '堆在 uGAP17-13'),
        ('kp-yichao-1282', 'uGAP17-1-27', '初難鉢藥：同上'),
        ('kp-yichao-1304', 'u70', '四重犯輕重：文在科前（u70 在其前）'),
        ('kp-yichao-1340', 'u72', '七僧尼不同：文在科前'),
        ('kp-yichao-1367', None, '7 科整組堆在同段前（第 11 篇），需逐科人工判'),
        ('kp-yichao-1381', None, '6 科整組堆在同段前；「二釋疑 1380」原典有而正文漏列'),
        ('kp-yichao-1390', None, '6 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1403', None, '7 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1412', None, '8 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1420', 'u79-2', '十一又下制前有無：被提前塞到 u77-2 前'),
        ('kp-yichao-1421', 'u80', '十二緣開數日：同上'),
        ('kp-yichao-1427', None, '7 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1436', None, '5 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1447', None, '6 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1458', None, '5 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1468', 'u88', '18 個 inline 塞在 u87-3 句中，导致 u88–u93-3 無科'),
        ('kp-yichao-1484', None, '初約義釋通：原典有而正文／側欄漏列'),
        ('kp-yichao-1493', 'u96', '4 個 inline 腰斬 u96-2 答文'),
        ('kp-yichao-1494', 'u96', '同上'),
        ('kp-yichao-1496', 'u97', '同上'),
        ('kp-yichao-1508', None, '7 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1515', None, '7 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1529', None, '5 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1539', None, '5 科整組堆在同段前，需逐科人工判'),
        ('kp-yichao-1573', 'uGAP20', '三持犯方軌：文在科前'),
        ('kp-yichao-1621', 'u110', '五沙彌任運：文在科前'),
        ('kp-yichao-1634', 'u111-2', '12 科堆在 u114 前'),
        ('kp-yichao-1646', 'u115', '12 科堆在 u116-3 前'),
        ('kp-yichao-1658', 'u117-2', '21 科全堆在 u117-2 前，實際跨 u117-2～u127'),
        ('kp-yichao-1679', 'u128-2', '塞在 u128-2 句中腰斬問答'),
        ('kp-yichao-1682', 'u128-3', '10 科堆在 u128-3 前'),
        ('kp-yichao-1713', 'uGAP21-13', '14 科全堆在 u134-4 前'),
        ('kp-yichao-1730', 'u135', '塞在 u135 句中腰斬一句'),
        ('kp-yichao-1743', None, '十九種開緣：底本歧義，實為「十、九種開緣」，需人工確認'),
        ('kp-yichao-1774', 'u148', '9 科堆在 u148-2 前'),
        ('kp-yichao-1782', 'u149', '同上'),
        ('kp-yichao-1808', 'uGAP22-10', '塞在 uGAP22-10 句中'),
        ('kp-yichao-1810', 'uGAP22-11', '二五分：同上'),
        ('kp-yichao-1819', 'u156', '塞在 u156 句中'),
        ('kp-yichao-1820', 'u156', '同上'),
        ('kp-yichao-1844', 'u166-3', '堆在同段前'),
        ('kp-yichao-1849', 'u166-6', '同上'),
        ('kp-yichao-1860', 'u168-2', '同上'),
        ('kp-yichao-1873', 'u169-6', '同上'),
        ('kp-yichao-1882', 'u171-4', '同上'),
        ('kp-yichao-1884', 'u171-5', '同上'),
        ('kp-yichao-1898', 'u173-4', '同上'),
        ('kp-yichao-1906', 'u174-2', '同上'),
        ('kp-yichao-1921', 'u176-8', '5 科堆在同段前'),
        ('kp-yichao-1926', 'uGAP23', '二定證異：文在科前'),
        ('kp-yichao-1937', 'uGAP23-9', '11 科全堆在 uGAP23-15 前，跳過 uGAP23-9～14'),
        ('kp-yichao-1947', 'uGAP23-14', '同上'),
        ('kp-yichao-1961', 'u177-9', '5 科堆在同段前'),
        ('kp-yichao-1972', 'u178-5', '6 科 inline 塞在 u178-6 句中'),
        ('kp-yichao-1997', 'uGAP24-1', '六藥病相當：文在科前'),
        ('kp-yichao-2003', 'uGAP24-1-3', '6 科堆在 uGAP24-1-6'),
        ('kp-yichao-2010', 'uGAP24-1-8', '6 科堆在 uGAP24-1-10'),
        ('kp-yichao-2024', 'uGAP24-11-3', '覓諍 10 科掉進犯諍區，整組晚 12 段'),
        ('kp-yichao-2034', 'uGAP24-11-7', '三犯諍～2039 被往後推'),
        ('kp-yichao-2061', 'uGAP25-8', '8 科全堆在 uGAP25-11 前'),
        ('kp-yichao-2069', 'uGAP25-13', '同上'),
        ('kp-yichao-2076', 'u181-2', '同上'),
        ('kp-yichao-2085', 'u182-2', '同上'),
        ('kp-yichao-2089', 'u182-5', '同上'),
        ('kp-yichao-2094', 'u182-8', '同上'),
        ('kp-yichao-2097', 'u182-10', '同上'),
        ('kp-yichao-2098', 'u182-11', '5 科堆在 u182-13 前'),
        ('kp-yichao-2123', 'u184-2', '同上'),
    ],
}


def split_reply(reply_path, out_root):
    """把整本回覆 AA.txt 依代號拆成各書回覆資料夾，供 apply_kepan_split_match.py 驗收。

    僅拆出合法四欄行；REMOVE／MISSING 等特殊標註不直接寫入定稿，列出供人工覆核。
    """
    import re
    line_re = re.compile(r'^(\S+)\s*\|\s*P(\d+)\s*\|\s*([^|]+?)\s*\|\s*(.+?)\s*$')
    by_aid = {aid: book for book, items in AUDIT.items() for aid, _t, _n in items}
    got = {book: [] for book in AUDIT}
    special = []
    skipped_aids = set()
    for ln, raw in enumerate(io.open(reply_path, encoding='utf-8'), 1):
        s = raw.strip()
        if not s or s.startswith(('#', '-', '*', '=', '---')):
            continue
        m = line_re.match(s)
        if not m:
            sm = re.match(r'^(\S+)\s*\|\s*(REMOVE|MISSING|NO_SPLIT)\b', s)
            if sm and sm.group(1) in by_aid:
                special.append((ln, s))
                skipped_aids.add(sm.group(1))
            continue
        aid = m.group(1)
        if aid not in by_aid:
            continue
        got[by_aid[aid]].append(s)
    for book, lines in got.items():
        d = os.path.join(out_root, 'reply_' + book)
        os.makedirs(d, exist_ok=True)
        io.open(os.path.join(d, 'AA.txt'), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines) + '\n')
        print('%s 回覆：%d 條 → %s' % (book, len(lines), os.path.join(d, 'AA.txt')))
    io.open(os.path.join(out_root, 'special_aids.json'), 'w', encoding='utf-8', newline='\n').write(
        json.dumps(sorted(skipped_aids), ensure_ascii=False, indent=1) + '\n')
    if special:
        print('特殊標註（不自動寫入，需人工覆核）：%d 條' % len(special))
        for ln, s in special[:20]:
            print('  %d: %s' % (ln, s))


def main():
    import argparse
    import datetime
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='重新人工判材料_20270102')
    ap.add_argument('--manifest', action='store_true',
                    help='另產子集 manifest_<book>.json 供 apply_kepan_split_match.py 驗收')
    ap.add_argument('--split-reply', default='',
                    help='把整本回覆 txt 依代號拆成各書 reply_<book>/AA.txt')
    a = ap.parse_args()
    out_root = os.path.join(B, a.out)
    os.makedirs(out_root, exist_ok=True)
    if a.split_reply:
        split_reply(os.path.join(B, a.split_reply) if not os.path.isabs(a.split_reply)
                    else a.split_reply, out_root)
    sp_path = os.path.join(out_root, 'special_aids.json')
    skipped_aids = set(json.load(io.open(sp_path, encoding='utf-8'))) if os.path.exists(sp_path) else set()

    for book, items in AUDIT.items():
        cfg = MK.BOOKS[book]
        han_index = MK.load_jsonl_segments(book)
        align = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_align.json'), encoding='utf-8'))
        by_aid = {r['_aid']: r for r in align}
        kepan_json = json.load(io.open(os.path.join(B, '定稿', book + '_kepan.json'), encoding='utf-8'))
        ov_path = os.path.join(B, '定稿', book + '_kepan_overrides.json')
        overrides = json.load(io.open(ov_path, encoding='utf-8')) if os.path.exists(ov_path) else {}
        post_clamp_paths = {k for k, v in overrides.items() if v.get('post_clamp')}
        all_kp, _excl, _nsyn = MK.flatten_kepan_tree(book, kepan_json, align, overrides)
        kp_by_aid = {r['_aid']: r for r in all_kp}
        # 逐篇載入 pairs，建立 u 錨點 → pair 查表
        last_pos_ref = [(-1, -1)]
        pairs_by_stem = {}
        anchor2pair = {}
        for ci in range(1, cfg['chapters'] + 1):
            stem = 'p%03d' % ci
            pairs, _unm = MK.load_chapter_pairs(book, cfg, stem, han_index, last_pos_ref)
            pairs_by_stem[stem] = pairs
            for p in pairs:
                if p['html_id']:
                    anchor2pair[p['html_id']] = p

        by_stem = {}
        missing = []
        for aid, target, note in items:
            r = kp_by_aid.get(aid) or by_aid.get(aid)
            if not r:
                missing.append(aid)
                continue
            stem = r['stem']
            by_stem.setdefault(stem, []).append((r, target, note))
        if missing:
            print('WARN %s 找不到科判：%s' % (book, missing))

        stem_dir = os.path.join(out_root, book)
        os.makedirs(stem_dir, exist_ok=True)
        for fn in os.listdir(stem_dir):
            if fn.endswith('.txt'):
                os.remove(os.path.join(stem_dir, fn))
        for stem in sorted(by_stem):
            rows = by_stem[stem]
            pairs = pairs_by_stem[stem]
            lines = [
                '請將下方【待重判科判】逐條重新對齊到【相關正文段落】，反覆確認語義無誤後照四欄格式輸出。',
                '格式：代號 | P段號 | 原文起首片語 | 白話起首片語',
                '落在段首填 HEAD | HEAD；落在段中填原文／白話各自的 4～10 字起首片語（均以句首為準）；'
                '白話無句界時第 4 欄填 NO_SPLIT；`#` 行是審查建議，輸出時忽略。',
                '',
                '=== 【待重判科判】（共 %d 科，依科判樹順序） ===' % len(rows),
            ]
            ordered = sorted(rows, key=lambda x: (
                kp_by_aid[x[0]['_aid']]['path'] if x[0]['_aid'] in kp_by_aid else x[0]['path']))
            # 只輸出「目前落點／建議落點」及其前後各一段，不整篇抄錄
            needed = set()
            for r, target, _note in ordered:
                cur = by_aid.get(r['_aid'])
                if cur:
                    needed.add(int(cur['ord']))
                tgt = anchor2pair.get(target) if target else None
                if tgt:
                    needed.add(int(tgt['ord']))
            show = set()
            for o in needed:
                for d in (-1, 0, 1):
                    if 0 <= o + d < len(pairs):
                        show.add(o + d)
            for r, target, note in ordered:
                lines.append('[%s] %s' % (r['_aid'], r['t']))
                cur = by_aid.get(r['_aid'])
                cur_s = ('目前 P%04d' % cur['ord']) if cur else '目前未對位'
                tgt = anchor2pair.get(target) if target else None
                tgt_s = ('；審查建議 %s → P%04d' % (target, tgt['ord'])) if tgt else (
                    '；審查建議 %s（未能對應段落，請人工判）' % target if target else '；需人工判')
                lines.append('# %s：%s%s%s' % (r['_aid'], cur_s, tgt_s,
                                               ('；' + note) if note else ''))
            lines.append('')
            lines.append('=== 【相關正文段落】（共 %d 段，P 編號即篇內真實段號） ===' % len(show))
            for o in sorted(show):
                p = pairs[o]
                lines.append('[P%04d]%s' % (p['ord'], ('（' + p['html_id'] + '）') if p['html_id'] else ''))
                lines.append('原文：%s' % p['source'].replace('\n', ' '))
                lines.append('白話：%s' % p['translation'].replace('\n', ' '))
                lines.append('')
            io.open(os.path.join(stem_dir, stem + '.txt'), 'w', encoding='utf-8', newline='\n').write(
                '\n'.join(lines).rstrip() + '\n')
        print('%s：%d 科、%d 個篇檔 → %s' % (book, len(items), len(by_stem), stem_dir))
        if a.manifest:
            batches = []
            for stem in sorted(by_stem):
                rows = [(r, t, n) for r, t, n in by_stem[stem] if r['_aid'] not in skipped_aids]
                if not rows:
                    continue
                pairs = pairs_by_stem[stem]
                batches.append({
                    'file': stem + '.txt',
                    'stem': stem,
                    'part': 1,
                    'total_parts': 1,
                    'aids': [r['_aid'] for r, _t, _n in rows],
                    'post_clamp_aids': [
                        r['_aid'] for r, _t, _n in rows if r['path'] in post_clamp_paths],
                    'pairs': [
                        {
                            'ord': p['ord'], 'stem': p['stem'], 'html_ord': p['html_ord'],
                            'html_id': p['html_id'], 'row_key': p['row_key'],
                            'seg_idx': p['seg_idx'], 'src_sha1': p['src_sha1'],
                            'tr_sha1': p['tr_sha1'], 'overlap': False,
                        }
                        for p in pairs
                    ],
                })
            mf = {
                'book': book, 'mode': 'per_stem_subset',
                'date': datetime.date.today().isoformat(),
                'total_batches': len(batches), 'total_aids': len(items),
                'batches': batches,
            }
            mf_path = os.path.join(out_root, 'manifest_%s.json' % book)
            io.open(mf_path, 'w', encoding='utf-8', newline='\n').write(
                json.dumps(mf, ensure_ascii=False, indent=1) + '\n')
            print('  manifest → %s（%d 批、%d 科）' % (mf_path, len(batches), len(items)))


if __name__ == '__main__':
    main()
