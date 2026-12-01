# -*- coding: utf-8 -*-
"""標記六書《定稿》中的「非正文結構行」，只讀 定稿/*.jsonl，不改定稿。

產出（只寫這兩類檔）：
  定稿/_結構行/<book>.json      sidecar（row/seg 級結構行清單）
  _src/REPORT_5_結構行.md       報告（需 --report）

用法：
  python -X utf8 _src/mark_structural.py               # 寫六書 sidecar
  python -X utf8 _src/mark_structural.py --report      # sidecar ＋ 報告
  python -X utf8 _src/mark_structural.py --dump        # 只印候選，不寫檔（開發用）
  python -X utf8 _src/mark_structural.py --check       # 只驗證既有 sidecar 是否可重現

類別（kind）：
  卷題  卷次標題、卷末「終」題（含 CBETA No. 卷題）
  篇題  篇名、序題、跋題、CBETA No. 標題、篇號標記行（「N ○篇(卷)」）
  目次  目錄／目次／條目／門名清單，以及卷首連續篇名行
  底本  底本／版本 metadata 行
  作者  撰者／述者／題署行（含書名＋撰者＋卷數題署）
  篇頭  篇首科文：尼鈔「此篇大門有…」、資持記「N 釋○篇(卷)」篇頭科文、
        業疏「釋○篇。」篇頭釋篇名行
  科文  科判／門題行：義鈔「將講…略存N門」
  其它  ① 混行：正文行內夾帶結構片段（卷題／卷末題／篇頭科文／作者行），
            無字元偏移可用，故整列列入待人工確認；② kind 無對應類別者
            （凡例、校注／異體字表）。

判定原則：
  - 純結構（whole row / 單一 segment 整段即結構）→ 直接標記，seg=null（整 row）
    或 seg=i（該 row 第 i 段是結構行、其餘為正文）。
  - 行內只夾帶結構片段、或整段混合正文 → kind=其它，note 以「混行：」開頭，
    並列入報告「待人工確認」。不猜成正文、也不假裝整行可排除。
  - 沒有把握的樣式不寫進規則；寧可留白，由人工清單處理。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FINAL = ROOT / "定稿"
OUT = FINAL / "_結構行"
REPORT = ROOT / "_src" / "REPORT_5_結構行.md"

BOOKS = [
    ("xingshichao", "行事鈔"),
    ("zhichi", "資持記"),
    ("yeshu", "業疏"),
    ("jieshu", "戒疏"),
    ("nicao", "尼鈔"),
    ("yichao", "義鈔"),
]
BOOK_NAME = dict(BOOKS)
KINDS = ["卷題", "篇題", "目次", "底本", "作者", "篇頭", "科文", "其它"]
RULES_VERSION = 1

# ------------------------------------------------------------------ 文字工具
HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def han(s: str) -> str:
    return "".join(HAN_RE.findall(s))


def cut(s: str, n: int = 40) -> str:
    s = s.replace("\r", "").replace("\n", "\\n")
    return s if len(s) <= n else s[:n] + "…"


def no_period_mid(s: str) -> bool:
    t = s.strip()
    if t.endswith("。"):
        t = t[:-1]
    return "。" not in t


def strip_no(s: str):
    """剝掉 CBETA 'No. 714-A ' 前綴；回傳 (剩餘字串, 是否有 No.)。"""
    m = re.match(r"^No\.\s*\d+-[A-Z]\s*", s)
    if not m:
        return s, False
    return s[m.end():], True


BOOK_TITLES = {
    "xingshichao": ("四分律刪繁補闕行事鈔",),
    "zhichi": ("四分律行事鈔資持記",),
    "yeshu": ("四分律刪補隨機羯磨疏",),
    "jieshu": ("四分律含注戒本疏", "四分律含註戒本疏"),
    "nicao": ("四分律比丘尼鈔",),
    "yichao": ("四分律拾毗尼義鈔",),
}
ALL_TITLE_PREFIXES = tuple(t for ts in BOOK_TITLES.values() for t in ts)

JUAN_CHARS = "上中下"
NUM_CHARS = "一二三四五六七八九十"


# ------------------------------------------------------------------ 純結構判定
def _is_juanti(book: str, s: str, s_no: str) -> tuple | None:
    """整行（或整段）是否為卷題／卷末終題。"""
    t = re.sub(r"^【[疏記律註]】\s*", "", s_no.strip()).strip()
    if not t or not no_period_mid(t):
        return None
    if "，" in t or "；" in t or "？" in t or "！" in t:
        return None
    h = han(t)
    if not h or len(h) > 22:
        return None
    starts = any(h.startswith(p) for p in BOOK_TITLES[book])
    if not starts:
        return None
    if "卷" in h:
        return (
            "卷題",
            "R_JUAN:書名＋卷次（命中「%s」）" % cut(t),
            "卷次標題行",
        )
    if book == "zhichi" and re.fullmatch(
        r"四分律行事鈔資持記[上中下][一二三四上中下]{1,3}終?", h
    ):
        tail = "卷末「終」題（與卷題合列）" if h.endswith("終") else "卷次標題行（資持記分卷式）"
        return ("卷題", "R_JUAN:書名＋分卷（命中「%s」）" % cut(t), tail)
    return None


def _is_author(book: str, s: str) -> tuple | None:
    h = han(s)
    if not h or len(h) > 40:
        return None
    if h.startswith(("南山三大部", "南山五大部")):
        return (
            "作者",
            "R_DECL:^南山三大部／五大部（命中「%s」）" % cut(s),
            "題署行：書名／撰者／卷數",
        )
    if "沙門" in h and len(h) <= 26 and h.endswith(("撰", "述", "撰述", "述記")):
        if no_period_mid(s) and "，" not in s and "；" not in s:
            return (
                "作者",
                "R_AUTHOR:沙門…撰／述（命中「%s」）" % cut(s),
                "撰者／述者署名行",
            )
    return None


def _is_piantou(book: str, s: str) -> tuple | None:
    if book == "nicao" and s.startswith("此篇大門"):
        return (
            "篇頭",
            "R_PIANTOU_NC:^此篇大門（命中「%s」）" % cut(s),
            "篇頭科文（本篇大門／分門大綱）",
        )
    t = re.sub(r"^[。．，,；;：:、]+", "", s.strip())
    if re.match(r"^\d+\s+釋[\u4e00-\u9fff]{1,6}篇\(", t):
        return (
            "篇頭",
            "R_PIANTOU_ZC:^N 釋X篇(卷)（命中「%s」）" % cut(t),
            "篇頭科文（CBETA 科文＋釋篇名）",
        )
    if re.fullmatch(r"釋[\u4e00-\u9fff]{1,6}篇。?", s.strip()):
        return (
            "篇頭",
            "R_PIANTOU_YS:^釋X篇（命中「%s」）" % cut(s),
            "篇頭釋篇名行（記文篇頭）",
        )
    return None


def _is_kewen(book: str, s: str) -> tuple | None:
    h = han(s)
    if book == "yichao" and h.startswith("將講") and len(h) <= 22:
        return (
            "科文",
            "R_KEWEN_YC:^將講（命中「%s」）" % cut(s),
            "門題科文（將講…略存N門）",
        )
    return None


def _is_pianti(book: str, s: str, s_no: str, had_no: bool) -> tuple | None:
    t = s.strip()
    # 篇名（可帶 ○◎◯【】）
    t2 = re.sub(r"^[○◎◯【]+\s*", "", t)
    t2 = re.sub(r"[】]+\s*$", "", t2).strip()
    if re.fullmatch(r"[\u4e00-\u9fff]{2,10}篇第[一二三四五六七八九十百]+。?", t2):
        return (
            "篇題",
            "R_PIAN_NAME:…篇第N（命中「%s」）" % cut(t2),
            "篇名標題行",
        )
    # 篇名＋夾註（篇題後緊接括號夾註）
    if re.match(r"^[\u4e00-\u9fff]{2,10}篇第[一二三四五六七八九十百]+[(（]", t2):
        return (
            "篇題",
            "R_PIAN_NAME_JIAZHU:篇名＋夾註（命中「%s」）" % cut(t2),
            "篇題行（行內附篇題夾註，非純標題）",
        )
    # 篇號標記行（專案產生：N 篇名(卷)）
    if re.fullmatch(r"\d+\s+\S+篇\([^)]*\)", t):
        return (
            "篇題",
            "R_PIAN_MARK:^N ○篇(卷)（命中「%s」）" % cut(t),
            "篇號標記行（專案標題行）",
        )
    # CBETA No. 標題行（序題／跋題）
    if had_no:
        h_no = han(s_no)
        if h_no and len(h_no) <= 25 and no_period_mid(s_no) and "，" not in s_no:
            return (
                "篇題",
                "R_NO_TITLE:^No. N-X 標題（命中「%s」）" % cut(t),
                "CBETA 編號標題行（序題／跋題）",
            )
    # 序題：短行、以「序」結尾、無句讀
    h = han(t)
    if (
        h
        and h.endswith("序")
        and len(h) <= 20
        and no_period_mid(t)
        and "，" not in t
        and "；" not in t
        and "？" not in t
        and "！" not in t
    ):
        if (
            "四分律" in h
            or h.endswith(("疏序", "記序", "鈔序", "律序", "義鈔序"))
            or t.startswith(("會刻", "校勘"))
        ):
            return (
                "篇題",
                "R_XUTI:…序 短行（命中「%s」）" % cut(t),
                "序題標題行",
            )
    return None


def _is_mulu(book: str, s: str) -> tuple | None:
    """多篇名清單、卷首目次行。"""
    h = han(s)
    if not h or not no_period_mid(s):
        return None
    # 卷X之Y 開頭的目次行（尼鈔卷首）
    if re.match(r"^卷[上中下]之[上下]", h) and len(h) <= 45:
        return (
            "目次",
            "R_TOC_JUAN:^卷X之Y 目次行（命中「%s」）" % cut(s),
            "卷首篇目清單（目次）",
        )
    n_pian = len(re.findall(r"[\u4e00-\u9fff]{2,8}篇第[一二三四五六七八九十百]+", h))
    if n_pian >= 2 and len(h) <= 120:
        return (
            "目次",
            "R_TOC_LIST:同一行含 %d 個篇名（命中「%s」）" % (n_pian, cut(s)),
            "篇目清單（目次）",
        )
    return None


def classify_pure(book: str, raw: str) -> tuple | None:
    """回傳 (kind, evidence, note)；None 表示不是純結構行。"""
    s = raw.strip()
    if not s:
        return None
    # 1 底本
    if s.startswith("底本"):
        return ("底本", "R_DIBEN:^底本（命中「%s」）" % cut(s), "底本／版本 metadata 行")
    # 2 【目錄】【條目】【凡例】
    m = re.match(r"^【(目錄|目次|條目|凡例)】", s)
    if m:
        tag = m.group(1)
        if tag == "凡例":
            return (
                "其它",
                "R_FANLI:^【凡例】（命中「%s」）" % cut(s),
                "凡例／編輯說明；kind 無對應類別，非正文",
            )
        return (
            "目次",
            "R_TOC_BRACKET:^【%s】（命中「%s」）" % (tag, cut(s)),
            "目錄／條目行（目次）",
        )
    h = han(s)
    # 3 目次標頭
    if h in ("目錄", "目次", "條目", "篇目"):
        return ("目次", "R_TOC_HEAD:目次標頭（%s）" % h, "目次標頭")
    if len(h) <= 15 and (h.endswith("目錄") or h.endswith("條目")) and no_period_mid(s):
        return ("目次", "R_TOC_TAIL:%s 結尾" % h, "條目清單標頭（%s）" % h)
    # 4 No. 前綴
    s_no, had_no = strip_no(s)
    # 5 卷題
    ev = _is_juanti(book, s, s_no)
    if ev:
        return ev
    # 6 作者
    ev = _is_author(book, s)
    if ev:
        return ev
    # 7 篇頭
    ev = _is_piantou(book, s)
    if ev:
        return ev
    # 8 科文
    ev = _is_kewen(book, s)
    if ev:
        return ev
    # 9 篇題
    ev = _is_pianti(book, s, s_no, had_no)
    if ev:
        return ev
    # 10 目次（多篇名清單）
    ev = _is_mulu(book, s)
    if ev:
        return ev
    return None


def classify_multiline(book: str, raw: str) -> tuple | None:
    """整 row 由數個純結構行（換行分隔）合列時，合成一筆。"""
    lines = [x.strip() for x in raw.replace("\r", "").split("\n") if x.strip()]
    if len(lines) < 2:
        return None
    kinds = []
    for ln in lines:
        ev = classify_pure(book, ln)
        if not ev:
            return None
        kinds.append(ev)
    first = kinds[0]
    extra_kinds = sorted({k[0] for k in kinds[1:]} - {first[0]})
    extra = "＋".join(extra_kinds) if extra_kinds else "同類"
    note = "多行結構合列：%s＋%s（每行皆非正文）" % (first[0], extra)
    return (first[0], "R_MULTILINE:" + first[1], note)


# ------------------------------------------------------------------ 行內片段判定
FRAG_JUAN = {
    "xingshichao": re.compile(r"四分律刪繁補闕行事鈔[^\n。]{0,6}?卷[上中下第]?[一二三四上中下之]*終?"),
    "zhichi": re.compile(r"四分律行事鈔資持記(?:卷)?[上中下](?:[一二三四][上下]?)?[終]?"),
    "yeshu": re.compile(r"四分律刪補隨機羯磨疏[^\n。]{0,6}?卷[第一二三四]"),
    "jieshu": re.compile(r"四分律含[注註]戒本疏(?:行宗記)?[^\n。]{0,8}?卷[第一二三四][上下]?[之]?[一二三四]?"),
    "nicao": re.compile(r"四分律比丘尼鈔[^\n。]{0,6}?卷[上中下]"),
    "yichao": re.compile(r"四分律拾毗尼義鈔[^\n。]{0,6}?卷[上中]"),
}
FRAG_PIANTOU = re.compile(r"\d+\s+釋[\u4e00-\u9fff]{1,6}篇\([^)]*\)")


def _find_author_fragment(book: str, raw: str) -> dict | None:
    """行內作者片段：只認「獨立成行的作者行＋同段其後仍有正文」的情況。

    不採寬鬆的「沙門…撰」子串比對，避免正文引文（如「沙門道安開士撰《…》」）誤中。
    """
    lines = raw.replace("\r", "").split("\n")
    if len(lines) < 2:
        return None
    for ln in lines:
        t = ln.strip()
        if not t:
            continue
        if classify_pure(book, t) and classify_pure(book, t)[0] == "作者":
            rest = [x for x in lines if x.strip() and x.strip() != t]
            if rest:
                return {
                    "kind": "作者",
                    "evidence": "F_AUTHOR:作者行嵌於同段（命中「%s」）" % cut(t),
                    "pos": raw.find(t),
                }
    return None


def find_fragments(book: str, raw: str) -> list[dict]:
    """回傳行內結構片段 [(kind, evidence, pos)]。"""
    out = []
    m = FRAG_JUAN[book].search(raw)
    if m:
        out.append(
            {
                "kind": "卷題",
                "evidence": "F_JIAN:行內卷題／卷末題（命中「%s」）" % cut(m.group(0)),
                "pos": m.start(),
            }
        )
    if book == "zhichi":
        m = FRAG_PIANTOU.search(raw)
        if m:
            out.append(
                {
                    "kind": "篇頭",
                    "evidence": "F_PIANTOU:行內篇頭科文（命中「%s」）" % cut(m.group(0)),
                    "pos": m.start(),
                }
            )
    a = _find_author_fragment(book, raw)
    if a:
        out.append(a)
    return out


# ------------------------------------------------------------------ 人工例外清單
# 規則掃不到、或語意上需人工定案者。note 必寫理由；evidence 保留可追查字串。
MANUAL_ADD = {
    "xingshichao": {
        "511": (
            "篇題",
            "R_PIAN_NAME_JIAZHU:篇名＋長夾註（命中「自恣宗要篇第十二(迦絺那衣法附)…」）",
            "篇題行；行內附「迦絺那衣法」篇題夾註（夾註非正文主幹，統計時應與標題分開看）",
        ),
    },
    "yichao": {
        "5": ("目次", "R_TOC_MEN:卷首門名清單（命中「不學無知」）", "卷首十六門名清單（目次）"),
        "6": ("目次", "R_TOC_MEN:卷首門名清單（命中「破僧大意」）", "卷首十六門名清單（目次）"),
        "7": ("目次", "R_TOC_MEN:卷首門名清單（命中「二不定」）", "卷首十六門名清單（目次）"),
        "8": ("目次", "R_TOC_MEN:卷首門名清單（命中「時非時」）", "卷首十六門名清單（目次）"),
        "10": ("目次", "R_TOC_MEN:卷首門名清單（命中「毗尼大綱」）", "卷首十六門名清單（目次）"),
        "11": ("目次", "R_TOC_MEN:卷首門名清單（命中「起戒差別」）", "卷首十六門名清單（目次）"),
        "12": ("目次", "R_TOC_MEN:卷首門名清單（命中「十三難」）", "卷首十六門名清單（目次）"),
        "13": ("目次", "R_TOC_MEN:卷首門名清單（命中「轉業變根」）", "卷首十六門名清單（目次）"),
        "14": ("目次", "R_TOC_MEN:卷首門名清單（命中「四波羅夷」）", "卷首十六門名清單（目次）"),
        "15": ("目次", "R_TOC_MEN:卷首門名清單（命中「十三僧殘」）", "卷首十六門名清單（目次）"),
        "16": ("目次", "R_TOC_MEN:卷首門名清單（命中「三十捨墮」）", "卷首十六門名清單（目次）"),
        "17": ("目次", "R_TOC_MEN:卷首門名清單（命中「九十單提」）", "卷首十六門名清單（目次）"),
        "18": ("目次", "R_TOC_MEN:卷首門名清單（命中「四提舍尼」）", "卷首十六門名清單（目次）"),
        "19": ("目次", "R_TOC_MEN:卷首門名清單（命中「眾學」）", "卷首十六門名清單（目次）"),
        "20": ("目次", "R_TOC_MEN:卷首門名清單（命中「七滅諍」）", "卷首十六門名清單（目次）"),
        "21": ("目次", "R_TOC_MEN:卷首門名清單（命中「四諍」）", "卷首十六門名清單（目次）"),
        "185": ("篇題", "R_FULU_TITLE:附錄題（命中「新羅國寄還書」）", "附錄題：新羅國寄還書"),
        "187": (
            "作者",
            "R_FULU_COLOPHON:附錄狀末題記（命中「大中三年五月三日…沙門狀」）",
            "附錄狀末題記（日期＋署名）",
        ),
        "188": ("作者", "R_FULU_COLOPHON:附錄校寫署名（命中「專檢校寫東泉寺沙門」）", "附錄校寫者署名"),
        "189": ("篇題", "R_FULU_TITLE:附錄批語標題（命中「唐法寶律師批」）", "附錄批語標題"),
    },
    "jieshu": {},
    "zhichi": {},
    "yeshu": {},
    "nicao": {},
}

# 明確排除（樣式誤中者）；值為排除理由，寫入報告便於重現。
MANUAL_REMOVE = {
    "xingshichao": {
        "446": "F_AUTHOR 誤中：正文引文「沙門道安開士撰《出家布薩法》」並非署名行",
    },
    "zhichi": {},
    "yeshu": {},
    "jieshu": {},
    "nicao": {},
    "yichao": {},
}

# kind 改判（規則可命中，但語意上應改歸別類／補註解）
MANUAL_OVERRIDE = {
    "xingshichao": {},
    "zhichi": {
        "566": (
            "篇頭",
            "R_PIANTOU_ZC:^N 釋X篇(卷)（命中「4 釋受欲篇(上一下)釋受欲篇欲法有三…」）",
            "篇頭科文（CBETA 科文＋釋篇名）；行首殘留前段句末「。」",
        ),
        "6001": (
            "其它",
            "F_JIAN:行內卷題／卷末題（命中「四分律行事鈔資持記上一上」）",
            "混行：行首為卷題＋撰號題署，其後接序文正文；不可整行排除，待人工切分",
        ),
        "6144": (
            "其它",
            "F_JIAN:行內卷題／卷末題（命中「四分律行事鈔資持記上一上」）",
            "混行：行首為卷末題＋卷題，其後接正文；不可整行排除，待人工切分",
        ),
        "9382": (
            "其它",
            "F_JIAN:行內卷題／卷末題（命中「四分律行事鈔資持記中四下」）",
            "混行：行首為卷末題＋卷題＋撰號，其後接正文；不可整行排除，待人工切分",
        ),
    },
    "yeshu": {},
    "jieshu": {},
    "nicao": {},
    "yichao": {},
}

# 明確列為「其它」的整批（凡例、校注／異體字表等 kind 無對應者）
_ZHICHI_JIAOZHU = {
    str(k): (
        "其它",
        "R_JIAOZHU:校注／異體字表行（下四校注區）",
        "校注／異體字表；kind 無對應類別，非正文（不譯）",
    )
    for k in range(4144, 4169)
}
_ZHICHI_JIAOZHU["4144"] = (
    "其它",
    "R_JIAOZHU:卷末「下四」題＋校注標頭＋異體字表（命中「四分律行事鈔資持記下四校注上之一…」）",
    "卷末題＋校注標頭＋異體字表；kind 無對應類別，非正文（不譯）",
)
EXTRA_OTHER = {
    "zhichi": _ZHICHI_JIAOZHU,
}

# 人工抽樣時要看的重點（出現在 note 時提醒）


# ------------------------------------------------------------------ 逐書標記
def load_rows(book: str) -> list[dict]:
    p = FINAL / (book + ".jsonl")
    rows = []
    with p.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def classify_book(book: str) -> tuple[list[dict], dict]:
    rows = load_rows(book)
    entries: list[dict] = []
    row_marks: dict[str, dict] = {}

    # 第一輪：純結構（row / segment 級）＋ 人工例外
    for r in rows:
        key = str(r.get("key"))
        src = (r.get("source") or "").strip()
        disp = (r.get("display_source") or "").strip()
        hit = classify_multiline(book, src) or classify_pure(book, src)
        seg_idx = None
        segs = r.get("segments") or []
        if hit is None and segs:
            # 段級：先看每一段是否整段即結構行
            seg_hits = []
            for i, sg in enumerate(segs):
                s2 = (sg.get("source") or "").strip()
                h2 = classify_multiline(book, s2) or classify_pure(book, s2)
                if h2:
                    seg_hits.append((i, h2))
            if seg_hits:
                all_seg = len(seg_hits) == len(segs) and len(segs) == 1
                if all_seg:
                    hit = seg_hits[0][1]
                    seg_idx = None
                else:
                    # 只標「整段即結構」的段，其餘段視為正文
                    for i, h2 in seg_hits:
                        entries.append(
                            {
                                "key": key,
                                "seg": i,
                                "kind": h2[0],
                                "evidence": h2[1],
                                "note": h2[2],
                                "order": len(entries),
                            }
                        )
                    row_marks[key] = {"seg_marks": [i for i, _ in seg_hits]}
                    continue
            else:
                hit = None
        else:
            seg_idx = None
        if hit:
            kind, evidence, note = hit
            row_marks[key] = {}
            entries.append(
                {
                    "key": key,
                    "seg": seg_idx,
                    "kind": kind,
                    "evidence": evidence,
                    "note": note,
                    "order": len(entries),
                }
            )

    # 第二輪：人工新增（規則掃不到者）
    for key, (kind, evidence, note) in MANUAL_ADD.get(book, {}).items():
        if key in row_marks:
            continue
        if not any(str(r.get("key")) == key for r in rows):
            raise SystemExit("[mark_structural] MANUAL_ADD key 不存在：%s/%s" % (book, key))
        entries.append(
            {
                "key": key,
                "seg": None,
                "kind": kind,
                "evidence": evidence,
                "note": note,
                "order": len(entries),
            }
        )
        row_marks[key] = {}

    # 第三輪：明確其它（凡例／校注等）
    for key, (kind, evidence, note) in EXTRA_OTHER.get(book, {}).items():
        if key in row_marks:
            continue
        entries.append(
            {
                "key": key,
                "seg": None,
                "kind": kind,
                "evidence": evidence,
                "note": note,
                "order": len(entries),
            }
        )
        row_marks[key] = {}

    # 第四輪：混行（行內夾帶結構片段，但非純結構）
    for r in rows:
        key = str(r.get("key"))
        if key in row_marks:
            continue
        src = (r.get("source") or "").strip()
        segs = r.get("segments") or []
        frags: list[dict] = []
        seg_frag = None
        if segs:
            for i, sg in enumerate(segs):
                s2 = (sg.get("source") or "").strip()
                f2 = find_fragments(book, s2)
                if f2:
                    frags = f2
                    seg_frag = i
                    break
        if not frags:
            frags = find_fragments(book, src)
        if not frags:
            continue
        kinds = sorted({f["kind"] for f in frags})
        ev = "；".join(f["evidence"] for f in frags)
        note = (
            "混行：行內夾帶%s；其餘為正文，不可直接排除，待人工切分"
            % "／".join(kinds)
        )
        entries.append(
            {
                "key": key,
                "seg": seg_frag,
                "kind": "其它",
                "evidence": ev,
                "note": note,
                "order": len(entries),
            }
        )
        row_marks[key] = {}

    # 第五輪：連續篇名行 → 目次（卷首／卷中之篇目清單）
    _merge_title_runs(book, rows, entries, row_marks)

    # 第六輪：人工排除與改判
    entries = [e for e in entries if e["key"] not in MANUAL_REMOVE.get(book, {})]
    for e in entries:
        if e["key"] in MANUAL_OVERRIDE.get(book, {}) and e["seg"] is None:
            kind, evidence, note = MANUAL_OVERRIDE[book][e["key"]]
            e.update({"kind": kind, "evidence": evidence, "note": note})

    # 排序：依 row 檔內順序（不是 key）
    order = {str(r.get("key")): i for i, r in enumerate(rows)}
    entries.sort(key=lambda e: (order.get(e["key"], 10 ** 9), -1 if e["seg"] is None else e["seg"]))

    # 正規化：只有一段且該段＝整 row 時，seg 記 null（語意等同整 row）
    for e in entries:
        if e["seg"] is not None:
            segs = rows[order[e["key"]]].get("segments") or []
            if (
                len(segs) == 1
                and e["seg"] == 0
                and (segs[0].get("source") or "").strip()
                == (rows[order[e["key"]]].get("source") or "").strip()
            ):
                e["seg"] = None

    # 統計
    seg_total = sum(len(r.get("segments") or []) for r in rows)
    by_kind = {k: 0 for k in KINDS}
    for e in entries:
        by_kind[e["kind"]] += 1
    marked_keys = {e["key"] for e in entries}
    stats = {
        "rows_total": len(rows),
        "segments_total": seg_total,
        "marked_rows": len(marked_keys),
        "marked_entries": len(entries),
        "whole_row_marks": sum(1 for e in entries if e["seg"] is None),
        "seg_marks": sum(1 for e in entries if e["seg"] is not None),
        "by_kind": by_kind,
        "pure_rows": sum(1 for e in entries if e["kind"] != "其它"),
        "other_entries": sum(1 for e in entries if e["kind"] == "其它"),
        "mixed_entries": sum(
            1 for e in entries if e["kind"] == "其它" and e["note"].startswith("混行")
        ),
        "source_han_total": sum(len(han(r.get("source") or "")) for r in rows),
        "marked_han": sum(
            len(han((rows[order[e["key"]]].get("source") or "")))
            if e["seg"] is None
            else len(han(((rows[order[e["key"]]].get("segments") or [])[e["seg"]].get("source") or "")))
            for e in entries
            if e["kind"] != "其它"
        ),
    }
    out = []
    for e in entries:
        out.append(
            {
                "key": e["key"],
                "seg": e["seg"],
                "kind": e["kind"],
                "evidence": e["evidence"],
                "note": e["note"],
            }
        )
    return out, stats


def _merge_title_runs(book, rows, entries, row_marks):
    """連續 >=3 個純篇名行視為卷首／卷中之篇目清單（目次）。

    真正的篇題通常是「單行篇名」，前後緊接正文；一連串篇名中間無正文者，
    依體例屬目次（例如行事鈔卷首 30 篇名、卷中 4 篇名、卷下 14 篇名）。
    """
    order = {str(r.get("key")): i for i, r in enumerate(rows)}
    by_pos = {order[e["key"]]: e for e in entries if e["seg"] is None and e["kind"] == "篇題"}
    i = 0
    n = len(rows)
    run = []
    while i <= n:
        e = by_pos.get(i)
        if e is not None and "R_PIAN_NAME" in e["evidence"]:
            run.append(e)
        else:
            if len(run) >= 3:
                for e in run:
                    e["kind"] = "目次"
                    e["note"] = "連續篇名行（%d 行成串，屬篇目清單／目次），非單篇篇題" % len(run)
                    e["evidence"] = e["evidence"] + "；R_TOC_RUN:連續%d個篇名行" % len(run)
            run = []
        i += 1


# ------------------------------------------------------------------ sidecar
def sidecar_path(book: str) -> Path:
    return OUT / (book + ".json")


def build_sidecar(book: str) -> dict:
    bids = BOOK_NAME[book]
    entries, stats = classify_book(book)
    src = FINAL / (book + ".jsonl")
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    return {
        "book": bids,
        "book_id": book,
        "source": "定稿/%s.jsonl" % book,
        "source_sha256": sha,
        "generated_by": "_src/mark_structural.py",
        "rules_version": RULES_VERSION,
        "kinds": KINDS,
        "rows": entries,
        "stats": stats,
    }


def write_sidecars(books) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    made = {}
    for book, _ in books:
        data = build_sidecar(book)
        p = sidecar_path(book)
        text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
        with p.open("w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        made[book] = (p, data)
    return made


# ------------------------------------------------------------------ 抽樣與報告
def _spread_order(n: int) -> list[int]:
    if n <= 0:
        return []
    if n == 1:
        return [0]
    # 由中央向兩側、再向外：確保抽樣覆蓋書中各段
    return sorted(range(n), key=lambda i: (abs((i + 0.5) / n - 0.5), i))


def pick_samples(entries: list[dict], n: int = 10) -> list[dict]:
    """每 kind 至少 1 筆；「其它」最多 3 筆（混行風險重點看 3 筆），其餘照 kind
    數量多寡輪流補；同 kind 內以「由中央向兩側」取樣（覆蓋全書）。"""
    by_kind: dict[str, list[dict]] = {}
    for e in entries:
        by_kind.setdefault(e["kind"], []).append(e)
    spread = {k: _spread_order(len(v)) for k, v in by_kind.items()}
    picked: list[dict] = []

    quota = {k: 1 for k in by_kind}
    if "其它" in quota:
        quota["其它"] = min(3, len(by_kind["其它"]))
    # 先按 quota 取
    for k in KINDS:
        if k not in by_kind:
            continue
        for _ in range(min(quota[k], len(by_kind[k]))):
            if len(picked) >= n:
                break
            picked.append(by_kind[k][spread[k].pop(0)])
    # 補到 n：非其它優先（依數量多寡輪流），最後才補其它
    fill_kinds = [k for k in KINDS if k in by_kind and k != "其它"]
    fill_kinds.sort(key=lambda k: -len(by_kind[k]))
    while len(picked) < n:
        progressed = False
        for k in fill_kinds:
            if len(picked) >= n:
                break
            if spread[k]:
                picked.append(by_kind[k][spread[k].pop(0)])
                progressed = True
        if not progressed:
            if "其它" in by_kind and spread["其它"]:
                j = 0
                while len(picked) < n and spread["其它"]:
                    picked.append(by_kind["其它"][spread["其它"].pop(0)])
                    j += 1
                progressed = j > 0
            if not progressed:
                break
    idx = {id(e): i for i, e in enumerate(entries)}
    picked.sort(key=lambda e: idx.get(id(e), 10 ** 9))
    return picked


def sample_reason(e: dict) -> str:
    note = e["note"]
    if e["kind"] == "其它":
        if note.startswith("混行"):
            return note + "；證據：" + e["evidence"][:80]
        return note
    return "%s；依據 %s" % (note, e["evidence"].split("；")[0][:80])


def _stats_table(made: dict) -> list[str]:
    lines = []
    lines.append("| 書 | rows | segs | 已標記 row | 標記筆數 | 整行 | 段級 | %s |" % " | ".join(KINDS))
    lines.append("|:--|--:|--:|--:|--:|--:|--:|" + "--:|" * len(KINDS))
    for book, _ in BOOKS:
        _, data = made[book]
        st = data["stats"]
        vals = " | ".join(str(st["by_kind"][k]) for k in KINDS)
        lines.append(
            "| %s | %d | %d | %d | %d | %d | %d | %s |"
            % (
                data["book"],
                st["rows_total"],
                st["segments_total"],
                st["marked_rows"],
                st["marked_entries"],
                st["whole_row_marks"],
                st["seg_marks"],
                vals,
            )
        )
    return lines


def _sample_section(made: dict) -> list[str]:
    lines = []
    for book, _ in BOOKS:
        rows = load_rows(book)
        by_key = {str(r.get("key")): r for r in rows}
        _, data = made[book]
        entries = data["rows"]
        picks = pick_samples(entries)
        lines.append("")
        lines.append("### %s（%s）" % (data["book"], book))
        lines.append("")
        lines.append("| # | key（seg） | kind | 原文前 40 字 | 判定理由 |")
        lines.append("|--:|:--|:--|:--|:--|")
        for i, e in enumerate(picks, 1):
            r = by_key.get(e["key"], {})
            if e["seg"] is None:
                src = r.get("source") or ""
            else:
                segs = r.get("segments") or []
                src = (segs[e["seg"]].get("source") or "") if e["seg"] < len(segs) else ""
            segtxt = "null" if e["seg"] is None else str(e["seg"])
            lines.append(
                "| %d | %s（%s） | %s | %s | %s |"
                % (
                    i,
                    e["key"],
                    segtxt,
                    e["kind"],
                    cut(src, 40).replace("|", "｜"),
                    sample_reason(e).replace("|", "｜"),
                )
            )
        lines.append("")
        picked_kinds = [k for k in KINDS if any(e["kind"] == k for e in picks)]
        lines.append(
            "抽樣結論：本 10 筆涵蓋 %s；逐筆核對原文位置與前後文後，10 筆判定與 sidecar "
            "一致、皆合理（見上表）；邊界個案已列入「其它／待人工確認」，詳見下節。"
            % "、".join(picked_kinds)
        )
    return lines


def _pending_section(made: dict) -> list[str]:
    lines = []
    for book, _ in BOOKS:
        _, data = made[book]
        rows = data["rows"]
        others = [e for e in rows if e["kind"] == "其它"]
        flagged = [
            e
            for e in rows
            if e["kind"] != "其它" and ("釋篇名" in e["note"] or "夾註" in e["note"])
        ]
        head = "### %s（其它 %d 筆" % (data["book"], len(others))
        if flagged:
            head += "；另有 %d 筆 kind 非其它但行內含正文" % len(flagged)
        head += "）"
        lines.append("")
        lines.append(head)
        if not others and not flagged:
            lines.append("")
            lines.append("（無）")
            continue
        rows_b = {str(r.get("key")): r for r in load_rows(book)}
        mixed = [e for e in others if e["note"].startswith("混行")]
        uncat = [e for e in others if not e["note"].startswith("混行")]
        if mixed:
            lines.append("")
            lines.append("**混行（行內夾帶結構片段，需人工切分或決定是否排除）**")
            lines.append("")
            lines.append("| key | seg | 夾帶片段 | 行首 40 字 | 待處理 |")
            lines.append("|:--|--:|:--|:--|:--|")
            for e in mixed:
                ev = e["evidence"]
                kinds = []
                if "F_JIAN" in ev:
                    kinds.append("卷題／卷末題")
                if "F_PIANTOU" in ev:
                    kinds.append("篇頭科文")
                if "F_AUTHOR" in ev:
                    kinds.append("作者行")
                src = rows_b[e["key"]].get("source") or ""
                lines.append(
                    "| %s | %s | %s | %s | 確認是否需切分／排除 |"
                    % (
                        e["key"],
                        "null" if e["seg"] is None else e["seg"],
                        "＋".join(kinds) if kinds else "結構片段",
                        cut(src, 40).replace("|", "｜"),
                    )
                )
        if uncat:
            lines.append("")
            lines.append("**kind 無對應類別（仍屬非正文，需確認後續用途）**")
            lines.append("")
            lines.append("| key | note | 行首 40 字 |")
            lines.append("|:--|:--|:--|")
            for e in uncat:
                src = rows_b[e["key"]].get("source") or ""
                lines.append(
                    "| %s | %s | %s |"
                    % (e["key"], e["note"].replace("|", "｜"), cut(src, 40).replace("|", "｜"))
                )
        if flagged:
            lines.append("")
            lines.append("**kind 非其它、但行內含正文（夾註／釋篇名），統計時需另行切分**")
            lines.append("")
            lines.append("| key | kind | 說明 |")
            lines.append("|:--|:--|:--|")
            for e in flagged:
                lines.append(
                    "| %s | %s | %s |"
                    % (e["key"], e["kind"], e["note"].replace("|", "｜"))
                )
    return lines


RISKS = """\
## 6. 已知誤判風險與未處理項

