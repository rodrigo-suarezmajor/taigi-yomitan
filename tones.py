"""Tone-colour Taigi sentences: each Han character (and its Tâi-lô syllable) gets a class t1..t8 / t0 (neutral).

Tone is read from the Tâi-lô diacritic and final consonant (citation tone, as written):
  no mark + ends in p/t/k/h -> 4, no mark otherwise -> 1, acute 2, grave 3, circumflex 5, macron 7,
  vertical line above 8, double acute 9; a syllable after "--" is neutral (0).
Characters and syllables are paired one-to-one (a run of Latin letters such as "David" counts as one unit).
If the counts do not match, colorize() returns None and the card falls back to the plain sentence.
"""
import re
import unicodedata

MARKS = {"́": 2, "̀": 3, "̂": 5, "̄": 7, "̍": 8, "̋": 9}
PUNCT = set("。，、！？；：「」『』（）…—,.!?;:\"'()[] ～~")


def syllables(tailo):
    """Split Tâi-lô into (text, tone) pairs, keeping the original spelling."""
    out = []
    # mark neutral-tone syllables ("--ah") before splitting on hyphens
    s = tailo.replace("--", " \x00")
    for chunk in re.split(r"[\s\-]+", s):
        neutral = chunk.startswith("\x00")
        chunk = chunk.lstrip("\x00")
        word = re.sub(r"[^\ẁ-ͯⁿ]", "", chunk)  # keep letters, combining marks, ⁿ
        if not word:
            continue
        out.append((word, 0 if neutral else tone_of(word)))
    return out


def tone_of(syl):
    d = unicodedata.normalize("NFD", syl)
    for mark, t in MARKS.items():
        if mark in d:
            return t
    base = re.sub(r"[̀-ͯ]", "", d).lower()
    return 4 if base[-1:] in ("p", "t", "k", "h") else 1


def units(sentence):
    """Han characters (one each) and Latin-letter runs (as one unit); punctuation kept separately."""
    return re.findall(r"[A-Za-z]+|[^\sA-Za-z]", sentence)


SANDHI = {1: 7, 7: 3, 3: 2, 2: 1, 5: 7, 9: 9}
PARTICLES = {"ah", "a", "leh", "lah", "neh", "ne", "honnh", "ooh", "hoonn", "looh", "lih", "li", "mah", "hioh"}
PARTICLE_CHARS = set("矣啦喔咧呢乎啊囉哩嘛唷")
QUESTION_PARTICLES = {("無", "bo"), ("未", "be"), ("未", "bue"), ("毋", "m")}  # bue: taibun's spelling       # clause-final in a question: neutral
PRONOUNS = set("我你汝伊阮咱恁𪜶")
NOT_OBJECT_BEFORE = set("是佮和恰對共")      # pronoun after these is not a verb object
DIRECTIONALS = ["倒轉來", "倒轉去", "出去", "出來", "轉去", "轉來", "落來", "落去", "入來", "入去", "起來", "起去",
                "過來", "過去", "來", "去"]
VERB_BEFORE_SINGLE = set("徙衝爬泅揀抾敲提掠偷趕歹睏晏折走行飛寄送搬帶𤆬紮載駛擲坐跳逃叫招邀牽揣買賣傳倒拍死爛漏失落搶")
NOT_ASPECT_BEFORE = set("袂會真足誠無毋好難經通罪車著")   # 著/過 after these are not post-verbal aspect markers
NUMBER_DEM = set("一二兩三四五六七八九十百千萬幾偌濟這彼遮遐逐每規半")


def plain(syl):
    return re.sub(r"[̀-ͯ]", "", unicodedata.normalize("NFD", syl)).lower()


