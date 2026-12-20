"""Convert ChhoeTaigi CSVs into Yomitan dictionaries (Taigi -> Chinese definitions).

Usage: python3 -I build_taigi_yomitan.py <data_dir> <out_dir>

Tone colours reuse colorize() from the taigi-anki project (tools/tones.py), so the
dictionary and the Anki cards share the same tone and sandhi rules: Hanji are
coloured by the spoken tone (rule-based sandhi), Tâi-lô by the written tone.
Each coloured syllable is a span with data-sc-tone="0..9"; styles.css colours them.
"""
import csv, json, os, re, sys, unicodedata, zipfile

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
REV = "2026-12-21.4"

PAREN = re.compile(r"[（(][^)）]*[)）]")


def clean_reading(s):
    """'tsi̍t(替)' -> 'tsi̍t'; strips '--' neutral-tone prefix markers at the start."""
    s = PAREN.sub("", s or "").strip().lstrip("-").strip()
    return s.lower()


def readings(field):
    return [r for r in (clean_reading(x) for x in re.split(r"[/、]", field or "")) if r]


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


PLAIN = PUBLIC  # release builds carry no tone colours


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
        if not PLAIN:
            z.writestr("styles.css", STYLES)
        for i in range(0, len(entries), 10000):
            z.writestr(f"term_bank_{i // 10000 + 1}.json", json.dumps(entries[i:i + 10000], ensure_ascii=False))
    print(f"{path}: {len(entries)} entries, {os.path.getsize(path) // 1024} KiB")


