"""Build WATCHLIST.md: YouTube videos whose Taigi subtitle track really is written Taigi (Hanji).

Usage: python3 -I build_watchlist.py data
Reads the subtitle files in ../taigi-corpora/youtube (*.vtt, saved with yt-dlp --skip-download --write-subs
--sub-langs nan-TW) and keeps a video only when its subtitles pass the same written-Taigi test as the
frequency list. Titles and channels come from watchlist_meta.tsv (id, title, channel, minutes); missing
ones are looked up once through YouTube's oEmbed endpoint and added to that file.
"""
import collections, concurrent.futures, csv, json, os, re, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "data")
YT = os.path.join(os.path.dirname(HERE), "taigi-corpora", "youtube")
META = os.path.join(HERE, "watchlist_meta.tsv")
CJK = r"㐀-鿿豈-﫿\U00020000-\U0003ffff"
TAIGI_MARK = re.compile("[欲毋佮咧袂遮閣予乎啥按怎嘛矣伊阮恁𪜶彼]")

head_chars = set()
for f in ("KauiokpooTaigiSutian", "TaihoaSoanntengTuichiautian", "iTaigiHoataiTuichiautian"):
    with open(os.path.join(DATA, f + ".csv"), encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            head_chars.update((r["HanLoTaibunKip"] or "") + (r.get("KipDictHanjiTaibunOthers") or ""))


def read_vtt(path):
    text, last = [], 0.0
    for ln in open(path, encoding="utf-8"):
        m = re.search(r"--> (\d+):(\d+):(\d+)", ln)
        if m:
            last = int(m.group(1)) * 60 + int(m.group(2)) + int(m.group(3)) / 60
        elif ln.strip() and not ln.startswith(("WEBVTT", "Kind:", "Language:")):
            text.append(re.sub(r"<[^>]+>", "", ln))
    return "".join(text), last


meta = {}
if os.path.exists(META):
    for ln in open(META, encoding="utf-8"):
        p = ln.rstrip("\n").split("\t")
        if len(p) == 4:
            meta[p[0]] = p[1:]

videos = {}
for fn in sorted(os.listdir(YT)):
    if fn.endswith(".vtt"):
        text, minutes = read_vtt(os.path.join(YT, fn))
        han = re.findall(f"[{CJK}]", text)
        if han and len(TAIGI_MARK.findall(text)) / len(han) >= 0.03 and sum(c not in head_chars for c in han) / len(han) <= 0.03:
            videos[fn[:11]] = minutes


def oembed(vid):
    url = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}")
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            d = json.load(r)
        return vid, d.get("title", "").replace("\t", " "), d.get("author_name", "").replace("\t", " ")
    except Exception:
        return vid, None, None


todo = [v for v in videos if v not in meta]
gone = 0
with concurrent.futures.ThreadPoolExecutor(6) as ex:
    for vid, title, channel in ex.map(oembed, todo):
        if title:
            meta[vid] = [title, channel, str(round(videos[vid]))]
        else:
            gone += 1
with open(META, "w", encoding="utf-8") as f:
    for vid, (title, channel, minutes) in sorted(meta.items()):
        f.write(f"{vid}\t{title}\t{channel}\t{minutes}\n")

by_channel = collections.defaultdict(list)
for vid in videos:
    if vid in meta:
        title, channel, minutes = meta[vid]
        by_channel[channel].append((title, vid, int(float(minutes or 0)) or round(videos[vid])))
print(f"{len(videos)} videos with written-Taigi subtitles, {sum(map(len, by_channel.values()))} listed, "
      f"{gone} no longer available, {len(by_channel)} channels")

START = {  # channel -> level, in the order of the "Where to start" table
    "小行星樂樂TV": 1, "樂樂 TV": 1, "呆呆伙伴 - DaiDai Friends": 1,
    "Taiwan Bar": 2, "Knowledge Through Taiwanese": 2,
    "公視台語台": 3, "公視台語台-台灣新眼界": 3, "DAY DAY 台語台": 3,
}
ORDER = {c: i for i, c in enumerate(START)}
NOTE = {"何春木文教基金會": "The audio of these videos is Mandarin; only the subtitles are Taigi. Useful for reading practice, not for listening."}
LAST = set(NOTE)


def anchor(name):
    a = re.sub(r"[^\w\- ]", "", name.lower(), flags=re.UNICODE).replace(" ", "-")
    return "#" + a


channels = sorted(by_channel, key=lambda c: (c in LAST, START.get(c, 9), ORDER.get(c, 99), -len(by_channel[c]), c))
out = ["# Taigi watch list · 台語影片清單", "",
       "YouTube videos with a Taigi Hanji subtitle track (台文字幕), which is what you need to look words up with",
       "Yomitan while you watch.", "",
       "Only videos whose subtitles really are written Taigi are listed: tracks tagged as Taigi that turned out to",
       "be Mandarin, Cantonese or romanization only are left out.", "",
       "**How to use it**", "",
       "1. Open a video and switch the subtitles to **台語 / Taiwanese (nan-TW)**, not the Chinese track.",
       "2. Hover a word with Yomitan to look it up in the dictionaries from this repository.",
       "3. With [asbplayer](https://github.com/killergerbah/asbplayer) you can also save the line, its audio and a",
       "   screenshot as an Anki card.", "",
       f"{sum(map(len, by_channel.values()))} videos, about {round(sum(m for v in by_channel.values() for _, _, m in v) / 60)} hours. "
       "Subtitle tracks sometimes disappear from YouTube; the list was checked in December 2026.", "",
       "## Where to start", "", "| Level | Channels | Why |", "|---|---|---|"]
why = {1: ("Beginner", "Children's programmes: short episodes, slow and clear speech, everyday words"),
       2: ("Lower intermediate", "Short explainers at natural speed"),
       3: ("Advanced", "Full-length drama, documentaries and talks, several accents and registers")}
for lv, (name, reason) in why.items():
    cs = [c for c in channels if START.get(c) == lv]
    if cs:
        out.append(f"| {name} | " + ", ".join(f"[{c}]({anchor(c)})" for c in cs) + f" | {reason} |")
out.append("")
small = []
for c in channels:
    vs = sorted(by_channel[c])
    if len(vs) < 3 and c not in START:
        small += [(t, v, m, c) for t, v, m in vs]
        continue
    hours = sum(m for _, _, m in vs) / 60
    out += [f"## {c}", "", f"{len(vs)} videos, about {hours:.1f} hours." if hours >= 1 else f"{len(vs)} videos, about {round(hours * 60)} minutes.", ""]
    if c in NOTE:
        out += [NOTE[c], ""]
    out += [f"- [{t}](https://www.youtube.com/watch?v={v}) ({m} min)" for t, v, m in vs] + [""]
if small:
    out += ["## Single videos from other channels", ""]
    out += [f"- [{t}](https://www.youtube.com/watch?v={v}) ({m} min), {c}" for t, v, m, c in sorted(small, key=lambda x: x[3])] + [""]
open(os.path.join(HERE, "WATCHLIST.md"), "w", encoding="utf-8").write("\n".join(out))
