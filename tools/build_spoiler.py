# -*- coding: utf-8 -*-
"""Generate the bilingual (JA/EN) spoiler HTML for the D2R port of Nezeramontias.

Reads the current build (build/d2r33/nez/nez.mpq) plus the official 3.3 data
(vanilla/D2R-3.3.93787) to flag rows that Nez added or changed, and writes a
single self-contained HTML file with an embedded JSON payload rendered by JS.

Usage:  python tools/build_spoiler.py [--out docs/nez-spoiler.html]
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import re
import sys
from collections import defaultdict, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build" / "d2r33" / "nez" / "nez.mpq" / "data"
E = BUILD / "global" / "excel"
S = BUILD / "local" / "lng" / "strings"
V = ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data" / "global" / "excel"
REPORT = ROOT / "build" / "d2r33" / "nez" / "build-report.json"
TEMPLATE = ROOT / "tools" / "spoiler_template.html"

COLOR_RE = re.compile("ÿ" + r"c.")


def rd(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def num(s, default=0):
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- strings
STR = {}
for p in sorted(glob.glob(str(S / "*.json"))):
    if Path(p).name == "chinese-overlay.json":  # zhCN-only overrides (Zombie -> Rotten One etc.)
        continue
    for e in json.load(open(p, encoding="utf-8-sig")):
        STR.setdefault(e["Key"], e)


def clean(s):
    return COLOR_RE.sub("", s or "").replace("\\n", "\n")


def L(key, fallback=None):
    """Return (en, ja) for a string key."""
    e = STR.get(key)
    if key == "dummy":
        return ("", "")
    if not e:
        fb = fallback if fallback is not None else (key or "")
        return (fb, fb)
    en = clean(e.get("enUS", ""))
    ja = clean(e.get("jaJP", "")) or en
    return (en, ja)


def pack(en, ja):
    """Compact bilingual value: a string when both are equal."""
    return en if en == ja else [en, ja]


def P(key, fallback=None):
    return pack(*L(key, fallback))


# ---------------------------------------------------------------- tables
report = json.load(open(REPORT, encoding="utf-8"))
OFFICIAL_ROWS = {}
for line in report["excel"]:
    m = re.match(r"(\w+): official root/base (\d+)/(\d+), Nez appended (\d+)/(\d+)", line)
    if m:
        OFFICIAL_ROWS[m.group(1).lower()] = int(m.group(2))


def load(name):
    return rd(E / name)


def vanilla(name):
    p = V / name
    return rd(p) if p.exists() else []


def official_count(table):
    return OFFICIAL_ROWS.get(table.lower(), 0)


def diff_flag(rows, vrows, key, table, ignore=()):
    """Return list of flags per row: 'new' (Nez appended), 'chg' (differs from 3.3), ''."""
    n_off = official_count(table)
    vmap = {}
    for r in vrows:
        k = r.get(key, "")
        if k and k not in vmap:
            vmap[k] = r
    flags = []
    for i, r in enumerate(rows):
        if i >= n_off:
            flags.append("new")
            continue
        vr = vmap.get(r.get(key, ""))
        if vr is None:
            flags.append("new")
            continue
        changed = False
        for c, val in r.items():
            if c is None or c.startswith("*") or c in ignore:
                continue
            if (val or "") != (vr.get(c, "") or ""):
                changed = True
                break
        flags.append("chg" if changed else "")
    return flags


skills = load("skills.txt")
skilldesc = {r["skilldesc"]: r for r in load("skilldesc.txt")}
isc_rows = load("ItemStatCost.txt")
ISC = {r["Stat"]: r for r in isc_rows}
PROPS = {r["code"]: r for r in load("Properties.txt")}
charstats = load("charstats.txt")
itemtypes = load("ItemTypes.txt")
monstats = load("monstats.txt")
montype = {r["type"]: r for r in load("MonType.txt")}
levels = load("Levels.txt")
weapons, armor, misc = load("weapons.txt"), load("armor.txt"), load("misc.txt")
uniques = load("UniqueItems.txt")
sets = load("Sets.txt")
setitems = load("SetItems.txt")
runes = load("Runes.txt")
gems = load("gems.txt")
cube = load("cubemain.txt")
superuniques = load("SuperUniques.txt")
prefixes = load("MagicPrefix.txt")
suffixes = load("MagicSuffix.txt")
automagic = load("automagic.txt")
difficulty = load("difficultylevels.txt")
experience = load("experience.txt")
hireling = load("hireling.txt")
states = {r["state"]: r for r in load("states.txt")}

CLASS_CODES = ["ama", "sor", "nec", "pal", "bar", "dru", "ass", "war"]
CLASS_ROWS = {c: charstats[i] for i, c in enumerate(CLASS_CODES)}
CLASS_NAME_KEYS = {"ama": "Amazon", "sor": "Sorceress", "nec": "Necromancer", "pal": "Paladin",
                   "bar": "Barbarian", "dru": "Druid", "ass": "Assassin", "war": "Warlock"}
CLASS_JA = {"ama": "アマゾネス", "sor": "ソーサレス", "nec": "ネクロマンサー", "pal": "パラディン",
            "bar": "バーバリアン", "dru": "ドルイド", "ass": "アサシン", "war": "ウォーロック"}

# ---------------------------------------------------------------- items
ITEMS = OrderedDict()
for tname, rows in (("weapons", weapons), ("armor", armor), ("misc", misc)):
    for r in rows:
        if r.get("code"):
            ITEMS.setdefault(r["code"], (tname, r))


def item_name(code):
    t = ITEMS.get(code)
    if not t:
        return L(code, code)
    r = t[1]
    key = r.get("namestr") or code
    en, ja = L(key, None) if key in STR else L(code, r.get("name") or code)
    return (en, ja)


TYPE_EN = {}
TYPE_EQUIV = {}
for r in itemtypes:
    if r.get("Code"):
        TYPE_EN[r["Code"]] = r.get("ItemType") or r["Code"]
        TYPE_EQUIV[r["Code"]] = [x for x in (r.get("Equiv1"), r.get("Equiv2")) if x]

TYPE_JA = {
    "shie": "盾", "tors": "鎧", "gold": "ゴールド", "bowq": "矢", "xboq": "ボルト", "herb": "ハーブ", "poti": "ポーション",
    "ring": "指輪", "elix": "エリクサー", "amul": "アミュレット", "char": "チャーム", "boot": "ブーツ", "glov": "グローブ",
    "book": "書物", "belt": "ベルト", "gem": "宝石", "torc": "松明", "scro": "巻物", "scep": "セプター", "wand": "ワンド",
    "staf": "スタッフ", "bow": "弓", "axe": "斧", "club": "棍棒", "swor": "剣", "hamm": "ハンマー", "knif": "ナイフ",
    "spea": "槍", "pole": "ポールアーム", "xbow": "クロスボウ", "mace": "メイス", "helm": "兜", "tpot": "投擲ポーション",
    "ques": "クエスト", "body": "身体部位", "key": "鍵", "tkni": "投げナイフ", "taxe": "投げ斧", "jave": "ジャベリン",
    "weap": "武器", "mele": "近接武器", "miss": "飛び道具", "thro": "投擲武器", "comb": "複合武器", "armo": "防具全般",
    "shld": "盾全般", "misc": "その他", "sock": "ソケット素材", "seco": "左手装備", "rod": "杖類", "misl": "ミサイル",
    "blun": "打撃武器", "jewl": "ジュエル", "clas": "クラス専用", "amaz": "アマゾネス専用", "barb": "バーバリアン専用",
    "necr": "ネクロマンサー専用", "pala": "パラディン専用", "sorc": "ソーサレス専用", "assn": "アサシン専用",
    "drui": "ドルイド専用", "warl": "ウォーロック専用", "h2h": "爪", "orb": "オーブ", "head": "シュランクンヘッド",
    "ashd": "パラディン盾", "phlm": "バーバリアン兜", "pelt": "ドルイド兜", "cloa": "クローク", "rune": "ルーン",
    "circ": "サークレット", "hpot": "回復ポーション", "mpot": "マナポーション", "rpot": "リジュベネーション",
    "spot": "スタミナポーション", "apot": "解毒薬", "wpot": "解凍薬", "scha": "小チャーム", "mcha": "中チャーム",
    "lcha": "大チャーム", "abow": "アマゾネス弓", "aspe": "アマゾネス槍", "ajav": "アマゾネス投槍", "h2h2": "爪（上位）",
    "mboq": "魔法の矢", "mxbq": "魔法のボルト", "gem0": "欠けた宝石", "gem1": "傷ついた宝石", "gem2": "標準宝石",
    "gem3": "無傷の宝石", "gem4": "完璧な宝石", "gema": "アメジスト", "gemd": "ダイヤモンド", "geme": "エメラルド",
    "gemr": "ルビー", "gems": "サファイア", "gemt": "トパーズ", "gemz": "スカル", "blde": "剣・ナイフ",
    "sppl": "槍・ポールアーム", "grim": "グリモワール", "cjwl": "コロッサル・ジュエル", "csch": "クラフト・サンダーチャーム",
    "scyt": "サイズ（大鎌）", "soul": "ソウル", "gsol": "ソウル・シャード", "golg": "ゴーレムギア", "nrin": "Nez指輪",
    "namu": "Nezアミュレット", "msct": "ミステリーチェスト", "bart": "バーバリアン投げ斧", "sbot": "ソーサレス靴",
    "aglv": "アマゾネス手袋", "hwtr": "聖水", "mgte": "モンスターゲート", "gbar": "金塊", "cell": "セル",
    "star": "スター", "cros": "十字架", "crs2": "十字架（上位）", "jswd": "日本刀", "sorw": "ソーサレス武器",
    "bhmt": "ブラックハンマー", "teet": "牙", "dupc": "複製", "bbrn": "バーンボルトリング", "altr": "祭壇",
    "corn": "コーン", "rock": "岩", "heal": "回復具", "swde": "剣（装飾）", "egg8": "卵", "egg9": "卵", "lmnd": "レモネード",
    "godx": "神格", "dolx": "人形", "dola": "人形A", "dolr": "人形R", "palx": "パラディン特殊", "crpm": "コープスマイン",
    "pbox": "宝箱", "pzsp": "パズルピース", "fpot": "果実", "lpot": "ポーションL", "zpot": "ポーションZ",
    "acls": "クラス素材A", "dcls": "クラス素材D", "mcls": "クラス素材M", "xcls": "クラス素材X", "bcls": "クラス素材B",
    "rin2": "指輪（上位）", "mhez": "メダリオン素材", "mhel": "メダリオン", "solm": "ソウルメダリオン", "bkc1": "書物C1",
    "bkc2": "書物C2", "gb2": "宝石B2", "sell": "売却品", "fbal": "火の玉", "lbal": "雷の玉", "pbal": "毒の玉", "cbal": "氷の玉",
    "dcaw": "ドルイド爪", "gem5": "宝石5", "gemf": "宝石F", "gemp": "パール", "gemb": "宝石B", "gemu": "宝石U", "gemm": "宝石M",
    "gemn": "宝石N", "gemg": "宝石G", "play": "プレイヤー部位", "none": "なし",
}
for i in range(8):
    TYPE_JA["gun%d" % i] = "銃%d" % i
    TYPE_JA["bul%d" % i] = "弾薬%d" % i


def type_name(code):
    if not code:
        return ("Any", "任意")
    en = TYPE_EN.get(code, code)
    if en in ("", "Not Used"):
        en = code
    ja = TYPE_JA.get(code, en)
    return (en, ja)


def type_ancestors(code):
    seen, stack, out = set(), [code], []
    while stack:
        c = stack.pop()
        if c in seen:
            continue
        seen.add(c)
        out.append(c)
        stack.extend(TYPE_EQUIV.get(c, []))
    return out


# ---------------------------------------------------------------- skills
SKILL_BY_NAME = {r["skill"]: (i, r) for i, r in enumerate(skills)}


def skill_row(ref):
    ref = (ref or "").strip()
    if not ref:
        return None
    if ref in SKILL_BY_NAME:
        return SKILL_BY_NAME[ref][1]
    if ref.isdigit() and int(ref) < len(skills):
        return skills[int(ref)]
    return None


def skill_name(ref):
    r = skill_row(ref)
    if r is None:
        return (ref, ref)
    sd = skilldesc.get(r.get("skilldesc", ""))
    if sd and sd.get("str name"):
        return L(sd["str name"], r["skill"])
    return (r["skill"], r["skill"])


def skill_class_only(ref):
    r = skill_row(ref)
    if r is None or not r.get("charclass"):
        return ("", "")
    cs = CLASS_ROWS.get(r["charclass"])
    return L(cs["StrClassOnly"]) if cs else ("", "")


MON_BY_ID = {r["Id"]: (i, r) for i, r in enumerate(monstats)}


def mon_name(ref):
    ref = (ref or "").strip()
    r = None
    if ref in MON_BY_ID:
        r = MON_BY_ID[ref][1]
    elif ref.isdigit() and int(ref) < len(monstats):
        r = monstats[int(ref)]
    if r is None:
        return (ref, ref)
    return L(r["NameStr"], r["Id"])


# ---------------------------------------------------------------- property rendering
def sfmt(s, vals):
    out, i, k = [], 0, 0
    while i < len(s):
        c = s[i]
        if c == "%" and i + 1 < len(s):
            n = s[i + 1]
            if n == "%":
                out.append("%"); i += 2; continue
            if n.isdigit():
                idx = int(n); out.append(str(vals[idx]) if idx < len(vals) else ""); i += 2; continue
            if n == "+" and i + 2 < len(s) and s[i + 2] in "di":
                v = str(vals[k]) if k < len(vals) else ""; out.append(signed(v)); k += 1; i += 3; continue
            if n in "dis":
                v = str(vals[k]) if k < len(vals) else ""; out.append(v); k += 1; i += 2; continue
        out.append(c); i += 1
    return "".join(out)


def signed(v):
    v = str(v)
    if not v or v[0] in "+-":
        return v
    return "+" + v


def vstr(mn, mx):
    if mn is None and mx is None:
        return ""
    if mn is None:
        mn = mx
    if mx is None:
        mx = mn
    if mn == mx:
        return str(mn)
    if mn < 0 or mx < 0:
        return "%d..%d" % (mn, mx)
    return "%d-%d" % (mn, mx)


def has_fmt(s):
    return "%" in s


def stat_line(stat, mn, mx, param, per_level=False):
    r = ISC.get(stat)
    if r is None:
        return ("%s %s" % (stat, vstr(mn, mx)), "%s %s" % (stat, vstr(mn, mx)), 0)
    f = r.get("descfunc") or ""
    if not f:
        return None
    prio = num(r.get("descpriority"), 0)
    neg = (mx is not None and mx < 0) or (mn is not None and mn < 0 and mx is None)
    key = r.get("descstrneg") if neg and r.get("descstrneg") else r.get("descstrpos")
    s_en, s_ja = L(key, "") if key else ("", "")
    s2 = L(r["descstr2"], "") if r.get("descstr2") else ("", "")
    dv = r.get("descval") or ""
    f = int(f)

    if per_level:
        pv = (num(param) / 8.0)
        v = ("%g" % pv) + "/Lv"
        vs = v
    else:
        v = vstr(mn, mx)
        vs = v

    def pos(en, ja, val, pct=False, plus=False):
        vv = (signed(val) if plus else val) + ("%" if pct else "")
        if has_fmt(en) or has_fmt(ja):
            # D2R-style format strings carry their own sign / percent markers
            e = sfmt(en, [val]) if has_fmt(en) else ((vv + " " + en).strip() if dv != "2" else (en + " " + vv).strip())
            j = sfmt(ja, [val]) if has_fmt(ja) else ((vv + " " + ja).strip() if dv != "2" else (ja + " " + vv).strip())
            return (e, j)
        if dv == "1":
            return ((vv + " " + en).strip(), (vv + " " + ja).strip())
        if dv == "2":
            return ((en + " " + vv).strip(), (ja + " " + vv).strip())
        return (en, ja)

    if f == 12:
        e, j = s_en, s_ja
    elif f == 1:
        e, j = pos(s_en, s_ja, vs, plus=True)
    elif f == 2:
        e, j = pos(s_en, s_ja, vs, pct=True)
    elif f == 3:
        e, j = pos(s_en, s_ja, vs)
    elif f == 4:
        e, j = pos(s_en, s_ja, vs, pct=True, plus=True)
    elif f in (5, 10):
        if mn is not None and not per_level:
            vs = vstr(mn * 100 // 128, (mx if mx is not None else mn) * 100 // 128)
        e, j = pos(s_en, s_ja, vs, pct=True, plus=(f == 10))
        if f == 10:
            e, j = (e + " " + s2[0]).strip(), (j + " " + s2[1]).strip()
    elif f in (6, 7, 8, 9):
        e, j = pos(s_en, s_ja, vs, pct=f in (7, 8), plus=f in (6, 8))
        e, j = (e + " " + s2[0]).strip(), (j + " " + s2[1]).strip()
    elif f == 11:
        e, j = pos(s_en, s_ja, vs)
    elif f == 13:
        cs = charstats[num(param)] if num(param) < len(charstats) else None
        en, ja = L(cs["StrAllSkills"]) if cs else (s_en, s_ja)
        e, j = pos(en, ja, vs, plus=True)
    elif f == 14:
        tab = num(param)
        cs = charstats[tab // 3] if tab // 3 < len(charstats) else None
        if cs:
            en, ja = L(cs["StrSkillTab%d" % (tab % 3 + 1)])
            oe, oj = L(cs["StrClassOnly"])
        else:
            en, ja, oe, oj = s_en, s_ja, "", ""
        e, j = pos(en, ja, vs, plus=True)
        e, j = (e + " " + oe).strip(), (j + " " + oj).strip()
    elif f == 15:
        sk = skill_name(param)
        vals_e = [str(mn), str(mx), sk[0]]
        vals_j = [str(mn), str(mx), sk[1]]
        e, j = sfmt(s_en, vals_e), sfmt(s_ja, vals_j)
    elif f == 16:
        sk = skill_name(param)
        e, j = sfmt(s_en, [vs, sk[0]]), sfmt(s_ja, [vs, sk[1]])
    elif f in (17, 18):
        e, j = pos(s_en, s_ja, vs, pct=(f == 18), plus=True)
        e += " (varies by time of day)"; j += "（時刻で変動）"
    elif f in (19, 29):
        e, j = pos(s_en, s_ja, vs, plus=True)
        if s2[0] and not per_level:
            e, j = (e + " " + s2[0]).strip(), (j + " " + s2[1]).strip()
    elif f == 20:
        e, j = pos(s_en, s_ja, vstr(-(mn or 0), -(mx or 0)) if mn is not None else vs, pct=True)
    elif f == 21:
        e, j = pos(s_en, s_ja, vstr(-(mn or 0), -(mx or 0)) if mn is not None else vs)
    elif f == 22:
        mt = montype.get(param, {})
        me, mj = L(mt.get("strplur", ""), param) if mt.get("strplur") else (param, param)
        e, j = pos(s_en, s_ja, vs, pct=True)
        e, j = (e + " " + me).strip(), (j + " " + mj).strip()
    elif f == 23:
        mn_ = mon_name(param)
        e, j = sfmt(s_en, [vs, mn_[0]]), sfmt(s_ja, [vs, mn_[1]])
    elif f == 24:
        sk = skill_name(param)
        e, j = sfmt(s_en, [str(mn), sk[0], str(mx), str(mx)]), sfmt(s_ja, [str(mn), sk[1], str(mx), str(mx)])
    elif f == 27:
        sk = skill_name(param)
        oe, oj = skill_class_only(param)
        e = ("%s to %s %s" % (signed(vs), sk[0], oe)).strip()
        j = ("〈%s〉スキル向上（%s）%s" % (sk[1], signed(vs), oj)).strip()
    elif f == 28:
        sk = skill_name(param)
        e = "%s to %s" % (signed(vs), sk[0])
        j = "〈%s〉スキル向上（%s）" % (sk[1], signed(vs))
    else:
        e, j = pos(s_en, s_ja, vs, plus=True)
    if per_level and f not in (6, 7, 8, 9, 10):
        e, j = (e + " " + (s2[0] or "(Based on Character Level)")).strip(), (j + " " + (s2[1] or "（キャラクターレベルに依存）")).strip()
    return (e.strip(), j.strip(), prio)


ELEM = {
    "firemindam": ("fire", "strModFireDamageRange"), "coldmindam": ("cold", "strModColdDamageRange"),
    "lightmindam": ("ltng", "strModLightningDamageRange"), "magicmindam": ("mag", "strModMagicDamageRange"),
    "poisonmindam": ("pois", "strModPoisonDamageRange"), "mindamage": ("norm", "strModMinDamageRange"),
    "secondary_mindamage": ("norm2", "strModMinDamageRange"), "item_throw_mindamage": ("throw", "strModMinDamageRange"),
}
ELEM_PRIO = {"norm": 128, "norm2": 125, "throw": 123, "fire": 100, "ltng": 98, "mag": 97, "cold": 96, "pois": 95}


def render_prop(code, param, mn, mx):
    """Return list of (en, ja, prio) lines for one property."""
    code = (code or "").strip()
    if not code:
        return []
    p = PROPS.get(code)
    mn_i = num(mn, None) if str(mn).strip() != "" else None
    mx_i = num(mx, None) if str(mx).strip() != "" else None
    if mn_i is None and mx_i is not None:
        mn_i = mx_i
    if mx_i is None and mn_i is not None:
        mx_i = mn_i
    if p is None:
        t = "%s %s %s" % (code, param, vstr(mn_i, mx_i))
        return [(t, t, 0)]
    funcs = []
    for i in range(1, 8):
        f = p.get("func%d" % i)
        if f:
            funcs.append((num(f), p.get("stat%d" % i, ""), p.get("set%d" % i, ""), p.get("val%d" % i, "")))
    lines = []
    elem_min, elem_len = {}, None
    for f, stat, st, val in funcs:
        if f == 15:
            elem_min[stat] = True
        elif f == 17 and stat.endswith("length"):
            elem_len = stat
    for f, stat, st, val in funcs:
        if f == 15:
            fam, key = ELEM.get(stat, (stat, "strModMinDamageRange"))
            en, ja = L(key)
            lo, hi = mn_i or 0, mx_i or 0
            if fam == "pois":
                ln = num(param) or 0
                lo, hi = lo * ln // 256, hi * ln // 256
                sec = ln / 25.0
                lines.append((sfmt(en, [lo, hi, "%g" % sec]), sfmt(ja, [lo, hi, "%g" % sec]), ELEM_PRIO.get(fam, 90)))
            else:
                e, j = sfmt(en, [lo, hi]), sfmt(ja, [lo, hi])
                if fam == "cold" and num(param):
                    e += " (%g sec)" % (num(param) / 25.0); j += "（%g秒）" % (num(param) / 25.0)
                lines.append((e, j, ELEM_PRIO.get(fam, 90)))
        elif f in (16, 17) and elem_min:
            continue
        elif f == 17:
            ln = stat_line(stat, None, None, param, per_level=True)
            if ln:
                lines.append(ln)
        elif f == 5:
            ln = stat_line("mindamage", mn_i, mx_i, param); lines.append(ln) if ln else None
        elif f == 6:
            ln = stat_line("maxdamage", mn_i, mx_i, param); lines.append(ln) if ln else None
        elif f == 7:
            v = vstr(mn_i, mx_i)
            lines.append(("+%s%% Enhanced Damage" % v, "ダメージ強化（+%s%%）" % v, 129))
        elif f == 14:
            en, ja = L("Socketable")
            lines.append((sfmt(en, [vstr(mn_i, mx_i)]), sfmt(ja, [vstr(mn_i, mx_i)]), 0))
        elif f == 19:
            ln = stat_line(stat or "item_charged_skill", mn_i, mx_i, param); lines.append(ln) if ln else None
        elif f == 20:
            en, ja = L("ModStre9s"); lines.append((en, ja, 160))
        elif f == 23:
            en, ja = L("strethereal"); lines.append((en, ja, 0))
        elif f == 24:
            if stat == "state":
                continue  # hidden mechanic, no display string
            else:
                ln = stat_line(stat, mn_i, mx_i, param); lines.append(ln) if ln else None
        elif f == 11:
            ln = stat_line(stat, mn_i, mx_i, param); lines.append(ln) if ln else None
        elif f == 12:
            lo, hi = skill_name(str(mn_i)), skill_name(str(mx_i))
            lv = param or "1"
            lines.append(("+%s to a random skill (%s … %s)" % (lv, lo[0], hi[0]),
                          "ランダムなスキル向上（+%s、%s 〜 %s）" % (lv, lo[1], hi[1]), 81))
        elif f == 21:
            ln = stat_line(stat, mn_i, mx_i, val); lines.append(ln) if ln else None
        elif f == 36:
            en, ja = L("ChronicleRandomClassSkillLevel")
            lines.append((sfmt(en, [vstr(mn_i, mx_i)]), sfmt(ja, [vstr(mn_i, mx_i)]), 150))
        elif f == 22:
            ln = stat_line(stat, mn_i, mx_i, param); lines.append(ln) if ln else None
        elif f == 10:
            ln = stat_line(stat, mn_i, mx_i, val if val else param); lines.append(ln) if ln else None
        elif f == 25:
            lines.append(("Random affix", "ランダムな接辞", 0))
        else:
            if f == 3 and stat in [x[1] for x in funcs if x[0] == 1]:
                continue
            ln = stat_line(stat, mn_i, mx_i, param); lines.append(ln) if ln else None
    return [l for l in lines if l]


def render_props(row, prefix="prop", parcol="par", mincol="min", maxcol="max", n=12):
    lines = []
    for i in range(1, n + 1):
        code = row.get("%s%d" % (prefix, i), "")
        if not code:
            continue
        lines.extend(render_prop(code, row.get("%s%d" % (parcol, i), ""), row.get("%s%d" % (mincol, i), ""), row.get("%s%d" % (maxcol, i), "")))
    return props_pack(lines)


def render_props_cols(row, cols):
    """cols: list of (code_col, param_col, min_col, max_col)."""
    lines = []
    for cc, pc, mc, xc in cols:
        code = row.get(cc, "")
        if code:
            lines.extend(render_prop(code, row.get(pc, ""), row.get(mc, ""), row.get(xc, "")))
    return props_pack(lines)


def props_pack(lines):
    lines = sorted(lines, key=lambda l: -l[2])
    return [pack(l[0], l[1]) for l in lines]


# ---------------------------------------------------------------- build payload
OUT = {}

# ---- classes / skills
skill_flags = diff_flag(skills, vanilla("skills.txt"), "skill", "skills")
classes = []
for code in CLASS_CODES:
    cs = CLASS_ROWS[code]
    def tab_title(key):
        en, ja = L(key)
        en = re.sub(r"^\+?%\+?d to ", "", en).replace(" Skills", "").strip()
        ja = re.sub(r"（[+]?%\+?d）", "", ja).replace("スキル向上", "").strip("〈〉 ")
        return pack(en, ja)

    tabs = [tab_title(cs["StrSkillTab%d" % i]) for i in (1, 2, 3)]
    sk_list = []
    for i, r in enumerate(skills):
        if r.get("charclass") != code:
            continue
        sd = skilldesc.get(r.get("skilldesc", ""), {})
        name = L(sd.get("str name", ""), r["skill"]) if sd.get("str name") else (r["skill"], r["skill"])
        short = L(sd.get("str short", ""), "") if sd.get("str short") else ("", "")
        long_ = L(sd.get("str long", ""), "") if sd.get("str long") else ("", "")

        def rev(t):
            parts = [x for x in t.split("\n")]
            return "\n".join(reversed(parts)).strip()

        sk_list.append({
            "id": r["skill"], "n": pack(*name), "s": pack(*short), "d": pack(rev(long_[0]), rev(long_[1])),
            "lv": num(r.get("reqlevel")), "pg": num(sd.get("SkillPage")), "row": num(sd.get("SkillRow")),
            "col": num(sd.get("SkillColumn")), "pas": r.get("passive") == "1", "aura": r.get("aura") == "1",
            "mana": round(num(r.get("mana")) * (2 ** num(r.get("manashift"), 8)) / 256.0, 2) if r.get("mana") else None,
            "lm": round(num(r.get("lvlmana")) * (2 ** num(r.get("manashift"), 8)) / 256.0, 3) if r.get("lvlmana") else None,
            "f": skill_flags[i],
        })
    classes.append({"c": code, "n": pack(CLASS_NAME_KEYS[code], CLASS_JA[code]), "tabs": tabs, "sk": sk_list,
                    "str": num(cs["str"]), "dex": num(cs["dex"]), "int": num(cs["int"]), "vit": num(cs["vit"]),
                    "life": num(cs["hpadd"]), "lpl": num(cs["LifePerLevel"]) / 4.0, "mpl": num(cs["ManaPerLevel"]) / 4.0,
                    "spl": num(cs["StatPerLevel"]), "kpl": num(cs["SkillsPerLevel"]),
                    "start": [pack(*item_name(cs["item%d" % k])) + ("×%s" % cs["item%dcount" % k] if num(cs["item%dcount" % k]) > 1 else "") if isinstance(pack(*item_name(cs["item%d" % k])), str) else pack(*[x + ("×%s" % cs["item%dcount" % k] if num(cs["item%dcount" % k]) > 1 else "") for x in item_name(cs["item%d" % k])]) for k in range(1, 11) if cs.get("item%d" % k) and cs.get("item%d" % k) != "0"]})
OUT["classes"] = classes

# ---- base items
item_out = []
item_flags = {}
for tname, rows in (("weapons", weapons), ("armor", armor), ("misc", misc)):
    fl = diff_flag(rows, vanilla(tname + ".txt"), "code", tname)
    for r, f in zip(rows, fl):
        if r.get("code"):
            item_flags[r["code"]] = f

AUTO_BY_GROUP = defaultdict(list)
for r in automagic:
    if r.get("group"):
        AUTO_BY_GROUP[r["group"]].append(r)

for code, (tname, r) in ITEMS.items():
    if not r.get("code"):
        continue
    nm = item_name(code)
    d = {"c": code, "n": pack(*nm), "t": r.get("type", ""), "tn": pack(*type_name(r.get("type", ""))), "tbl": tname,
         "lv": num(r.get("level")), "rq": num(r.get("levelreq")), "f": item_flags.get(code, ""),
         "str": num(r.get("reqstr")), "dex": num(r.get("reqdex")), "sock": num(r.get("gemsockets")),
         "dur": num(r.get("durability")), "sp": r.get("spawnable") == "1", "rar": num(r.get("rarity"))}
    if tname == "weapons":
        d["d1"] = [num(r.get("mindam")), num(r.get("maxdam"))] if r.get("mindam") else None
        d["d2"] = [num(r.get("2handmindam")), num(r.get("2handmaxdam"))] if r.get("2handmindam") else None
        d["dm"] = [num(r.get("minmisdam")), num(r.get("maxmisdam"))] if r.get("minmisdam") else None
        d["spd"] = num(r.get("speed"))
        d["h2"] = r.get("2handed") == "1"
        d["tier"] = "ultra" if r.get("ultracode") == code else ("uber" if r.get("ubercode") == code else "norm")
    elif tname == "armor":
        d["ac"] = [num(r.get("minac")), num(r.get("maxac"))]
        d["tier"] = "ultra" if r.get("ultracode") == code else ("uber" if r.get("ubercode") == code else "norm")
    ap = r.get("auto prefix", "")
    if ap and ap in AUTO_BY_GROUP:
        opts = []
        for a in AUTO_BY_GROUP[ap]:
            opts.append(render_props_cols(a, [("mod%dcode" % i, "mod%dparam" % i, "mod%dmin" % i, "mod%dmax" % i) for i in (1, 2, 3)]))
        d["auto"] = opts
    item_out.append(d)
OUT["items"] = item_out

# ---- uniques
u_flags = diff_flag(uniques, vanilla("UniqueItems.txt"), "index", "uniqueitems")
uni_out, soul_out = [], []
for r, f in zip(uniques, u_flags):
    if not r.get("code") or r.get("disabled") == "1":
        continue
    base = ITEMS.get(r["code"])
    btype = base[1].get("type", "") if base else ""
    nm = L(r["index"], r["index"])
    if not nm[0].strip():
        nm = item_name(r["code"])
    d = {"n": pack(*nm), "c": r["code"], "b": pack(*item_name(r["code"])), "t": btype, "tn": pack(*type_name(btype)),
         "lv": num(r.get("lvl")), "rq": num(r.get("lvl req")), "p": render_props(r), "f": f,
         "sp": r.get("spawnable") == "1", "rar": num(r.get("rarity"))}
    if btype in ("soul", "gsol"):
        soul_out.append(d)
    else:
        uni_out.append(d)
OUT["uniques"] = uni_out
OUT["souls"] = soul_out

# ---- sets
set_flags = diff_flag(sets, vanilla("Sets.txt"), "index", "sets")
si_flags = diff_flag(setitems, vanilla("SetItems.txt"), "index", "setitems")
SET_ITEMS = defaultdict(list)
for r, f in zip(setitems, si_flags):
    if not r.get("item"):
        continue
    base = ITEMS.get(r["item"])
    btype = base[1].get("type", "") if base else ""
    d = {"n": P(r["index"], r["index"]), "c": r["item"], "b": pack(*item_name(r["item"])), "tn": pack(*type_name(btype)),
         "lv": num(r.get("lvl")), "rq": num(r.get("lvl req")), "p": render_props(r, n=9), "f": f, "addf": r.get("add func", "")}
    bon = []
    for k in range(1, 6):
        lines = []
        for ab in ("a", "b"):
            code = r.get("aprop%d%s" % (k, ab), "")
            if code:
                lines.extend(render_prop(code, r.get("apar%d%s" % (k, ab), ""), r.get("amin%d%s" % (k, ab), ""), r.get("amax%d%s" % (k, ab), "")))
        if lines:
            bon.append({"k": k + 1, "p": props_pack(lines)})
    d["bon"] = bon
    SET_ITEMS[r["set"]].append(d)
sets_out = []
for r, f in zip(sets, set_flags):
    if not r.get("index") or r["index"] == "Expansion" or not SET_ITEMS.get(r["index"]):
        continue
    partial = []
    for k in (2, 3, 4, 5):
        lines = []
        for ab in ("a", "b"):
            code = r.get("PCode%d%s" % (k, ab), "")
            if code:
                lines.extend(render_prop(code, r.get("PParam%d%s" % (k, ab), ""), r.get("PMin%d%s" % (k, ab), ""), r.get("PMax%d%s" % (k, ab), "")))
        if lines:
            partial.append({"k": k, "p": props_pack(lines)})
    full = render_props_cols(r, [("FCode%d" % i, "FParam%d" % i, "FMin%d" % i, "FMax%d" % i) for i in range(1, 9)])
    sets_out.append({"id": r["index"], "n": P(r.get("name", ""), r["index"]), "items": SET_ITEMS[r["index"]], "part": partial, "full": full,
                     "f": f if f else ("chg" if any(i["f"] for i in SET_ITEMS[r["index"]]) else "")})
OUT["sets"] = sets_out

# ---- runewords
rw_flags = diff_flag(runes, vanilla("Runes.txt"), "Name", "runes")
rw_out = []
for r, f in zip(runes, rw_flags):
    if r.get("complete") != "1":
        continue
    rl = [r.get("Rune%d" % i) for i in range(1, 7) if r.get("Rune%d" % i)]
    if not rl:
        continue
    rw_out.append({
        "n": P(r["Name"], r.get("*Rune Name") or r["Name"]),
        "runes": [pack(*item_name(c)) for c in rl], "rc": rl,
        "types": [pack(*type_name(r["itype%d" % i])) for i in range(1, 7) if r.get("itype%d" % i)],
        "ex": [pack(*type_name(r["etype%d" % i])) for i in range(1, 4) if r.get("etype%d" % i)],
        "p": render_props_cols(r, [("T1Code%d" % i, "T1Param%d" % i, "T1Min%d" % i, "T1Max%d" % i) for i in range(1, 8)]),
        "f": f,
    })
OUT["runewords"] = rw_out

# ---- gems / runes / glyphs
gem_flags = diff_flag(gems, vanilla("gems.txt"), "code", "gems")
gem_out = []
for r, f in zip(gems, gem_flags):
    if not r.get("code"):
        continue
    base = ITEMS.get(r["code"])
    gem_out.append({
        "n": pack(*item_name(r["code"])), "c": r["code"], "t": base[1].get("type", "") if base else "",
        "lv": num(base[1].get("level")) if base else 0, "rq": num(base[1].get("levelreq")) if base else 0,
        "w": render_props_cols(r, [("weaponMod%dCode" % i, "weaponMod%dParam" % i, "weaponMod%dMin" % i, "weaponMod%dMax" % i) for i in (1, 2, 3)]),
        "h": render_props_cols(r, [("helmMod%dCode" % i, "helmMod%dParam" % i, "helmMod%dMin" % i, "helmMod%dMax" % i) for i in (1, 2, 3)]),
        "s": render_props_cols(r, [("shieldMod%dCode" % i, "shieldMod%dParam" % i, "shieldMod%dMin" % i, "shieldMod%dMax" % i) for i in (1, 2, 3)]),
        "f": f,
    })
OUT["gems"] = gem_out

# ---- cube recipes
QUAL = {
    "nor": ("Normal", "ノーマル"), "mag": ("Magic", "マジック"), "rar": ("Rare", "レア"), "uni": ("Unique", "ユニーク"),
    "set": ("Set", "セット"), "crf": ("Crafted", "クラフト"), "tmp": ("Tempered", "テンパード"), "hiq": ("Superior", "上質"),
    "low": ("Low quality", "低品質"), "eth": ("Ethereal", "イシリアル"), "noe": ("Non-ethereal", "非イシリアル"),
    "nos": ("No sockets", "ソケット無し"), "bas": ("Basic tier", "ノーマル階級"), "exc": ("Exceptional", "エクセプショナル"),
    "eli": ("Elite", "エリート"), "upg": ("Upgraded tier", "上位階級化"), "nru": ("Not a runeword", "ルーンワード以外"),
    "mod": ("keep input mods", "元アイテムの効果を継承"), "rep": ("repaired", "修理"), "rch": ("recharged", "チャージ回復"),
    "uns": ("sockets removed", "ソケット除去"), "rem": ("mods removed", "効果除去"), "reg": ("regular", "通常"),
    "des": ("destroyed", "破壊"), "ana": ("any", "任意"),
}


def tok_name(tok, is_output=False):
    parts = tok.split(",")
    base = parts[0].strip()
    quals = [q.strip() for q in parts[1:] if q.strip()]
    if base == "any":
        en, ja = "Any item", "任意のアイテム"
    elif base in ("useitem",):
        en, ja = "Input item", "入力アイテム（同一個体）"
    elif base in ("usetype",):
        en, ja = "Item of the input's type", "入力アイテムと同種の新アイテム"
    elif base.lower() in ("cow portal", "pandemonium portal", "pandemonium finale portal", "red portal"):
        en, ja = base, {"cow portal": "カウレベルへのポータル", "pandemonium portal": "パンデモニウムへのポータル",
                        "pandemonium finale portal": "パンデモニウム最終戦へのポータル", "red portal": "赤いポータル"}[base.lower()]
    elif base in ITEMS:
        en, ja = item_name(base)
    elif base in TYPE_EN:
        en, ja = type_name(base)
        en, ja = "any " + en, ja + "（任意）"
    elif base in STR:
        en, ja = L(base)
    else:
        en, ja = base, base
    qe, qj = [], []
    qty = None
    for q in quals:
        if q.startswith("qty="):
            qty = q[4:]
        elif q.startswith("sock="):
            qe.append("Sockets: " + q[5:]); qj.append("ソケット数 " + q[5:])
        elif q.startswith("pre="):
            n_ = num(q[4:]); ae = prefixes[n_]["Name"] if n_ < len(prefixes) else q
            e_, j_ = L(ae, ae); qe.append("prefix: " + e_); qj.append("接頭辞: " + j_)
        elif q.startswith("suf="):
            n_ = num(q[4:]); ae = suffixes[n_]["Name"] if n_ < len(suffixes) else q
            e_, j_ = L(ae, ae); qe.append("suffix: " + e_); qj.append("接尾辞: " + j_)
        elif q.startswith("lvl="):
            qe.append("level " + q[4:]); qj.append("レベル " + q[4:])
        elif q in QUAL:
            qe.append(QUAL[q][0]); qj.append(QUAL[q][1])
        else:
            qe.append(q); qj.append(q)
    e = en + (" [" + ", ".join(qe) + "]" if qe else "")
    j = ja + ("［" + "、".join(qj) + "］" if qj else "")
    if qty:
        e = "%s ×%s" % (e, qty); j = "%s ×%s" % (j, qty)
    return pack(e, j)


OP_TEXT = {
    3: ("Requires player stat %s > %s", "プレイヤーの %s が %s を超えていること"),
    4: ("Requires player stat %s < %s", "プレイヤーの %s が %s 未満であること"),
    6: ("Requires player stat %s = %s", "プレイヤーの %s が %s であること"),
    15: ("Requires input item stat %s > %s", "入力アイテムの %s が %s を超えていること"),
    16: ("Requires input item stat %s < %s", "入力アイテムの %s が %s 未満であること"),
    18: ("Requires input item stat %s = %s", "入力アイテムの %s が %s であること"),
    28: ("Quest recipe (official)", "クエスト用レシピ（公式）"),
}


def stat_display(idx):
    n_ = num(idx)
    if n_ < len(isc_rows):
        r = isc_rows[n_]
        if r.get("descstrpos"):
            en, ja = L(r["descstrpos"])
            en = re.sub(r"%\+?[dis]%?%?", "", en).strip() or r["Stat"]
            ja = re.sub(r"%\+?[0-9dis]%?%?", "", ja).strip() or r["Stat"]
            return (en, ja)
        return (r["Stat"], r["Stat"])
    return (str(idx), str(idx))


cube_out = []
n_off_cube = official_count("cubemain")
for i, r in enumerate(cube):
    if r.get("enabled") != "1":
        continue
    ins = [tok_name(r["input %d" % k]) for k in range(1, 8) if r.get("input %d" % k)]
    outs = []
    for pre in ("", "b ", "c "):
        o = r.get(("output" if not pre else "output " + pre.strip()), "")
        if not o:
            continue
        mods = render_props_cols(r, [("%smod %d" % (pre, k), "%smod %d param" % (pre, k), "%smod %d min" % (pre, k), "%smod %d max" % (pre, k)) for k in range(1, 6)])
        outs.append({"o": tok_name(o, True), "p": mods, "lvl": r.get("%slvl" % pre, ""), "plvl": r.get("%splvl" % pre, ""), "ilvl": r.get("%silvl" % pre, "")})
    cond = None
    op = num(r.get("op"))
    if op:
        t = OP_TEXT.get(op, ("op %d %%s %%s" % op, "op %d %%s %%s" % op))
        if op == 28:
            cond = pack(*t)
        else:
            se, sj = stat_display(r.get("param"))
            cond = pack(t[0] % (se, r.get("value")), t[1] % (sj, r.get("value")))
    cls = r.get("class", "")
    cube_out.append({"d": r.get("description", ""), "i": ins, "o": outs, "cond": cond, "cls": cls,
                     "diff": r.get("min diff", ""), "f": "new" if i >= n_off_cube else ""})
OUT["cube"] = cube_out

# ---- affixes
def affix_rows(rows, table):
    fl = diff_flag(rows, vanilla(table + ".txt"), "Name", table)
    out = []
    n_off = official_count(table)
    for i, r in enumerate(rows):
        if not r.get("Name") or r.get("spawnable") != "1":
            continue
        out.append({
            "n": P(r["Name"], r["Name"]), "lv": num(r.get("level")), "ml": num(r.get("maxlevel")), "rq": num(r.get("levelreq")),
            "fq": num(r.get("frequency")), "rare": r.get("rare") == "1", "cls": r.get("class", ""),
            "p": render_props_cols(r, [("mod%dcode" % k, "mod%dparam" % k, "mod%dmin" % k, "mod%dmax" % k) for k in (1, 2, 3)]),
            "it": [pack(*type_name(r["itype%d" % k])) for k in range(1, 8) if r.get("itype%d" % k)],
            "et": [pack(*type_name(r["etype%d" % k])) for k in range(1, 6) if r.get("etype%d" % k)],
            "f": "new" if i >= n_off else fl[i],
        })
    return out


OUT["prefixes"] = affix_rows(prefixes, "magicprefix")
OUT["suffixes"] = affix_rows(suffixes, "magicsuffix")

# ---- levels & monsters
lv_flags = diff_flag(levels, vanilla("Levels.txt"), "Id", "levels")
mon_where = defaultdict(lambda: {"n": set(), "h": set(), "u": set()})
lv_out = []
for r, f in zip(levels, lv_flags):
    if not r.get("Name") or r["Name"] == "Null":
        continue
    nm = L(r.get("LevelName", ""), r["Name"]) if r.get("LevelName") else (r["Name"], r["Name"])
    mons = [r["mon%d" % k] for k in range(1, 26) if r.get("mon%d" % k)]
    nmons = [r["nmon%d" % k] for k in range(1, 26) if r.get("nmon%d" % k)]
    umons = [r["umon%d" % k] for k in range(1, 26) if r.get("umon%d" % k)]
    for m in mons:
        mon_where[m]["n"].add(r["Id"])
    for m in nmons:
        mon_where[m]["h"].add(r["Id"])
    for m in umons:
        mon_where[m]["u"].add(r["Id"])
    lv_out.append({
        "id": r["Id"], "n": pack(*nm), "act": num(r.get("Act")) + 1,
        "ml": [num(r.get("MonLvlEx") or r.get("MonLvl")), num(r.get("MonLvlEx(N)") or r.get("MonLvl(N)")), num(r.get("MonLvlEx(H)") or r.get("MonLvl(H)"))],
        "wp": r.get("Waypoint") not in ("", "255"), "mons": [pack(*mon_name(m)) for m in mons], "nmons": [pack(*mon_name(m)) for m in nmons],
        "umons": [pack(*mon_name(m)) for m in umons], "f": f, "den": [num(r.get("MonDen")), num(r.get("MonDen(N)")), num(r.get("MonDen(H)"))],
    })
OUT["levels"] = lv_out
LV_NAME = {l["id"]: l["n"] for l in lv_out}

mon_flags = diff_flag(monstats, vanilla("monstats.txt"), "Id", "monstats")
su_by_class = defaultdict(list)
su_out = []
su_flags = diff_flag(superuniques, vanilla("SuperUniques.txt"), "Superunique", "superuniques")
for r, f in zip(superuniques, su_flags):
    if not r.get("Superunique"):
        continue
    su_by_class[r["Class"]].append(P(r["Name"], r["Superunique"]))
    su_out.append({"n": P(r["Name"], r["Superunique"]), "cls": pack(*mon_name(r["Class"])), "f": f,
                   "mods": [r.get("Mod%d" % k) for k in (1, 2, 3) if r.get("Mod%d" % k) and r.get("Mod%d" % k) != "0"]})
OUT["superuniques"] = su_out


def res(r, sfx):
    return [num(r.get("Res%s%s" % (k, sfx))) for k in ("Dm", "Ma", "Fi", "Li", "Co", "Po")]


mon_out = []
for (r, f) in zip(monstats, mon_flags):
    if r.get("enabled") != "1" or not r.get("Id"):
        continue
    w = mon_where.get(r["Id"])
    nm = L(r["NameStr"], r["Id"])
    mon_out.append({
        "id": r["Id"], "n": pack(*nm), "t": r.get("MonType", ""), "t2": r.get("MonType2", ""),
        "lv": [num(r.get("Level")), num(r.get("Level(N)")), num(r.get("Level(H)"))],
        "hp": [[num(r.get("minHP")), num(r.get("maxHP"))], [num(r.get("MinHP(N)")), num(r.get("MaxHP(N)"))], [num(r.get("MinHP(H)")), num(r.get("MaxHP(H)"))]],
        "dmg": [[num(r.get("A1MinD")), num(r.get("A1MaxD"))], [num(r.get("A1MinD(N)")), num(r.get("A1MaxD(N)"))], [num(r.get("A1MinD(H)")), num(r.get("A1MaxD(H)"))]],
        "res": [res(r, ""), res(r, "(N)"), res(r, "(H)")],
        "boss": r.get("boss") == "1", "kill": r.get("killable") == "1", "npc": r.get("npc") == "1",
        "where": sorted(w["n"], key=int) if w else [], "whereh": sorted(w["h"], key=int) if w else [], "whereu": sorted(w["u"], key=int) if w else [],
        "su": su_by_class.get(r["Id"], []), "f": f, "xp": [num(r.get("Exp")), num(r.get("Exp(N)")), num(r.get("Exp(H)"))],
    })
OUT["monsters"] = mon_out
OUT["lvnames"] = LV_NAME

# ---- misc facts
OUT["difficulty"] = [{"n": d["Name"], "res": d.get("ResistPenalty"), "dxp": d.get("DeathExpPenalty"), "msb": d.get("MonsterSkillBonus"),
                      "ud": d.get("UniqueDamageBonus"), "cd": d.get("ChampionDamageBonus"), "floor": d.get("ResistFloor")} for d in difficulty]
OUT["maxlvl"] = experience[0].get("Amazon")
OUT["exp"] = [{"l": num(e["Level"]), "x": e.get("Amazon")} for e in experience[1:] if e.get("Level", "").isdigit() and num(e["Level"]) in (10, 20, 30, 40, 50, 60, 70, 80, 90, 99, 100, 150, 200, 250, 300, 400, 500, 600, 700, 750)]
OUT["counts"] = {
    "uniques": len(uni_out), "souls": len(soul_out), "sets": len(sets_out), "setitems": sum(len(s["items"]) for s in sets_out),
    "runewords": len(rw_out), "gems": len(gem_out), "cube": len(cube_out), "items": len(item_out),
    "items_new": sum(1 for i in item_out if i["f"] == "new"), "prefixes": len(OUT["prefixes"]), "suffixes": len(OUT["suffixes"]),
    "monsters": len(mon_out), "monsters_new": sum(1 for m in mon_out if m["f"] == "new"), "levels": len(lv_out),
    "skills_new": sum(1 for c in classes for s in c["sk"] if s["f"] == "new"), "superuniques": len(su_out),
    "uniques_new": sum(1 for u in uni_out if u["f"] == "new"), "runewords_new": sum(1 for r in rw_out if r["f"] == "new"),
    "sets_new": sum(1 for s in sets_out if s["f"] == "new"), "gems_new": sum(1 for g in gem_out if g["f"] == "new"),
    "cube_new": sum(1 for c in cube_out if c["f"] == "new"), "prefixes_new": sum(1 for a in OUT["prefixes"] if a["f"] == "new"),
    "suffixes_new": sum(1 for a in OUT["suffixes"] if a["f"] == "new"), "levels_chg": sum(1 for l in lv_out if l["f"]),
}
OUT["build"] = {"zip": sorted(p.name for p in (ROOT / "dist").glob("nez-mod-*.zip"))[-1] if (ROOT / "dist").exists() else "", "date": "2026-09-06"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "nez-spoiler.html"))
    args = ap.parse_args()
    tpl = open(TEMPLATE, encoding="utf-8").read()
    data = json.dumps(OUT, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("</", "<\\/")
    html = tpl.replace("/*__DATA__*/", "const D=" + data + ";")
    Path(args.out).write_text(html, encoding="utf-8")
    print("wrote", args.out, "%.1f MB" % (len(html.encode("utf-8")) / 1e6))
    print(json.dumps(OUT["counts"], indent=1))


if __name__ == "__main__":
    main()