DOUBLE = set("欲佮閣才去")                 # double sandhi -> tone 1
ASPECT = set("了完煞")                     # aspect markers keep their tone (好 left out: too often an adjective)
QUESTION_WORDS = ["是按怎", "按怎", "啥物", "啥人", "啥", "佗位", "佗一", "佗", "偌濟", "偌", "底時", "當時", "誰"]
TIME_WORDS = ["今仔日", "明仔載", "昨昏", "這馬", "頂禮拜", "下禮拜", "這禮拜", "今年", "舊年", "明年", "早起",
              "下晡", "暗時", "透早", "今暗", "現此時", "以早", "等一下", "頂日", "後日", "下昏", "暗暝"]


def normal_sandhi(w, t):
    if t == 4:
        return 2 if plain(w).endswith("h") else 8
    if t == 8:
        return 3 if plain(w).endswith("h") else 4
    return SANDHI.get(t, t)


def before_a(w, t):  # penultimate syllable before the noun suffix 仔 á
    h = plain(w).endswith("h")
    return {5: 7, 7: 7, 2: 1, 3: 1, 1: 7}.get(t) or ({8: 7, 4: 1}[t] if h else {8: 4, 4: 8}.get(t, t))


def triple_first(w, t):  # first syllable of a triplicated adjective (AAA)
    h = plain(w).endswith("h")
    return {5: 5, 7: 1, 3: 2, 2: 1, 1: 5}.get(t) or ({8: 5, 4: 2}[t] if h else {8: 4, 4: 8}.get(t, t))


def neutral_positions(sy, ch, question):
    """Indices of syllables read in neutral tone (輕聲) at the end of a clause, working backwards:
    sentence-final particles (矣 啦 喔 咧 呢 …), question particles (無 未 毋 in a question),
    a pronoun object after a verb, directional complements (走去, 提出來, 出去 …) and the aspect markers
    著/過 right after a verb. Rules after 駱嘉鵬, 台灣閩南語的連讀變調和語言節奏."""
    n = len(sy)
    out = set()
    j = n - 1
    while j > 0 and ch[j] and (
            (ch[j] in PARTICLE_CHARS and plain(sy[j][0]) in PARTICLES)
            or (j == n - 1 and question and (ch[j], plain(sy[j][0])) in QUESTION_PARTICLES
                and ch[j - 1] not in "猶抑")):  # 好猶未？ left as is (unsure)
        out.add(j)
        j -= 1
    if j > 0 and ch[j] in PRONOUNS and ch[j - 1] not in NOT_OBJECT_BEFORE | PRONOUNS:
        out.add(j)  # pronoun object after a verb
        j -= 1
    text = "".join(ch[:j + 1])
    for d in DIRECTIONALS:
        if j > 0 and text.endswith(d):
            start = j - len(d) + 1
            before = ch[start - 1] if start > 0 else ""
            if len(d) == 1:
                if before in VERB_BEFORE_SINGLE - set("晏歹死爛漏失睏"):  # not adverb-like 晏轉來
                    out.add(j)
            else:
                out.add(j)  # last part (來/去) is always neutral here
                if before in VERB_BEFORE_SINGLE - set("晏歹死爛漏失睏"):  # not adverb-like 晏轉來
                    out.update(range(start, j))  # whole complement after another verb: 走出去
            break
    else:
        if j > 1 and ch[j] in "著過" and plain(sy[j][0]) in ("tioh", "kue") and ch[j - 1] not in NOT_ASPECT_BEFORE:
            out.add(j)
    return out