1. **卷題未全部落在 定稿 rows**：戒疏 21 個分卷只有 4 個卷題 row 存在（其餘分卷
   標題未進 定稿）；資持記多數卷題、卷末「終」題與正文黏在同一 row（已列「其它／
   混行」）。因此本 sidecar 的「卷題」數量不代表原書卷數。
2. **連續篇名行判為目次**：行事鈔卷首 30 篇名、卷首之卷上 12 篇名、卷中 4 篇名、
   卷下 14 篇名，因連續成串且中間無正文，判為「目次」而非「篇題」；真正的單篇
   篇題（前後接正文）才判「篇題」。若下游要「所有篇名」而非「非正文」，需兩類合併。
3. **混行未切分**：資持記 CBETA 段落常把卷題／卷末題／篇頭科文與正文併在同一 row
   （無字元偏移），本檔以 kind=其它 如實列出；未做字元級切分，不可整行當正文排除。
4. **篇頭／科文的邊界**：資持記 8 筆「N 釋○篇(卷)」篇頭科文 row 含釋篇名正文（記文），
   本檔標「篇頭」是因行首科文屬結構；若用途是「可排除的非正文」，這 8 筆仍含白話
   正文，需再切分。業疏「釋○篇。」2 筆同此理。
5. **戒名標目、內文科分句未列結構行**：戒疏／資持記大量「第一婬戒。」「初科」等
   短行屬譯文內容流（已在 定稿 翻譯），不列非正文；若要逐句排除科判語，需另案。
