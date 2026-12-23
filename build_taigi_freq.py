"""Build a Yomitan frequency dictionary for Taigi from the 教育部臺灣閩南語字詞頻調查 corpus.

Corpus: https://github.com/Taiwanese-Corpus/Ungian_2009_KIPsupin (JSON格式資料), ~1,100 texts with
Hanji (or Hàn-lô / POJ) lines aligned to word-segmented POJ lines (words joined by hyphens).

Counting: each POJ word is aligned to its Hanji syllables. A word counts for the dictionary headword
  1. as written, if that Hanji form is a headword with this reading;
  2. otherwise via its reading: the one headword with that reading, or the one sharing a character
     with the written form (so 要吃 read "beh chiah8" counts for 欲 / 食);
  3. otherwise (ambiguous reading, e.g. POJ-only texts) for the headword that reading most often
     resolves to in pass 1, if that covers at least 60% of its uses.
Headwords/readings come from the ChhoeTaigi CSVs of the three Taigi dictionaries.

Usage: python3 -I build_taigi_freq.py <chhoetaigi_data_dir> <corpus_json_dir> <out_dir>
"""
import io, collections, csv, json, math, os, re, sys, zipfile

PUBLIC = "--public" in sys.argv
DATA, CORPUS, OUT = [a for a in sys.argv[1:] if not a.startswith("--")][:3]
REV = "2026-12-23"
# The ChhoeTaigi files write ten 教育部 characters with private-use code points; without their Unicode
# characters a lookup of the real character (𪜶 in a subtitle) finds nothing.
PUA = str.maketrans({"\ue701": "𪜶", "\ue705": "𬦰", "\ue35c": "𫝛", "\ue35d": "𫝺", "\ue703": "𫝏",
                     "\uf5ea": "𫝻", "\uf5e7": "𰣻", "\uf5e9": "𫞼", "\uf5ee": "𫟂", "\uf5ef": "𬠖"})
CJK = r"㐀-鿿豈-﫿\U00020000-\U0003ffff"
LAT = r"A-Za-zÀ-ɏ̀-ͯ͘ⁿ"


def norm(poj):
    """Numbered POJ -> comparison key: lowercase, syllables joined by '-', tones 1/4 unmarked, ou -> oo."""
    s = re.sub(r"[（(][^)）]*[)）]", "", poj or "").lower()
    s = re.sub(r"[\s\-]+", "-", s).strip("-")
    s = s.replace("ou", "oo")
    return "-".join(re.sub(r"[14]$", "", x) for x in s.split("-") if x)


# ---- dictionary headwords and their readings ----
heads_readings = collections.defaultdict(set)   # headword -> {reading keys}
reading_index = collections.defaultdict(list)   # reading key -> [headwords], MOE first
for fname, han_col, others_col in [("KauiokpooTaigiSutian.csv", "HanLoTaibunKip", "KipDictHanjiTaibunOthers"),
                                   ("TaihoaSoanntengTuichiautian.csv", "HanLoTaibunKip", None),
                                   ("iTaigiHoataiTuichiautian.csv", "HanLoTaibunKip", None)]:
    with open(os.path.join(DATA, fname), encoding="utf-8-sig") as f:
        for r in csv.DictReader(io.StringIO(f.read().translate(PUA))):
            forms = [x.strip() for x in (r[han_col] or "").split("/") if x.strip()]
            if others_col:
                forms += [x.strip() for x in re.split(r"[、/]", r[others_col] or "") if x.strip()]
            keys = [norm(x) for x in (r.get("PojInput") or "").split("/") if x.strip()]
            keys += [norm(x) for x in (r.get("PojInputOthers") or "").split("/") if x.strip()]
            for h in forms:
                for k in keys:
                    if k and h not in reading_index[k]:
                        reading_index[k].append(h)
                    heads_readings[h].add(k)


# ---- corpus: aligned (written form, reading) words ----
def words(hanji_line, poj_line):
    units = re.findall(rf"[{LAT}]+\d?|[{CJK}]", hanji_line)
    toks = [w for w in re.findall(rf"[{LAT}0-9\-]+", poj_line) if re.search(rf"[{LAT}]", w)]
    sylls = [[s for s in re.split(r"-+", w) if s] for w in toks]
    if sum(len(s) for s in sylls) != len(units):
        return None
    out, i = [], 0
    for s in sylls:
        out.append(("".join(units[i:i + len(s)]), "-".join(s)))
        i += len(s)
    return out


pairs, aligned, total = [], 0, 0
for dp, _, fs in os.walk(CORPUS):
    for fn in fs:
        if not fn.endswith(".json"):
            continue
        d = json.load(open(os.path.join(dp, fn), encoding="utf-8"))
        for blk in d.get("資料", []):
            for p in blk.get("段", []):
                if len(p) < 2:
                    continue
                total += 1
                w = words(p[0], p[1])
                if w:
                    aligned += 1
                    pairs.extend(w)

