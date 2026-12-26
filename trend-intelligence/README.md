# Trend Intelligence Engine (Module B) — PP1 prototype

Answers three questions for a Sri Lankan creator: **what's trending**, **is my idea relevant**, **how can I use it**
— from *collected, dated data* (not LLM guesses).

## Quick start (5 min)
```bash
pip install -r requirements.txt
python collect.py               # live collection
python demo.py "Minecraft Survival Episode 1" Gaming
streamlit run app.py
```
Set `YOUTUBE_API_KEY` for the YouTube collector.
Fallback if the Google feed has no LK data: put topics in `data/manual_topics.csv`.
To follow a channel, add a row with only `channel_name`, `channel_url` (a `/@handle` or `/channel/UC...` link)
and optionally `domain`; its latest 50 uploads are saved, to learn its usual views and to count towards topics.

Each run reads the Sri Lankan popular charts, 9 broad Sinhala searches (27 the first time) and followed channels, and
saves views, likes, comments and subscriber counts. Run it daily, so growth can be measured.
`python collect.py --show-filtered` also lists every kept and dropped video in `data/filter_report.txt`.
`python -m processing.topics` prints the topics found, by counting different channels.

Example rows for `data/manual_topics.csv` (first a topic, then a channel to follow; with `domain`, all its videos count there):

```csv
topic_text,domain,source_url,days_ago_first,days_ago_last,channel_name,channel_url
O/L exam timetable,Education,https://example.com,0,0,,
,Cooking,,,,Example channel,https://www.youtube.com/@example
```

### API keys
The project loads settings from a project-root `.env` file. Copy `.env.example` to `.env`
and set `YOUTUBE_API_KEY=your_key` there. Keep `.env` private; it is ignored by Git.
Environment variables already set in the shell or deployment environment take precedence.
Set `TREND_ANALYSIS_LOGS=true` in `.env` to print the analysis pipeline, every topic candidate,
and its similarity/freshness scores in the terminal running Streamlit. The idea title is logged;
the optional description is not. Leave it unset or set it to `false` to disable these logs.
Restart Streamlit after changing `.env` for the setting to take effect.

## Module B contract for Module F (see `service.analyse`)
Returns `trend_alignment` (0–1, or `None` with insufficient recent evidence), `label`, `trend_reason`, `trending_topics`
(topics several channels share), `topic_matches` (those your idea matches), `matches` (single videos and searches, with
dates/sources), `ideas`, `trending_now` (Google searches).

## Scoring (heuristic, uncalibrated)
When the idea matches a trending topic, the best match decides: `0.5 * relevance + 0.2 * freshness + 0.3 * strength`.
Strength combines the number of channels, growth against earlier weeks, and views for channel size.
Steady and cooling topics are at most "Partially aligned".

Otherwise single videos and searches are used, also at most "Partially aligned":
`S = 0.7 * similarity + 0.3 * freshness`, freshness = 0.5^(age_days / 7). Weights/half-life/thresholds
are starting values -> tune on labelled examples (`evaluation/`).

- Only topics seen, and videos published, in the last 30 days are used. Older topics stay in the database.
- Matches below a similarity cut-off are dropped (0.40 with embeddings, 0.10 with TF-IDF). With no match
  left there is no score.
- YouTube popular-chart videos count towards the score (age from publish date, one per channel).
  Set `SCORE_YOUTUBE=false` to switch this off.

## Layout
collectors/ (google_trends, youtube, manual_import) · database/db.py · processing/ (classify, topics, performance, text) ·
retrieval/ (embedder, rank, match_topics) · ideas.py · service.py · app.py · evaluation/ · .github/workflows/collect_trends.yml

## Known limitations (be upfront at PP1)
- Google Trends RSS: ~10 items/country, snapshot only, news-heavy, LK availability unverified.
- Education and Cooking depend on YouTube search and followed channels, because the charts barely cover them.
- Topic growth is reliable only after about 2 weeks of daily collection. Limits come from one day of data.
- YouTube API data is purged after 30 days. Scoring with it needs YouTube's
  [derived-metrics approval](https://developers.google.com/youtube/terms/derived-metrics-policy)
  (Developer Policies III.E.4.h). Until accepted, keep this in mind or set `SCORE_YOUTUBE=false`.
- Similarity falls back to TF-IDF without `sentence-transformers` (works, but weaker; same as keyword matching on short titles).
- The embedding model is not trained on Sinhala; Sinhala matching relies on shared words and a spelling list.
- Lifecycle labels (new/sustained/fading) and alignment thresholds are heuristics.
- Evaluation labels in `labels_sample.csv` are for smoke-testing only; label real collected topics before reporting P@5.