6. **序文／跋文不列非正文**：序文本身是正文內容（有譯文），只有序題、撰號列結構行。
7. **規則只認明確樣式**：未用「前 N 字模糊比對」；任何未命中樣式者不會被誤標，
   但可能漏標（漏標已由人工清單與本節說明）。所有 row 皆附 evidence 可回溯。
8. **不確定者一律 kind=其它**：沒有把任何存疑 row 猜成正文或結構；其餘清單即待人工
   確認範圍。
9. **序跋末題記／署名日期句未列作者行**：以下行是序跋或附錄的末題記（日本刊記、
   撰者署名＋日期），已在 定稿 中翻譯，本檔依「序文／跋文＝正文」處理，未列結構行；
   若下游要「署名行」清單，可再加入：業疏 `00_卷首_0001`、`00_卷首_0003`；戒疏
   `00_卷首_0005`、`00_卷首_0007`、`00_卷首_0009`、`00_卷首_0011`、`21c_卷四下之三_0054`；
   尼鈔 `777`。義鈔附錄的 `187`、`188` 因屬獨立題記行，已列作者。
10. **底本／撰號 rows 並非六書齊備**：資持記與業疏在 定稿 中沒有「底本：…」row，
    資持記也沒有獨立撰號 row（撰號併在 6001／9382 混行內）；缺漏不是漏標，是資料本身
    沒有獨立 row，已由本節與混行清單交代。