def rows(fname):
    with open(os.path.join(DATA, fname), encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


# ---------- 1. 教育部臺灣台語常用詞辭典 ----------
def build_moe():
    # Kept as published (CC BY-ND): one entry per dictionary entry and reading, in the dictionary's order.
    plain_entries, seen, alt_entries = [], set(), []
    # Entries of the same Hanji that name each other's reading as 又音 (千: tshian 文 / tshing 白) are one word
    # with several readings: they share a sequence number, so Yomitan can show them as one entry.
    all_rows = list(rows("KauiokpooTaigiSutian.csv"))
    group = {int(r["DictWordID"]): int(r["DictWordID"]) for r in all_rows}

    def find(x):
        while group[x] != x:
            group[x] = group[group[x]]
            x = group[x]
        return x
    by_hanji = {}
    for r in all_rows:
        main = set(readings(r["KipUnicode"]))
        by_hanji.setdefault(r["HanLoTaibunKip"].strip(), []).append(
            (int(r["DictWordID"]), main, main | set(readings(r["KipUnicodeOthers"].replace("、", "/")))))
    for same in by_hanji.values():
        for i, (ida, ma, alla) in enumerate(same):
            for idb, mb, allb in same[i + 1:]:
                if ma & allb or mb & alla:
                    a_, b_ = find(ida), find(idb)
                    group[max(a_, b_)] = min(a_, b_)
    for r in all_rows:
        row_id = int(r["DictWordID"])
        seq = find(row_id)
        hanji = r["HanLoTaibunKip"].strip()
        rds = readings(r["KipUnicode"])
        # coloured line (own builds): the entry's reading first, then its 又音
        alt_rds = [x for x in readings(r["KipUnicodeOthers"].replace("、", "/")) if x not in rds]
        content = [x for x in [head_line(hanji, rds + alt_rds)] if x]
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
            # 又音 (alternative readings) are entries of the same word too: with this dictionary as Yomitan's
            # main dictionary and "Group related terms", entries of any dictionary under either reading
            # then show as one word.
            others = [x for x in readings(r["KipUnicodeOthers"].replace("、", "/")) if x not in rds]
            for rd in rds or [""]:
                if h and (h, rd, hseq, row_id) not in seen:
                    seen.add((h, rd, hseq, row_id))
                    seen.add((h, rd, hseq))
                    plain_entries.append([h, rd if rd != h else "", "", "", score, [sc(content)], hseq, ""])
            for rd in others:
                alt_entries.append((h, rd, hseq, score, content))
    for h, rd, hseq, score, content in alt_entries:  # a 又音 that no entry of the word has as its own reading
        if h and (h, rd, hseq) not in seen:
            seen.add((h, rd, hseq))
            plain_entries.append([h, rd if rd != h else "", "", "", score, [sc(content)], hseq, ""])
    write_dict(
        "taigi-moe", "教育部台語辭典",
        "教育部臺灣台語常用詞辭典 — 漢字台文、教育部羅馬拼音、華文解說kap例句。",
        "© 中華民國教育部, CC BY-ND 3.0 TW (https://sutian.moe.edu.tw). Data via ChhoeTaigi 找台語. "
        "Entries are reproduced as published, converted to the Yomitan format.",
        plain_entries)


# ---------- 2. 台華線頂對照典 / 3. iTaigi ----------
def build_pairs(fname, name, title, description, attribution, seq_offset):
    entries, seen = [], set()
    for r in rows(fname):
        seq = seq_offset + int(r["DictWordID"])
        hoabun = (r.get("HoaBun") or "").strip()
        if not hoabun:
            continue
        rds = readings(r["KipUnicode"])
        heads = [x.strip() for x in (r.get("HanLoTaibunKip") or "").split("/") if x.strip()]
        content = [x for x in [head_line(heads[0], rds) if heads else None] if x]
        content.append({"tag": "div", "content": hoabun})
        if r.get("PojUnicode"):
            content.append(line("白話字：", "、".join(readings(r["PojUnicode"])), {**SMALL, "color": "#888"}))
        if r.get("DataProvidedBy") and r["DataProvidedBy"] != "匿名":
            content.append(line("提供：", r["DataProvidedBy"], {**SMALL, "color": "#888"}))
        for h in heads or [r["KipUnicode"]]:
            for rd in rds or [""]:
                if h and (h, rd, seq) not in seen:
                    seen.add((h, rd, seq))
                    entries.append([h, rd if rd != h else "", "", "", 0, [sc(content)], seq, ""])
    write_dict(name, title, description, attribution, entries)


build_moe()
build_pairs(
    "TaihoaSoanntengTuichiautian.csv", "taigi-taihoa", "台華線頂對照典",
    "台文華文線頂辭典 — 台語詞kap對應華文。",
    "鄭良偉、楊允言 et al., CC BY-SA 4.0. Data via ChhoeTaigi 找台語.", 1_000_000)
build_pairs(
    "iTaigiHoataiTuichiautian.csv", "taigi-itaigi", "iTaigi 華台對照典",
    "iTaigi 華台對照典 — 台語詞kap對應華文。",
    "iTaigi, CC0. Data via ChhoeTaigi 找台語.", 2_000_000)


# ---------- 4. Maryknoll 台英辭典 / 5. Embree 台英辭典 (Taigi -> English) ----------
# These two list words by romanization only, with a Mandarin equivalent (HoaBun). To find them from Hanji
# text, each entry gets the Taigi Hanji that the other three dictionaries write for the same Tâi-lô reading
# (preferring the form equal to, or sharing a character with, the Mandarin equivalent); if no dictionary
# has the reading, the Mandarin equivalent itself is the headword. The romanization is a headword too.
def reading_key(s):
    return re.sub(r"[\s\-]+", "-", clean_reading(s)).strip("-")


HANJI_ONLY = re.compile(r"^[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]+$")


def hanji_by_reading():
    idx = {}
    for fname in ("KauiokpooTaigiSutian.csv", "TaihoaSoanntengTuichiautian.csv", "iTaigiHoataiTuichiautian.csv"):
        for r in rows(fname):
            forms = [x.strip() for x in re.split(r"[/、]", r.get("HanLoTaibunKip") or "") if HANJI_ONLY.match(x.strip())]
            for rd in (r.get("KipUnicode") or "").split("/"):
                k = reading_key(rd)
                if k:
                    for h in forms:
                        idx.setdefault(k, []).append(h)  # 教育部 forms come first
    return {k: list(dict.fromkeys(v)) for k, v in idx.items()}


def build_english(fname, name, title, description, attribution, seq_offset, idx):
    entries, seen, n_dict, n_hoa = [], set(), 0, 0
    for r in rows(fname):
        eng = (r.get("EngBun") or "").strip()
        if not eng:
            continue
        seq = seq_offset + int(r["DictWordID"])
        kip = r["KipUnicode"] or ""
        hoabun = [x.strip() for x in re.split(r"[/、,，;；]", r.get("HoaBun") or "") if x.strip()]
        # "bû-huat, bô huat-tōo" = 無法，沒辦法: alternatives in one field, each with its own Mandarin
        # equivalent. Sentences and proverbs (capitalised) also contain commas and stay whole.
        alts = [x.strip() for x in kip.split(",")]
        paired = len(alts) > 1 and len(alts) == len(hoabun) and not kip[:1].isupper()
        rds = [clean_reading(x) for x in alts if clean_reading(x)] if paired else readings(kip)
        # "má-siān/siōng" = má-siān or má-siōng: a shorter alternative replaces the last syllables
        if not paired and len(rds) > 1 and " " not in rds[0]:
            first = rds[0].split("-")
            rds = [rds[0]] + ["-".join(first[:-len(x.split("-"))] + x.split("-"))
                              if " " not in x and len(x.split("-")) < len(first) else x for x in rds[1:]]
        by_reading = {}  # reading -> headwords
        for k, rd in enumerate(rds):
            own = [hoabun[k]] if paired else hoabun
            cands = idx.get(reading_key(rd), [])
            same = [h for h in cands if h in own]
            share = [h for h in cands if any(set(h) & set(x) for x in own)]
            by_reading[rd] = list(dict.fromkeys(same or share[:2] or cands[:1]))
        if any(by_reading.values()):
            n_dict += 1
        fallback = [x for x in hoabun if HANJI_ONLY.match(x)]
        for k, rd in enumerate(rds):
            if not by_reading[rd]:
                by_reading[rd] = ([hoabun[k]] if HANJI_ONLY.match(hoabun[k]) else []) if paired else fallback[:1]
        if not any(by_reading.values()):
            by_reading = {rd: [] for rd in rds}
        elif not n_dict or not any(idx.get(reading_key(rd)) for rd in rds):
            n_hoa += 1
        content = []
        pos = (r.get("Abbreviation") or "").strip()
        first = [{"tag": "span", "style": {"fontSize": "80%", "color": "#888", "marginRight": "0.4em"}, "content": f"[{pos}]"}] if pos else []
        content.append({"tag": "div", "content": first + [eng]})
        if r.get("HoaBun"):
            content.append(line("華語：", r["HoaBun"], SMALL))
        for label, col in (("Classifier: ", "NounClassifier"), ("Reduplication: ", "Reduplication"),
                           ("Synonym: ", "Synonym"), ("Cf. ", "Confer")):
            if (r.get(col) or "").strip():
                content.append(line(label, r[col].strip(), SMALL))
        if r.get("PojUnicode"):
            content.append(line("白話字：", "、".join(readings(r["PojUnicode"])), {**SMALL, "color": "#888"}))
        gloss = [sc(content)]
        for rd in rds or [""]:
            for h in by_reading.get(rd, []) + ([rd] if rd else []):
                if (h, rd, seq) not in seen:
                    seen.add((h, rd, seq))
                    head = head_line(h, [rd]) if (not PLAIN and h != rd) else None  # own builds: tone-coloured line
                    entries.append([h, rd if rd != h else "", "", "", 0, [sc([head] + content)] if head else gloss, seq, ""])
    print(f"{name}: Hanji from the Taigi dictionaries for {n_dict} entries, from the Mandarin equivalent for {n_hoa}")
    write_dict(name, title, description, attribution, entries)


ENG = [("MaryknollTaiengSutian.csv", "taigi-maryknoll", "Maryknoll 台英辭典",
        "Maryknoll Taiwanese-English Dictionary (1976): Taigi words with English definitions.",
        "Maryknoll Language Service Center, CC BY-NC-SA 3.0 TW. Data via ChhoeTaigi 找台語. Hanji headwords added "
        "by matching the reading against 教育部台語辭典, 台華線頂對照典 and iTaigi.", 3_000_000),
       ("EmbreeTaiengSutian.csv", "taigi-embree", "Embree 台英辭典",
        "Bernard L. M. Embree, A Dictionary of Southern Min (1973): Taigi words with English definitions.",
        "Bernard L. M. Embree, CC BY-NC-SA 3.0 TW. Data via ChhoeTaigi 找台語 (digitized by 楊允言). Hanji headwords "
        "added by matching the reading against 教育部台語辭典, 台華線頂對照典 and iTaigi.", 4_000_000)]
if all(os.path.exists(os.path.join(DATA, e[0])) for e in ENG):
    _idx = hanji_by_reading()
    for e in ENG:
        build_english(*e, _idx)


# ---------- 6. 台羅索引: look words up by Tâi-lô typed without tone marks ----------
# Yomitan matches text against headwords and readings exactly, so "tng-khi" never finds tńg-khì.
# This index has the toneless spelling as headword (with hyphens, with spaces and run together) and lists
# the words read that way, most common first; each Hanji links to its full entries.
def toneless(rd):
    t = unicodedata.normalize("NFD", rd)
    t = "".join(c for c in t if not unicodedata.combining(c)).replace("ⁿ", "nn")
    return re.sub(r"[\s\-]+", "-", t.lower()).strip("-")


def build_index():
    # order by the frequency list built by build_taigi_freq.py (run it first), if it is there
    counts, fz = {}, os.path.join(OUT, "taigi-freq.zip")
    if os.path.exists(fz):
        with zipfile.ZipFile(fz) as z:
            for n in z.namelist():
                if n.startswith("term_meta"):
                    for t, _, v in json.loads(z.read(n)):
                        counts[t] = 1_000_000 - v["value"]
    words = {}  # toneless key -> {(hanji, reading)}
    for fname in ("KauiokpooTaigiSutian.csv", "TaihoaSoanntengTuichiautian.csv", "iTaigiHoataiTuichiautian.csv"):
        for r in rows(fname):
            forms = [x.strip() for x in re.split(r"[/、]", r.get("HanLoTaibunKip") or "") if HANJI_ONLY.match(x.strip())]
            for rd in readings(r.get("KipUnicode")) + readings((r.get("KipUnicodeOthers") or "").replace("、", "/")):
                k = toneless(rd)
                if k and re.fullmatch(r"[a-z\-]+", k):
                    for h in forms:
                        words.setdefault(k, {})[(h, rd)] = None
    entries, seq = [], 5_000_000
    for k, pairs in words.items():
        seq += 1
        ordered = sorted(pairs, key=lambda p_: -counts.get(p_[0], 0))[:30]
        items = [{"tag": "li", "content": [{"tag": "a", "href": f"?query={h}&wildcards=off", "content": h}, f" {rd}"]}
                 for h, rd in ordered]
        gloss = [sc([{"tag": "ul", "style": {"listStyleType": "none", "paddingLeft": "0"}, "content": items}])]
        score = max(counts.get(h, 0) for h, _ in ordered)
        for form in dict.fromkeys([k, k.replace("-", " "), k.replace("-", "")]):
            entries.append([form, "", "", "", score, gloss, seq, ""])
    write_dict("taigi-lomaji", "台羅索引",
               "台羅索引 — look Taigi words up by Tâi-lô typed without tone marks (tng-khi, tng khi, tngkhi → 轉去 tńg-khì).",
               "Index of the Hanji and readings in 教育部台語辭典, 台華線頂對照典 and iTaigi (via ChhoeTaigi 找台語).", entries)


build_index()
