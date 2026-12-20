# Taigi (Taiwanese Hokkien) dictionaries for Yomitan · 台語 Yomitan 辭典

Yomitan dictionaries for reading Taiwanese Hokkien (台語 / Tâi-gí) written in Hanji, with Mandarin or
English definitions and Tâi-lô readings.

台語漢字 → 華語、英語對譯，附台羅拼音。

## Download

Get the zips from the [latest release](https://github.com/rodrigo-suarezmajor/taigi-yomitan/releases/latest)
and import them in Yomitan under Settings → Dictionaries → Import. They update from inside Yomitan
("Check for updates").

| File | Contents | Entries | Licence of the data |
|---|---|---|---|
| `taigi-moe.zip` | 教育部臺灣台語常用詞辭典: Mandarin definitions, parts of speech, Taigi example sentences | 30,644 | CC BY-ND 3.0 TW |
| `taigi-taihoa.zip` | 台華線頂對照典: Taigi words with their Mandarin equivalents | 91,349 | CC BY-SA 4.0 |
| `taigi-itaigi.zip` | iTaigi 華台對照典: community-contributed modern words | 20,864 | CC0 |
| `taigi-maryknoll.zip` | Maryknoll 台英辭典 (1976): Taigi words with English definitions | 55,903 | CC BY-NC-SA 3.0 TW |
| `taigi-embree.zip` | Embree 台英辭典 (1973): English definitions, parts of speech, classifiers | 36,800 | CC BY-NC-SA 3.0 TW |
| `taigi-lomaji.zip` | 台羅索引: find words by Tâi-lô typed without tone marks (`tng-khi`, `tng khi`, `tngkhi` → 轉去 tńg-khì) | 71,637 spellings | index of the three Mandarin dictionaries |
| `taigi-freq.zip` | 台語詞頻: frequency rank, 1 = most common | ~28,000 | see below |

Set Yomitan's language to Chinese. To sort results by frequency, pick 台語詞頻 as the frequency sorting
dictionary.

## What to watch

[WATCHLIST.md](WATCHLIST.md) lists 473 YouTube videos with Taigi Hanji subtitles, sorted from
children's programmes to full-length films, to use with these dictionaries.

## What an entry looks like

- **Entries as in the source dictionaries.** One entry per dictionary entry and reading.
- **Headword = Hanji, reading = Tâi-lô** (教育部臺灣台語羅馬字拼音, lowercase). POJ is shown in the entry.
- **The two English dictionaries** list words by romanization only. So that they can be found from Hanji
  text, each entry also gets the Hanji that the other three dictionaries write for the same reading; where
  none of them has the reading, the Mandarin equivalent given in the dictionary is used. The romanization
  itself can be looked up too. A few of these Hanji matches will be wrong for words that sound alike.

## Frequency list

Rank over two kinds of text, with spoken Taigi weighted up so everyday words rank higher than in a purely
literary count:

- **Written:** word counts from the 教育部臺灣閩南語字詞頻調查 corpus (楊允言 2009,
  [Taiwanese-Corpus/Ungian_2009_KIPsupin](https://github.com/Taiwanese-Corpus/Ungian_2009_KIPsupin)):
  folk stories, drama, interviews, songs, novels, textbooks.
- **Spoken:** about 880,000 words of Taigi subtitles (公視台語台 and other channels; only tracks that
  really are written Taigi, see [WATCHLIST.md](WATCHLIST.md)) and
  [MozTW](https://github.com/moztw) CC0 sentence collections, plus a short list of everyday phrases
  (多謝, 歹勢, 我愛你 …). Spoken text counts for 70%.

The file holds ranks only, no corpus text.

## Build it yourself

Needs Python 3 and the source CSVs from [ChhoeTaigi](https://github.com/ChhoeTaigi/ChhoeTaigiDatabase).

```bash
mkdir data && for f in KauiokpooTaigiSutian TaihoaSoanntengTuichiautian iTaigiHoataiTuichiautian MaryknollTaiengSutian EmbreeTaiengSutian; do curl -sSL -o data/$f.csv https://raw.githubusercontent.com/ChhoeTaigi/ChhoeTaigiDatabase/master/ChhoeTaigiDatabase/ChhoeTaigi_$f.csv; done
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

## Credits and licences

- Dictionary data: [ChhoeTaigi 找台語](https://chhoe.taigi.info/) database.
  - 教育部臺灣台語常用詞辭典: © 中華民國教育部, CC BY-ND 3.0 TW. The entries are reproduced as published and
    only converted to the Yomitan format; `taigi-moe.zip` stays under that licence.
  - 台華線頂對照典: 鄭良偉、楊允言 et al., CC BY-SA 4.0. `taigi-taihoa.zip` is shared under the same licence.
  - iTaigi 華台對照典: CC0.
  - Maryknoll 台英辭典: Maryknoll Language Service Center, CC BY-NC-SA 3.0 TW. Embree 台英辭典: Bernard L. M.
    Embree, digitized by 楊允言, CC BY-NC-SA 3.0 TW. Both zips are shared under that licence (non-commercial).
- Frequency counts: 教育部臺灣閩南語字詞頻調查 corpus (楊允言 2009), Taigi subtitle tracks and MozTW CC0
  sentences. Word counts only.
- Code in this repository: MIT. Built without `--public`, the scripts add tone colours to the entries
  (`tones.py`; `popup.css` is matching custom CSS for Yomitan's popup).
