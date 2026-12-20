# Taigi (Taiwanese Hokkien) dictionaries for Yomitan · 台語 Yomitan 辭典

Yomitan dictionaries for reading Taiwanese Hokkien (台語 / Tâi-gí) written in Hanji, with Mandarin
definitions, Tâi-lô readings and tone colours.

台語漢字 → 華語對譯，附台羅拼音佮聲調色彩。

## Download

Get the zips from the [latest release](https://github.com/rodrigo-suarezmajor/taigi-yomitan/releases/latest)
and import them in Yomitan under Settings → Dictionaries → Import. They update from inside Yomitan
("Check for updates").

| File | Contents | Entries | Licence of the data |
|---|---|---|---|
| `taigi-moe.zip` | 教育部臺灣台語常用詞辭典: Mandarin definitions, parts of speech, Taigi example sentences | 30,644 | CC BY-ND 3.0 TW |
| `taigi-taihoa.zip` | 台華線頂對照典: Taigi words with their Mandarin equivalents | 60,716 | CC BY-SA 4.0 |
| `taigi-itaigi.zip` | iTaigi 華台對照典: community-contributed modern words | 16,851 | CC0 |
| `taigi-freq.zip` | 台語詞頻: frequency rank, 1 = most common | ~27,000 | see below |

Set Yomitan's language to Chinese. To sort results by frequency, pick 台語詞頻 as the frequency sorting
dictionary.

## What to watch

[WATCHLIST.md](WATCHLIST.md) lists about 280 YouTube videos with Taigi Hanji subtitles, sorted from
children's programmes to full-length films, to use with these dictionaries.

## What an entry looks like

- **One entry per word.** All readings of a written form sit in one entry, the most common reading first
  (counted in a 1.1-million-word Taigi corpus).
- **Headword = Hanji, reading = Tâi-lô** (教育部臺灣台語羅馬字拼音, lowercase). POJ is shown in the entry.
- **Tone colours.** Each entry starts with a coloured line: the Hanji coloured by the tone you actually
  say (after tone sandhi), the Tâi-lô by the written tone. Colours follow the light and dark theme.

  The sandhi rules are in `tones.py` (general sandhi, neutral-tone particles, directional complements;
  after 駱嘉鵬, 台灣閩南語的連讀變調和語言節奏). They are rule-based, so expect some mistakes.
- The 教育部 dictionary is the exception: it is kept as published, with one entry per dictionary entry and
  reading and without tone colours.
- `popup.css` is optional custom CSS for Yomitan (Settings → Appearance → Custom CSS) that shows the
  coloured line in place of Yomitan's own headword.

## Frequency list

Rank over two kinds of text, with spoken Taigi weighted up so everyday words rank higher than in a purely
literary count:

- **Written:** word counts from the 教育部臺灣閩南語字詞頻調查 corpus (楊允言 2009,
  [Taiwanese-Corpus/Ungian_2009_KIPsupin](https://github.com/Taiwanese-Corpus/Ungian_2009_KIPsupin)):
  folk stories, drama, interviews, songs, novels, textbooks.
- **Spoken:** about 500,000 words of Taigi subtitles (公視台語台 and other channels) and
  [MozTW](https://github.com/moztw) CC0 sentence collections, plus a short list of everyday phrases
  (多謝, 歹勢, 我愛你 …). Spoken text counts for 70%.

The file holds ranks only, no corpus text.

## Build it yourself

Needs Python 3 and the source CSVs from [ChhoeTaigi](https://github.com/ChhoeTaigi/ChhoeTaigiDatabase).

```bash
mkdir data && for f in KauiokpooTaigiSutian TaihoaSoanntengTuichiautian iTaigiHoataiTuichiautian; do curl -sSL -o data/$f.csv https://raw.githubusercontent.com/ChhoeTaigi/ChhoeTaigiDatabase/master/ChhoeTaigiDatabase/ChhoeTaigi_$f.csv; done
```

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Taiwanese-Corpus/Ungian_2009_KIPsupin kip && (cd kip && git sparse-checkout set JSON格式資料)
```

```bash
python3 build_taigi_freq.py --public data kip/JSON格式資料 dist-public
```

```bash
python3 build_taigi_yomitan.py --public data dist-public
```

Run the frequency build first: it writes `data/reading_freq.json`, which orders the readings inside each
entry.

## Credits and licences

- Dictionary data: [ChhoeTaigi 找台語](https://chhoe.taigi.info/) database.
  - 教育部臺灣台語常用詞辭典: © 中華民國教育部, CC BY-ND 3.0 TW. The entries are reproduced as published and
    only converted to the Yomitan format; `taigi-moe.zip` stays under that licence.
  - 台華線頂對照典: 鄭良偉、楊允言 et al., CC BY-SA 4.0. `taigi-taihoa.zip` is shared under the same licence.
  - iTaigi 華台對照典: CC0.
- Frequency counts: 教育部臺灣閩南語字詞頻調查 corpus (楊允言 2009), Taigi subtitle tracks and MozTW CC0
  sentences. Word counts only.
- Code in this repository (build scripts, `tones.py`, `popup.css`): MIT.
