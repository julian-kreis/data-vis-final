# Lyrics Across Genres
An interactive exploration of lyrics from five music genres: EDM, Country, Hip-Hop, Pop, and Rock. The project compares commonly used words, typical song structure, repeated lines, and rhyme patterns.

## Project links
- **Website:** [Lyrics Across Genres](https://julian-kreis.github.io/data-vis-final/)
- **Screencast:** [Watch the project video](https://youtu.be/k-xI3S5zivY)
- **Source code:** [GitHub repository](https://github.com/julian-kreis/data-vis-final)
- **Process book:** -----------------------LINK TO THE PROCESS BOOK HERE-----------------------LINK TO THE PROCESS BOOK HERE-----------------------

## Explore the visualizations
- **Word frequency scatterplot:** Select a genre to compare each word's frequency per 10,000 words with its frequency in the other genres. The word search filters the plotted words. The NSFW toggle masks or unmasks explicit terms in this chart, and hovering over a point shows its frequency and genre ratio.
- **Word cloud:** Shows the 80 most frequent words across the collected lyrics. Larger words occur more often overall; size does not indicate that a word is unique to one genre.
- **Word count and vocabulary:** Compares the middle 50% and median of each genre's song word counts and unique-word counts.
- **Line count and repetition:** Compares song line counts with the percentage of repeated lines.
- **Rhyme and repeated words:** Compares the percentages of lines classified as exact rhymes, slant rhymes, repeated words, and the combined measure. The rhyme classification is algorithmic and should be treated as an estimate.
For the summary charts, use the dropdowns to change the sort order. Hover over a colored interval for its quartiles and median; the selected metric is emphasized while the other metrics fade.

## Data
Track metadata comes from the [Spotify Tracks Dataset on Hugging Face](https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset). The collection script selects popular tracks (popularity above 30) from the five genres and retrieves lyrics through [LRCLIB](https://lrclib.net/). Lyrics are cleaned and filtered to retain songs estimated to be at least 70% English.
The included processed sample contains 1,138 songs:
| Genre | Songs |
| --- | ---: |
| EDM | 432 |
| Country | 246 |
| Rock | 222 |
| Pop | 160 |
| Hip-Hop | 78 |
These are sample-level comparisons, not a census of every song in each genre. Exact/slant rhyme and repeated-line metrics are derived using the analysis scripts; they are not human annotations.

## Repository contents
- `index.html` — the website and D3 visualizations.
- `data/` — collected and processed lyrics, song-level summaries, genre summaries, and word-frequency data in CSV, JSON, and text formats.
- `python/` — scripts for retrieving lyrics and producing the cleaned data and summaries.
- `requirements.txt` — Python dependencies used by the data-processing scripts.
The website uses D3.js for charts, `d3-cloud` for the word cloud, and `obscenity` for the optional explicit-word masking. These frontend libraries are loaded from jsDelivr; no frontend build step is required.

## Run locally
From the repository directory, install the Python requirements and start a local static web server:
```powershell
py -m pip install -r requirements.txt
py -m http.server 8000
```
Open [http://localhost:8000](http://localhost:8000). Use an HTTP server rather than opening `index.html` directly so the browser can load the JSON data files.

## Rebuild the data
The processed data is already included, so these steps are optional. Rebuilding requires an internet connection to access Hugging Face and LRCLIB; lyric retrieval can take a while because requests are rate limited.
```powershell
py -m pip install -r requirements.txt
py python\get_songs.py
$env:PYTHONUTF8 = "1"
py python\clean_song_data.py
py python\song_summaries.py
py python\word_frequencies.py
py python\overall_summary.py
```

## References
- [Spotify Tracks Dataset](https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset)
- [LRCLIB](https://lrclib.net/)
- [D3.js](https://d3js.org/)
- [d3-cloud](https://github.com/jasondavies/d3-cloud)
- [obscenity](https://www.npmjs.com/package/obscenity)
- [pronouncing](https://pypi.org/project/pronouncing/)
- [PanPhon](https://pypi.org/project/panphon/)
- [wordfreq](https://pypi.org/project/wordfreq/)