def spoken_tones(tailo, chars=None):
    """Tone of each syllable as spoken, with rule-based tone sandhi (approximate).

    Each clause (split at punctuation) is one tone group: every syllable changes tone except the last one,
    one right before a neutral-tone syllable (-- or one found by neutral_positions: particles, question
    particles, pronoun objects, directional complements, 著/過 after a verb), a modifier before 个/的, the last syllable of a
    question word or time word, and aspect markers 了/完/煞. Special cases: double sandhi (欲佮閣才去 -> 1),
    the syllable before 仔 á, and triplicated adjectives. Neutral-tone syllables stay neutral (0).
    `chars` is the list of Han units aligned one-to-one with the syllables (enables the lexical rules).
    """
    s = tailo.replace("--", " \x00")
    clauses = re.split(r"[.,!?;:。，！？；：]+", s)
    flat_index = 0
    out = []
    for clause in clauses:
        sy = []
        for chunk in re.split(r"[\s\-]+", clause):
            neutral = chunk.startswith("\x00")
            word = re.sub(r"[^\ẁ-ͯⁿ]", "", chunk.lstrip("\x00"))
            if word:
                sy.append((word, 0 if neutral else tone_of(word), neutral))
        if not sy:
            continue
        ch = chars[flat_index:flat_index + len(sy)] if chars and len(chars) >= flat_index + len(sy) else [""] * len(sy)
        flat_index += len(sy)
        text = "".join(ch)
        question = "?" in tailo[tailo.find(clause) + len(clause):][:2] if clause else False
        keep = {len(sy) - 1}
        for i in range(len(sy) - 1):
            if sy[i + 1][2]:
                keep.add(i)  # before a neutral-tone syllable
        for i in neutral_positions(sy, ch, question):
            sy[i] = (sy[i][0], sy[i][1], True)
        for i in range(len(sy) - 1):
            if sy[i + 1][2] and not sy[i][2]:
                keep.add(i)  # before a neutral-tone syllable
        for i in range(len(sy) - 1):  # modifier before 个/的 ê keeps its tone (not pronouns, numbers, demonstratives)
            if ch[i + 1] in "个的" and plain(sy[i + 1][0]) == "e" and ch[i] and ch[i] not in PRONOUNS | NUMBER_DEM:
                keep.add(i)
        for i, c in enumerate(ch):
            if c in ASPECT:
                keep.add(i)
        covered = set()
        for lex in sorted(QUESTION_WORDS + TIME_WORDS, key=len, reverse=True):  # longest match wins
            start = 0
            while (j := text.find(lex, start)) >= 0:
                span = set(range(j, j + len(lex)))
                if not span & covered:
                    keep.add(j + len(lex) - 1)
                    covered |= span
                start = j + 1
        for i, (w, t, neu) in enumerate(sy):
            if neu or t == 0:
                out.append(0)
            elif i in keep:
                out.append(t)
            elif i + 1 < len(sy) and ch[i + 1] == "仔" and plain(sy[i + 1][0]) == "a":
                out.append(before_a(w, t))
            elif i + 2 < len(sy) and ch[i] and ch[i] == ch[i + 1] == ch[i + 2]:
                out.append(triple_first(w, t))
            elif ch[i] in DOUBLE and plain(w) in ("beh", "kah", "koh", "tsiah", "khi"):
                out.append(1)
            else:
                out.append(normal_sandhi(w, t))
    return out


def colorize(sentence, tailo):
    """Return (hanji_html coloured by spoken tone, tailo_html coloured by written tone), or None."""
    sy = syllables(tailo)
    us = units(sentence)
    han = [u for u in us if u not in PUNCT]
    spoken = spoken_tones(tailo, han)
    if not sy or len(han) != len(sy) or len(spoken) != len(sy):
        return None
    it = iter(spoken)
    han_html = []
    for u in us:
        if u in PUNCT:
            han_html.append(u)
        else:
            han_html.append(f'<span class="t{next(it)}">{u}</span>')
    # Tâi-lô: wrap each syllable in place, keeping spaces/hyphens/punctuation
    it = iter(sy)
    roman = re.sub(r"(--)?([\ẁ-ͯⁿ]+)",
                   lambda m: f'{m.group(1) or ""}<span class="t{next(it)[1]}">{m.group(2)}</span>',
                   unicodedata.normalize("NFC", tailo))
    return "".join(han_html), roman


if __name__ == "__main__":
    for s, r in [("好猶未？", "hó iáu-bē?"), ("袂寒。", "bē-kuânn."), ("David無車。", "David bô tshia."),
                 ("𪜶佇厝。", "in tī tshù."), ("伊感冒。", "i kám-mōo."), ("我欲睏矣。", "guá beh khùn--ah.")]:
        print(s, r, colorize(s, r))