count = collections.Counter()
rcount = collections.defaultdict(collections.Counter)  # headword -> {reading key: count}, orders readings in the dictionaries
ambiguous = []
for hw, poj in pairs:
    k = norm(poj)
    if hw in heads_readings and k in heads_readings[hw]:
        count[hw] += 1; rcount[hw][k] += 1
        continue
    cands = reading_index.get(k, [])
    if len(cands) == 1:
        count[cands[0]] += 1; rcount[cands[0]][k] += 1
        continue
    share = [c for c in cands if set(c) & set(hw)]
    if len(share) == 1:
        count[share[0]] += 1; rcount[share[0]][k] += 1
    elif cands:
        ambiguous.append((cands, k))
    elif hw in heads_readings:
        count[hw] += 1
resolved_amb = 0
for cands, k in ambiguous:  # pass 2: ambiguous reading -> its dominant headword from pass 1
    tot = sum(count[c] for c in cands)
    best = max(cands, key=lambda c: count[c])
    if tot and count[best] / tot >= 0.6:
        count[best] += 1; rcount[best][k] += 1
        resolved_amb += 1

# ---- spoken Taigi: everyday words the (mostly literary) corpus under-counts ----
# Sources, all Hanji text split into dictionary words by the most likely split:
#   1. 公視台語台 and other Taigi subtitle tracks (../taigi-corpora/youtube/*.vtt); only word counts leave this script
#   2. MozTW sentence collections (CC0: ../taigi-keyboard/tools/corpora/moztw-cc0; 教育部 ones in
#      ../taigi-corpora/moztw-moe: personal build only)
#   3. ../taigi-keyboard/tools/common_phrases.tsv: hand-set counts for phrases like 我愛你, 多謝, 歹勢
# --public leaves out the 教育部 sentence collection and adds the update links.
APPS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADS = set(heads_readings)
MAXLEN = 6


def segmenter(cnt, total):
    cost = {h: -math.log((cnt.get(h, 0) + (0.5 if len(h) == 1 else 0.05)) / total) + 3 for h in HEADS if len(h) <= MAXLEN}
    unk = -math.log(0.01 / total) + 3

    def seg(text):
        n = len(text)
        best, back = [0.0] + [math.inf] * n, [0] * (n + 1)
        for a in range(n):
            if best[a] == math.inf:
                continue
            for L in range(1, min(MAXLEN, n - a) + 1):
                c = cost.get(text[a:a + L], unk if L == 1 else None)
                if c is not None and best[a] + c < best[a + L]:
                    best[a + L], back[a + L] = best[a] + c, a
        out, e = [], n
        while e > 0:
            out.append(text[back[e]:e]); e = back[e]
        return out[::-1]
    return seg


# Not every subtitle track tagged as Taigi is written Taigi: some channels write Mandarin, Cantonese or
# classical Chinese under that tag. A file counts only when it has enough of the function words Mandarin
# does not use (公視 has about 11 per 100 Hanji, Mandarin text under 2) and few characters the dictionaries
# lack. Same rule as the keyboard project's model build (taigi-keyboard/tools/build_lm.py).
TAIGI_MARK = re.compile("[欲毋佮咧袂遮閣予乎啥按怎嘛矣伊阮恁𪜶彼]")
HEAD_CHARS = {c for h in HEADS for c in h}


def subtitle_lines(path):
    prev, lines = None, []
    for ln in open(path, encoding="utf-8"):
        ln = re.sub(r"<[^>]+>", "", ln).strip()
        if ln and "-->" not in ln and not ln.startswith(("WEBVTT", "Kind:", "Language:")) and ln != prev:
            prev = ln
            lines.append(ln)
    return lines


def looks_taigi(lines):
    text = "".join(lines)
    han = re.findall(rf"[{CJK}]", text)
    if not han:
        return False
    return len(TAIGI_MARK.findall(text)) / len(han) >= 0.03 and sum(c not in HEAD_CHARS for c in han) / len(han) <= 0.03


def spoken_texts():
    yt = os.path.join(APPS, "taigi-corpora", "youtube")
    if os.path.isdir(yt):
        kept = skipped = 0
        for fn in sorted(os.listdir(yt)):
            if fn.endswith(".vtt"):
                lines = subtitle_lines(os.path.join(yt, fn))
                if not looks_taigi(lines):
                    skipped += 1
                    continue
                kept += 1
                for ln in lines:
                    yield fn, ln
        print(f"subtitle files: {kept} used, {skipped} left out as not written Taigi")
    dirs = [os.path.join(APPS, "taigi-keyboard", "tools", "corpora", "moztw-cc0")]
    if not PUBLIC:
        dirs.append(os.path.join(APPS, "taigi-corpora", "moztw-moe"))
    for d in dirs:
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".txt"):
                    for ln in open(os.path.join(d, fn), encoding="utf-8"):
                        yield None, re.sub(r"[（(][^（）()]*[）)]", "", ln)


