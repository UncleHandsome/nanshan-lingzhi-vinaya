# -*- coding: utf-8 -*-
"""補齊前面二十幾輪 REVIEW 中尚未落地的高確定性按語。
只改 translation（row + segments 同步），不改 source / display_source。
"""
from pathlib import Path
import json

FIXES = [
    # (book, key, old, new, 說明)
    (
        'jieshu', '09a_卷二下之二_0025',
        '其餘的，如圖相（戒相圖表）中一一列示。',
        '其餘的，如圖相（戒相圖表）中一一列示。\n\n'
        '（按：此「九十三戒」可與前條校註相互印證——淫 26＋盜 16＋殺 11＋妄 40＝93；'
        '故前條底本「十二戒」當作「十一戒」。）',
        '九十三戒算術按語（batch16/batch17）',
    ),
    (
        'jieshu', '15a_卷三下之三_0033',
        '回答中，「開限說淨」，指的就是十天的期限。',
        '回答中，「開限說淨」，指的就是十天的期限。\n\n'
        '（按：迦提月有新舊譯之別：南山依舊譯，自恣後七月十六日至八月十五日；'
        '玄奘、義淨新譯則五月十六日入前安居，八月十六日至九月十五日。'
        '前文並列兩說，係存新舊異譯，非前後矛盾。）',
        '迦提月新舊譯之別按語（batch04）',
    ),
    (
        'jieshu', '15d_卷三下之三_0023',
        '（按：此明閏月求衣、用衣之限；印度置閏之法與中土不同，今仍依論說。）',
        '（按：此明閏月求衣、用衣之限。「閏四月者，前四月十六日用」者，'
        '以結夏安居例從四月十六日為始，故雖值閏四月，仍取前四月十六日，'
        '與平時四月一日受用不同；印度置閏之法與中土不同，今仍依論說。）',
        '閏四月前四月十六日用按語（batch08/new04）',
    ),
    (
        'yeshu', '18a_卷四之一_0030',
        '所以稱為「口食」。',
        '所以稱為「口食」。\n\n'
        '（按：此處「五邪」係道宣依《大智度論》所立之名目，'
        '與通行五邪命（詐現異相、自說功能、占相吉凶、高聲現威、說所得利以動人心）不同，'
        '讀者宜辨。）',
        '五邪命與通說不同按語（batch14/new07）',
    ),
    (
        'yeshu', '18b_卷四之一_0068',
        '此後就不知他的下落了。',
        '此後就不知他的下落了。'
        '（按：據《高僧傳》，佛陀耶舍返罽賓後，仍曾託商客寄《虛空藏經》至涼州，'
        '並非全然不知所終；此係元照就譯事初畢時而言。）',
        '佛陀耶舍下落按語（batch15）',
    ),
    (
        'yeshu', '10a_卷二之四_0027',
        '經中說「示現三毒以及邪見等」，正是這個意思。',
        '經中說「示現三毒以及邪見等」，正是這個意思。\n\n'
        '（按：底本作「囚殺父母，造二逆業」。南山律注家（如《含注戒本疏》《行宗記》卷二）'
        '論阿闍世「二逆」，引《大般涅槃經》卷三十三作「一、殺父王，二、殺須陀洹'
        '（頻婆娑羅王證果）」，罪兼二重，並依《俱舍論》「依止一故」判實唯殺父一逆；'
        '「殺父害母，造於二逆」則出《觀無量壽佛經》注疏系統，指害母加行，依律未成殺母逆。'
        '二說典故不同，讀者宜辨。）',
        '阿闍世二逆按語（batch12/new06，依 batch20/new10 更正）',
    ),
    (
        'zhichi', '13967',
        '兩位尊者都受到佛陀的呵責',
        '兩位尊者都受到佛陀的呵責'
        '（按：此公案實出《維摩詰所說經·弟子品》，係維摩詰居士所呵；'
        '元照係約舉而誤署《首楞嚴》，讀者宜辨。）',
        '首楞嚴公案出處按語（batch25）',
    ),
    (
        'xingshichao', '531',
        '犯重罪懺悔留團的學悔沙彌',
        '犯重罪懺悔留團的學悔沙彌（此指犯重罪後懺悔、留團修學的比丘，'
        '並非一般受十戒的小沙彌）',
        '學悔沙彌首見簡註（new48）',
    ),
]


def main():
    for book, key, old, new, desc in FIXES:
        path = Path('定稿', book + '.jsonl')
        lines = path.read_text(encoding='utf-8').splitlines()
        hits = [i for i, ln in enumerate(lines)
                if ln.strip() and json.loads(ln).get('key') == key]
        if len(hits) != 1:
            raise SystemExit('%s %s 命中 %d 列，應為 1' % (book, key, len(hits)))
        i = hits[0]
        obj = json.loads(lines[i])
        # 幂等：若新按語已經存在，跳過（避免重複執行造成重複插入）
        cur = (obj.get('translation') or '') + '\n' + '\n'.join(
            s.get('translation') or '' for s in (obj.get('segments') or []))
        probe = new[len(old):] if new.startswith(old) else new
        if probe and probe in cur:
            print('已跳過（按語已存在）：%s %s — %s' % (book, key, desc))
            continue
        n = 0
        t = obj.get('translation') or ''
        if old in t:
            obj['translation'] = t.replace(old, new, 1)
            n += 1
        for seg in (obj.get('segments') or []):
            st = seg.get('translation') or ''
            if old in st:
                seg['translation'] = st.replace(old, new, 1)
                n += 1
        if n != 2:
            raise SystemExit('%s %s 替換次數 %d，應為 2（%s）' % (book, key, n, desc))
        lines[i] = json.dumps(obj, ensure_ascii=False)
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        print('已補：%s %s — %s（row+segment 各 1）' % (book, key, desc))


if __name__ == '__main__':
    main()