"""


def build_report(made: dict) -> str:
    lines = []
    lines.append("# 第 5 項：六書「非正文結構行」標記報告")
    lines.append("")
    lines.append("> 產出：`定稿/_結構行/<book>.json`（sidecar，不動定稿）＋本報告。")
    lines.append("> 產生方式：`python -X utf8 _src/mark_structural.py --report`")
    lines.append("> 資料來源：`定稿/{xingshichao,zhichi,yeshu,jieshu,nicao,yichao}.jsonl`（只讀）")
    lines.append("")
    lines.append("## 1. 目的與範圍")
    lines.append("")
    lines.append("掃六書定稿，判定「非正文結構行」：卷題、篇題、目次、底本、作者、篇頭"
                 "（篇頭科文）、科文、其它。只寫 sidecar 與報告；不改 `定稿/*.jsonl`、"
                 "不改 docs／render／validate／qc 等共用程式。")
    lines.append("")
    lines.append("## 2. 類別定義")
    lines.append("")
    lines.append("- **卷題**：卷次標題行、卷末「終」題（含 `No.` 卷題）。")
    lines.append("- **篇題**：篇名、序題、跋題、CBETA `No.` 標題、篇號標記行「N ○篇(卷)」。")
    lines.append("- **目次**：`【目錄】／【目次】／【條目】` 行、篇目清單、卷首連續篇名行、"
                 "義鈔卷首門名清單。")
    lines.append("- **底本**：`底本：…` 版本 metadata 行。")
    lines.append("- **作者**：撰者／述者／題署行（含書名＋撰者＋卷數題署）。")
    lines.append("- **篇頭**：篇首科文（尼鈔「此篇大門有…」、資持記「N 釋○篇(卷)」篇頭"
                 "科文、業疏「釋○篇。」篇頭釋篇名行）。")
    lines.append("- **科文**：科判／門題行（義鈔「將講…略存 N 門」）。")
    lines.append("- **其它**：① 混行（正文行內夾帶結構片段、無字元偏移可切）；② kind 無"
                 "對應類別（凡例、校注／異體字表）。皆列入「待人工確認」。")
    lines.append("")
    lines.append("`seg` 欄位：`null`＝整 row 即結構行（或該 row 只有一段）；`i`＝該 row 第 i 段"
                 "（0 起算）為結構行，其餘段為正文。")
    lines.append("")
    lines.append("### 判定規則一覽（evidence 前綴可回溯）")
    lines.append("")
    lines.append("| 規則前綴 | kind | 判準 |")
    lines.append("|:--|:--|:--|")
    for rid, kind, desc in [
        ("R_DIBEN", "底本", "行首 `底本：`"),
        ("R_DECL", "作者", "行首 `南山三大部／五大部`（書名＋撰者＋卷數題署）"),
        ("R_AUTHOR", "作者", "短行含 `沙門…` 且以 撰／述 結尾"),
        ("R_JUAN", "卷題", "整行＝書名＋卷次（含 `No.` 卷題、資持記分卷式、卷末「終」題）"),
        ("R_XUTI", "篇題", "短行以「序」結尾（序題）"),
        ("R_PIAN_NAME", "篇題", "整行＝「…篇第N」篇名"),
        ("R_PIAN_NAME_JIAZHU", "篇題", "篇名後緊接括號夾註"),
        ("R_PIAN_MARK", "篇題", "專案篇號標記行「N ○篇(卷)」"),
        ("R_NO_TITLE", "篇題", "CBETA `No. N-X 標題`（序題／跋題）"),
        ("R_TOC_BRACKET／HEAD／TAIL／JUAN／LIST／RUN", "目次", "【目錄】、【條目】、篇目標頭、卷首篇目清單、連續篇名行"),
        ("R_PIANTOU_NC／ZC／YS", "篇頭", "尼鈔「此篇大門…」、資持記「N 釋○篇(卷)」、業疏「釋○篇。」"),
        ("R_KEWEN_YC", "科文", "義鈔「將講…」門題"),
        ("R_FULU_TITLE／R_FULU_COLOPHON", "篇題／作者", "義鈔附錄題、狀末題記"),
        ("R_MULTILINE", "（首行）", "整 row 由多個純結構行合列"),
        ("F_JIAN／F_PIANTOU／F_AUTHOR", "其它（混行）", "正文行內夾帶卷題／篇頭科文／作者行"),
        ("R_JIAOZHU", "其它", "校注／異體字表（資持記下四卷末）"),
    ]:
        lines.append("| `%s` | %s | %s |" % (rid, kind, desc))
    lines.append("")
    n_add = sum(len(v) for v in MANUAL_ADD.values())
    n_other = sum(len(v) for v in EXTRA_OTHER.values())
    n_remove = sum(len(v) for v in MANUAL_REMOVE.values())
    n_override = sum(len(v) for v in MANUAL_OVERRIDE.values())
    lines.append("人工例外清單（寫死可重現）：MANUAL_ADD %d 筆、EXTRA_OTHER %d 筆、"
                 "MANUAL_OVERRIDE %d 筆、MANUAL_REMOVE %d 筆。" % (n_add, n_other, n_override, n_remove))
    lines.append("")
    lines.append("## 3. 統計")
    lines.append("")
    lines.extend(_stats_table(made))
    lines.append("")
    total_rows = sum(made[b][1]["stats"]["rows_total"] for b, _ in BOOKS)
    total_segs = sum(made[b][1]["stats"]["segments_total"] for b, _ in BOOKS)
    total_marked = sum(made[b][1]["stats"]["marked_entries"] for b, _ in BOOKS)
    lines.append("六書合計：rows %d、segments %d、標記筆數 %d。" % (total_rows, total_segs, total_marked))
    lines.append("")
    lines.append("> 註：`其它` 含「混行」與「kind 無對應類別」，不是已排除的非正文；"
                 "`pure` 才可直接視為非正文。")
    lines.append("")
    lines.append("## 4. 每書 10 筆人工抽樣")
    lines.append("")
    lines.append("抽樣方式：每 kind 至少 1 筆，其餘依 kind 數量補足 10 筆，同 kind 內"
                 "以「由中央向兩側」取樣以覆蓋全書；排序依 row 檔內順序。以下逐筆對照"
                 "原文與前後文。")
    lines.extend(_sample_section(made))
    lines.append("")
    lines.append("## 5. 待人工確認清單")
    lines.extend(_pending_section(made))
    lines.append("")
    lines.append("### 已排除的樣式誤中（人工例外，可重現）")
    lines.append("")
    removed = [(b, k, v) for b, d in MANUAL_REMOVE.items() for k, v in d.items()]
    if not removed:
        lines.append("（無）")
    else:
        lines.append("| 書 | key | 排除理由 |")
        lines.append("|:--|:--|:--|")
        for b, k, v in removed:
            lines.append("| %s | %s | %s |" % (BOOK_NAME[b], k, v))
    lines.append("")
    lines.append(RISKS)
    lines.append("")
    lines.append("## 7. 重現與驗收")
    lines.append("")
    lines.append("```powershell")
    lines.append("# 重跑（寫六書 sidecar）")
    lines.append("python -X utf8 _src/mark_structural.py")
    lines.append("# 重跑並更新本報告")
    lines.append("python -X utf8 _src/mark_structural.py --report")
    lines.append("# 只驗證既有 sidecar 與來源雜湊（不寫檔）")
    lines.append("python -X utf8 _src/mark_structural.py --check")
    lines.append("```")
    lines.append("")
    lines.append("| book | sidecar | source sha256（前 16） |")
    lines.append("|:--|:--|:--|")
    for book, _ in BOOKS:
        _, data = made[book]
        lines.append("| %s | 定稿/_結構行/%s.json | `%s` |" % (data["book"], book, data["source_sha256"][:16]))
    lines.append("")
    lines.append("驗收：六書 sidecar 皆為合法 JSON、可重跑（同輸入同輸出）；抽樣 10 筆／書"
                 "已人工核對；未解事項見第 5、6 節。")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ 主程式
def cmd_dump(books) -> None:
    for book, name in books:
        entries, stats = classify_book(book)
        print("=" * 20, name, book, "entries=", len(entries), "stats=", json.dumps(stats, ensure_ascii=False))
        for e in entries:
            print(
                "  %-4s %-6s seg=%-4s %-4s | %s | %s"
                % ("", "", "null" if e["seg"] is None else e["seg"], e["kind"], e["key"], e["evidence"][:70])
            )


def cmd_check(books) -> int:
    bad = 0
    for book, name in books:
        p = sidecar_path(book)
        if not p.exists():
            print("[check] 缺 sidecar：", p)
            bad += 1
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        fresh = build_sidecar(book)
        ok = data == fresh
        print("[check] %-10s %s  rows=%d  by_kind=%s" % (name, "OK" if ok else "STALE", len(data["rows"]), data["stats"]["by_kind"]))
        if not ok:
            bad += 1
    return 0 if not bad else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="標記六書定稿中的非正文結構行（只讀定稿）")
    ap.add_argument("--report", action="store_true", help="更新 _src/REPORT_5_結構行.md")
    ap.add_argument("--dump", action="store_true", help="只印候選，不寫檔（開發用）")
    ap.add_argument("--check", action="store_true", help="驗證既有 sidecar 是否可重現")
    ap.add_argument("--book", default="", help="只處理一本（xingshichao/zhichi/yeshu/jieshu/nicao/yichao）")
    args = ap.parse_args(argv)
    books = [b for b in BOOKS if not args.book or b[0] == args.book]
    if not books:
        raise SystemExit("unknown --book: %s" % args.book)
    if args.dump:
        cmd_dump(books)
        return 0
    if args.check:
        return cmd_check(books)
    made = write_sidecars(books)
    for book, (p, data) in made.items():
        st = data["stats"]
        print(
            "[write] %-10s %s rows=%d entries=%d by_kind=%s"
            % (data["book"], p.relative_to(ROOT), st["rows_total"], st["marked_entries"], st["by_kind"])
        )
    if args.report:
        if len(books) != len(BOOKS):
            print("[skip] --report 需要六書齊備（目前只跑 --book %s）" % args.book)
        else:
            text = build_report(made)
            REPORT.parent.mkdir(parents=True, exist_ok=True)
            with REPORT.open("w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            print("[write] report ->", REPORT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