runs = [(src, part) for src, ln in spoken_texts() for part in re.findall(rf"[{CJK}]+", ln)]
N_FILES = len({src for src, _ in runs if src})
spoken = collections.Counter()
seg = segmenter(count, max(sum(count.values()), 1))
for it in range(2):  # second pass: split again with what the first pass learned about spoken words
    spoken, files = collections.Counter(), collections.defaultdict(set)
    for src, r in runs:
        ws = seg(r)
        for k, w in enumerate(ws):
            # a doubled single character that is no dictionary word is a nickname (樂樂), not two words
            if len(w) == 1 and ((k and ws[k - 1] == w) or (k + 1 < len(ws) and ws[k + 1] == w)):
                continue
            if w in HEADS:
                spoken[w] += 1
                files[w].add(src)
    # a word that lives in a few programmes only (a character's name, a show's topic) counts less
    if N_FILES >= 20:
        for w in spoken:
            if None not in files[w]:
                spoken[w] = spoken[w] * min(1.0, len(files[w]) / 10)
    mix = collections.Counter(count)
    mix.update(spoken)
    seg = segmenter(mix, sum(mix.values()))
NW, NS = max(sum(count.values()), 1), max(sum(spoken.values()), 1)
# spoken text counts more, as far as there is enough of it
WS = 0.7 * min(1.0, NS / 300_000)
score = {h: 1e6 * ((1 - WS) * count.get(h, 0) / NW + WS * spoken.get(h, 0) / NS) for h in set(count) | set(spoken)}
phrase_words = set()
phrases = os.path.join(APPS, "taigi-keyboard", "tools", "common_phrases.tsv")
if os.path.exists(phrases):
    for ln in open(phrases, encoding="utf-8"):
        p_ = ln.rstrip("\n").split("\t")
        if len(p_) == 3 and not ln.startswith("#") and p_[0] in HEADS:
            score[p_[0]] = max(score.get(p_[0], 0), 1e6 * int(p_[2]) / 1_100_000)
            phrase_words.add(p_[0])
ranked = sorted(((h, v) for h, v in score.items() if count.get(h, 0) + spoken.get(h, 0) >= 2 or h in phrase_words),
                key=lambda x: -x[1])
print(f"written: sentences {total}, aligned {aligned} ({aligned / total:.0%}), words {len(pairs)}, "
      f"ambiguous {len(ambiguous)} (resolved {resolved_amb})")
print(f"spoken: {len(runs)} runs, {NS} words, weight {WS:.2f}; ranked terms {len(ranked)}")
print("top 60:", " ".join(f"{h}" for h, _ in ranked[:60]))

meta, rank, prev = [], 0, None
for i, (h, n) in enumerate(ranked, 1):
    rank = rank if n == prev else i
    prev = n
    meta.append([h, "freq", {"value": rank, "displayValue": f"{rank}"}])

os.makedirs(OUT, exist_ok=True)
with open(os.path.join(DATA, "reading_freq.json"), "w", encoding="utf-8") as f:
    json.dump({h: dict(c) for h, c in rcount.items()}, f, ensure_ascii=False)
path = os.path.join(OUT, "taigi-freq.zip")
with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
    index = {
        "title": "台語詞頻",
        "revision": REV,
        "format": 3,
        "frequencyMode": "rank-based",
        "author": "rodrigo-suarezmajor/taigi-yomitan",
        "url": "https://github.com/rodrigo-suarezmajor/taigi-yomitan",
        "description": f"Taigi word frequency rank (1 = most common). Written Taigi: {NW:,} words of the "
                       "教育部臺灣閩南語字詞頻調查 corpus (楊允言 2009; folk stories, drama, interviews, songs, novels, "
                       f"textbooks). Spoken Taigi: {int(NS):,} words of "
                       + "Taigi subtitles and sentence collections"
                       + f", weighted {WS:.0%} so everyday words rank higher. Counts only, no corpus text.",
        "attribution": "Word counts: 教育部臺灣閩南語字詞頻調查 (github.com/Taiwanese-Corpus/Ungian_2009_KIPsupin); "
                       "Taigi subtitle tracks; MozTW sentence collections (CC0). Headwords: ChhoeTaigi 找台語.",
    }
    if PUBLIC:
        RELEASE = "https://github.com/rodrigo-suarezmajor/taigi-yomitan/releases/latest/download"
        index.update({"isUpdatable": True, "indexUrl": f"{RELEASE}/taigi-freq.index.json",
                      "downloadUrl": f"{RELEASE}/taigi-freq.zip", "sourceLanguage": "nan", "targetLanguage": "zh"})
        with open(os.path.join(OUT, "taigi-freq.index.json"), "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False)
    z.writestr("index.json", json.dumps(index, ensure_ascii=False))
    for i in range(0, len(meta), 10000):
        z.writestr(f"term_meta_bank_{i // 10000 + 1}.json", json.dumps(meta[i:i + 10000], ensure_ascii=False))
print(f"{path}: {len(meta)} terms, {os.path.getsize(path) // 1024} KiB")
