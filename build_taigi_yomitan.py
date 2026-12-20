"""Convert ChhoeTaigi CSVs into Yomitan dictionaries (Taigi -> Chinese definitions).

Usage: python3 -I build_taigi_yomitan.py <data_dir> <out_dir>

Tone colours reuse colorize() from the taigi-anki project (tools/tones.py), so the
dictionary and the Anki cards share the same tone and sandhi rules: Hanji are
coloured by the spoken tone (rule-based sandhi), Tâi-lô by the written tone.
Each coloured syllable is a span with data-sc-tone="0..9"; styles.css colours them.
"""
import csv, json, os, re, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
# tones.py: the taigi-anki project's copy when it sits next to this folder, else the copy in this repo
_anki = os.path.join(os.path.dirname(HERE), "taigi-anki", "tools")
TONES_DIR = os.environ.get("TAIGI_TONES_DIR") or (_anki if os.path.exists(os.path.join(_anki, "tones.py")) else HERE)
sys.path.insert(0, TONES_DIR)
from tones import colorize  # noqa: E402

PUBLIC = "--public" in sys.argv  # release build: adds the update links
DATA, OUT = [a for a in sys.argv[1:] if not a.startswith("--")][:2]
RELEASE = "https://github.com/rodrigo-suarezmajor/taigi-yomitan/releases/latest/download"
os.makedirs(OUT, exist_ok=True)
REV = "2026-12-20.2"

PAREN = re.compile(r"[（(][^)）]*[)）]")


def clean_reading(s):
    """'tsi̍t(替)' -> 'tsi̍t'; strips '--' neutral-tone prefix markers at the start."""
    s = PAREN.sub("", s or "").strip().lstrip("-").strip()
    return s.lower()


def readings(field):
    return [r for r in (clean_reading(x) for x in (field or "").split("/")) if r]


def split_list(field):
    return [x.strip() for x in re.split(r"[、/,，]", field or "") if x.strip()]


def sc(content):
    # lang: otherwise Yomitan guesses Japanese for the Han text (Japanese glyph shapes)
    return {"type": "structured-content", "content": {"tag": "div", "lang": "zh-Hant", "content": content}}


TONE_SPAN = re.compile(r'<span class="t(\d)">(.*?)</span>')


def html_to_nodes(html):
    """colorize() HTML -> structured-content nodes, one span per syllable with data-sc-tone."""
    nodes, pos = [], 0
    for m in TONE_SPAN.finditer(html):
        if m.start() > pos:
            nodes.append(html[pos:m.start()])
        nodes.append({"tag": "span", "data": {"tone": m.group(1)}, "content": m.group(2)})
        pos = m.end()
    if pos < len(html):
        nodes.append(html[pos:])
    return nodes


PLAIN = False  # True while building the public 教育部 dictionary: no tone colours, entries as published


def toned(hanji, tailo):
    """(Hanji nodes coloured by spoken tone, Tâi-lô nodes coloured by written tone), or None."""
    if PLAIN:
        return None
    try:
        r = colorize(hanji, tailo)
    except Exception:
        return None
    return (html_to_nodes(r[0]), html_to_nodes(r[1])) if r else None


def head_line(hanji, rds):
    """Coloured headword + all its readings, e.g. 二步七仔 jī-pōo-tshit-á / lī-pōo-tshit-á."""
    han, romans = None, []
    for rd in rds:
        t = toned(hanji, rd)
        if t:
            han = han or t[0]
            romans.append(t[1])
    if not han:
        return None
    content = [{"tag": "span", "style": {"fontSize": "120%", "marginRight": "0.5em"}, "content": han}]
    for i, r in enumerate(romans):
        if i:
            content.append(" / ")
        content.append({"tag": "span", "content": r})
    return {"tag": "div", "data": {"taigi": "head"}, "style": {"marginBottom": "0.2em"}, "content": content}


LATIN = "A-Za-zÀ-ɏḀ-ỿ"
EXAMPLE = re.compile(rf"^(?P<han>[^{LATIN}]+?)\s*(?P<rom>[{LATIN}].*?)\s*(?:[（(](?P<tr>[^()（）]*)[)）])?\s*$")


def example_nodes(e):
    """'講著…二步七仔！Kóng-tio̍h … (說到…)' -> coloured Hanji + coloured Tâi-lô + translation."""
    m = EXAMPLE.match(e)
    if m:
        t = toned(m.group("han").strip(), m.group("rom").strip())
        if t:
            out = ["例：", *t[0], " ", {"tag": "span", "content": t[1]}]
            if m.group("tr"):
                out.append({"tag": "span", "style": {"color": "#888"}, "content": f" ({m.group('tr')})"})
            return out
    return "例：" + e


def line(label, text, style=None):
    node = {"tag": "div", "content": [{"tag": "span", "style": {"fontWeight": "bold"}, "content": label}, text]}
    if style:
        node["style"] = style
    return node


SMALL = {"fontSize": "85%"}
SENSE = re.compile(r"(?<!\d)(\d{1,2})\.(?=【)")


def moe_senses(text):
    text = (text or "").replace("　", " ").strip()
    parts = [p.strip() for p in SENSE.split(text)]
    if len(parts) == 1:
        return [parts[0]] if parts[0] else []
    # parts: [pre, n, body, n, body, ...]
    out = [parts[i + 1] for i in range(1, len(parts) - 1, 2)]
    if parts[0]:
        out.insert(0, parts[0])
    return out


def sense_node(body):
    # split off examples (例：...) and near-synonym markers ([近] ...)
    m = re.split(r"例：", body, maxsplit=1)
    head, ex = m[0].strip(), (m[1].strip() if len(m) > 1 else "")
    near = ""
    for src in ("head", "ex"):
        val = head if src == "head" else ex
        mm = re.split(r"\s*\[近\]\s*", val, maxsplit=1)
        if len(mm) > 1:
            near = mm[1].strip()
            if src == "head":
                head = mm[0].strip()
            else:
                ex = mm[0].strip()
    pos = ""
    pm = re.match(r"^【([^】]+)】\s*", head)
    if pm:
        pos, head = pm.group(1), head[pm.end():]
    content = []
    if pos:
        content.append({"tag": "span", "style": {"fontSize": "80%", "color": "#888", "marginRight": "0.4em"}, "content": f"[{pos}]"})
    content.append(head)
    li = [{"tag": "div", "content": content}]
    if ex:
        for e in re.split(r"(?<=[)）])、", ex):
            e = e.strip(" 、。")
            if e:
                li.append({"tag": "div", "style": {**SMALL, "marginLeft": "0.8em"}, "content": example_nodes(e)})
    if near:
        li.append({"tag": "div", "style": {**SMALL, "marginLeft": "0.8em"}, "content": "近：" + near})
    return {"tag": "li", "content": li}


# Same palette as the Taigi Mining note type (light, and .nightMode for dark).
LIGHT = {1: "#e03131", 2: "#9c36b5", 3: "#d9a100", 4: "#4dabf7", 5: "#2b8a3e", 7: "#f76707", 8: "#1c3fae", 9: "#c2255c", 0: "#868e96"}
DARK = {1: "#ff6b6b", 2: "#da77f2", 3: "#ffd43b", 4: "#a5d8ff", 5: "#69db7c", 7: "#ff922b", 8: "#748ffc", 9: "#f783ac", 0: "#adb5bd"}
STYLES = "\n".join(
    [f'[data-sc-tone="{t}"] {{ color: {c}; }}' for t, c in LIGHT.items()]
    + [f':root[data-theme=dark] & [data-sc-tone="{t}"] {{ color: {c}; }}' for t, c in DARK.items()]) + "\n"


def write_dict(name, title, description, attribution, entries):
    path = os.path.join(OUT, f"{name}.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        index = {
            "title": title,
            "revision": REV,
            "format": 3,
            "sequenced": True,
            "author": "ChhoeTaigi 找台語 (converted for Yomitan)",
            "url": "https://github.com/ChhoeTaigi/ChhoeTaigiDatabase",
            "description": description,
            "attribution": attribution,
        }
        if PUBLIC:
            index.update({"isUpdatable": True, "indexUrl": f"{RELEASE}/{name}.index.json",
                          "downloadUrl": f"{RELEASE}/{name}.zip", "sourceLanguage": "nan", "targetLanguage": "zh"})
            with open(os.path.join(OUT, f"{name}.index.json"), "w", encoding="utf-8") as f:
                json.dump(index, f, ensure_ascii=False)
        z.writestr("index.json", json.dumps(index, ensure_ascii=False))
        z.writestr("styles.css", STYLES)
        for i in range(0, len(entries), 10000):
            z.writestr(f"term_bank_{i // 10000 + 1}.json", json.dumps(entries[i:i + 10000], ensure_ascii=False))
    print(f"{path}: {len(entries)} entries, {os.path.getsize(path) // 1024} KiB")


def rows(fname):
    with open(os.path.join(DATA, fname), encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def norm(poj):
    """Numbered POJ -> reading key, same as build_taigi_freq.py."""
    s = re.sub(r"[（(][^)）]*[)）]", "", (poj or "").split("/")[0]).lower()
    s = re.sub(r"[\s\-]+", "-", s).strip("-").replace("ou", "oo")
    return "-".join(re.sub(r"[14]$", "", x) for x in s.split("-") if x)


# Corpus counts per (headword, reading) from build_taigi_freq.py: the most used reading comes first.
RF_PATH = os.path.join(DATA, "reading_freq.json")
READING_FREQ = json.load(open(RF_PATH, encoding="utf-8")) if os.path.exists(RF_PATH) else {}


class Merged:
    """One entry per headword: every reading and sense of that written form in a single popup entry,
    ordered by how often each reading occurs in the corpus (dictionary order for ties).
    Reading field = the most frequent reading; all readings show in the head lines."""

    def __init__(self):
        self.items = {}  # headword -> {"seq", "score", "parts": [(rkey, reading, blocks)], "keys": set()}

    def add(self, expr, reading, blocks, seq, score=0, key=None, rkey=""):
        expr = (expr or "").strip()
        if not expr:
            return
        it = self.items.setdefault(expr, {"seq": seq, "score": score, "parts": [], "keys": set()})
        it["score"] = max(it["score"], score)
        if key in it["keys"]:
            return
        it["keys"].add(key)
        it["parts"].append((rkey, reading or "", blocks))

    def entries(self):
        out = []
        for h, it in self.items.items():
            rf = READING_FREQ.get(h, {})
            parts = sorted(it["parts"], key=lambda p: -rf.get(p[0], 0))
            blocks = []
            for _, _, b in parts:
                if blocks:
                    blocks.append({"tag": "div", "style": {"borderStyle": "solid none none none", "borderWidth": "1px 0 0 0", "borderColor": "#8884", "marginTop": "0.4em", "marginBottom": "0.4em"}})
                blocks += b
            rd = parts[0][1]
            out.append([h, rd if rd != h else "", "", "", it["score"], [sc(blocks)], it["seq"], ""])
        return out


# ---------- 1. 教育部臺灣台語常用詞辭典 ----------
def build_moe():
    # The public build (--public) keeps the dictionary as published (CC BY-ND): one entry per dictionary
    # entry and reading, in the dictionary's order, without tone colours.
    global PLAIN
    PLAIN = PUBLIC
    m, plain_entries, seen = Merged(), [], set()
    for r in rows("KauiokpooTaigiSutian.csv"):
        seq = int(r["DictWordID"])
        hanji = r["HanLoTaibunKip"].strip()
        rds = readings(r["KipUnicode"])
        content = [x for x in [head_line(hanji, rds)] if x]
        senses = moe_senses(r["KaisoehHanLoKip"])
        if senses and not (len(senses) == 1 and senses[0].startswith("附錄")):
            content.append({"tag": "ol", "content": [sense_node(s) for s in senses]})
        elif senses:
            content.append({"tag": "div", "content": senses[0]})
        if r["HoaBun"]:
            content.append(line("華語：", r["HoaBun"], SMALL))
        if r["KipUnicodeOthers"]:
            content.append(line("又音：", r["KipUnicodeOthers"].replace("/", "、"), SMALL))
        if r["KipDictHanjiTaibunOthers"]:
            content.append(line("異用字：", r["KipDictHanjiTaibunOthers"], SMALL))
        if r["Synonym"]:
            content.append(line("近義：", r["Synonym"], SMALL))
        if r["Opposite"]:
            content.append(line("反義：", r["Opposite"], SMALL))
        if r["KipDictDialects"]:
            content.append(line("各地講法：", r["KipDictDialects"], SMALL))
        if r["PojUnicode"]:
            content.append(line("白話字：", "、".join(readings(r["PojUnicode"])), {**SMALL, "color": "#888"}))
        score = 10 if r["KipDictWordProperty"] != "附-百家姓" else -10
        heads = [hanji] + [h for h in split_list(r["KipDictHanjiTaibunOthers"]) if h != hanji]
        for k, h in enumerate(heads):
            hseq = seq if k == 0 else 10_000_000 + seq * 100 + k
            if PLAIN:
                for rd in rds or [""]:
                    if h and (h, rd, hseq) not in seen:
                        seen.add((h, rd, hseq))
                        plain_entries.append([h, rd if rd != h else "", "", "", score, [sc(content)], hseq, ""])
            else:
                m.add(h, rds[0] if rds else "", content, hseq, score, key=seq, rkey=norm(r.get("PojInput")))
    PLAIN = False
    write_dict(
        "taigi-moe", "教育部台語辭典",
        "教育部臺灣台語常用詞辭典 — 漢字台文、教育部羅馬拼音、華文解說kap例句。",
        "© 中華民國教育部, CC BY-ND 3.0 TW (https://sutian.moe.edu.tw). Data via ChhoeTaigi 找台語. "
        "Entries are reproduced as published, converted to the Yomitan format.",
        plain_entries if PUBLIC else m.entries())


# ---------- 2. 台華線頂對照典 / 3. iTaigi ----------
def build_pairs(fname, name, title, description, attribution, seq_offset):
    groups = {}  # (headword, readings) -> {"seq", "hoabun": [], "poj": [], "by": []}
    for r in rows(fname):
        hoabun = (r.get("HoaBun") or "").strip()
        if not hoabun:
            continue
        rds = tuple(readings(r["KipUnicode"]))
        heads = [x.strip() for x in (r.get("HanLoTaibunKip") or "").split("/") if x.strip()] or [r["KipUnicode"]]
        for h in heads:
            g = groups.setdefault((h, rds), {"seq": seq_offset + int(r["DictWordID"]), "hoabun": [], "poj": [], "by": [],
                                               "rkey": norm(r.get("PojInput"))})
            for x in hoabun.split("/"):
                if x.strip() and x.strip() not in g["hoabun"]:
                    g["hoabun"].append(x.strip())
            for x in readings(r.get("PojUnicode")):
                if x not in g["poj"]:
                    g["poj"].append(x)
            by = r.get("DataProvidedBy") or ""
            if by and by != "匿名" and by not in g["by"]:
                g["by"].append(by)
    m = Merged()
    for (h, rds), g in groups.items():
        content = [x for x in [head_line(h, list(rds))] if x]
        content.append({"tag": "div", "content": "、".join(g["hoabun"])})
        if g["poj"]:
            content.append(line("白話字：", "、".join(g["poj"]), {**SMALL, "color": "#888"}))
        if g["by"]:
            content.append(line("提供：", "、".join(g["by"]), {**SMALL, "color": "#888"}))
        m.add(h, rds[0] if rds else "", content, g["seq"], key=rds, rkey=g["rkey"])
    write_dict(name, title, description, attribution, m.entries())


build_moe()
build_pairs(
    "TaihoaSoanntengTuichiautian.csv", "taigi-taihoa", "台華線頂對照典",
    "台文華文線頂辭典 — 台語詞kap對應華文。",
    "鄭良偉、楊允言 et al., CC BY-SA 4.0. Data via ChhoeTaigi 找台語.", 1_000_000)
build_pairs(
    "iTaigiHoataiTuichiautian.csv", "taigi-itaigi", "iTaigi 華台對照典",
    "iTaigi 華台對照典 — 台語詞kap對應華文。",
    "iTaigi, CC0. Data via ChhoeTaigi 找台語.", 2_000_000)
