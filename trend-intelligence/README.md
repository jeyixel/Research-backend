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
SAMPLE demo topics are ignored by default. To demo with them, run `python collect.py --seed` and set
`TREND_INCLUDE_SAMPLES=true`.
Fallback if the Google feed has no LK data: put topics in `data/manual_topics.csv`.
To follow a channel, add a row with only `channel_name`, `channel_url` (a `/@handle` or `/channel/UC...` link)
and optionally `domain`; its latest 10 uploads are saved as reference videos (links only, not scored).

### API keys
The project loads settings from a project-root `.env` file. Copy `.env.example` to `.env`
and set `YOUTUBE_API_KEY=your_key` there. Keep `.env` private; it is ignored by Git.
Environment variables already set in the shell or deployment environment take precedence.
Set `TREND_ANALYSIS_LOGS=true` in `.env` to print the analysis pipeline, every topic candidate,
and its similarity/freshness scores in the terminal running Streamlit. The idea title is logged;
the optional description is not. Leave it unset or set it to `false` to disable these logs.
Restart Streamlit after changing `.env` for the setting to take effect.

## Module B contract for Module F (see `service.analyse`)
Returns `trend_alignment` (0–1, or `None` with insufficient recent evidence), `label`, `matches` (evidence with dates/sources), `ideas`, `trending_now`.

## Scoring (heuristic, uncalibrated)
`S = 0.7 * similarity + 0.3 * freshness`, freshness = 0.5^(age_days / 7). Weights/half-life/thresholds
are starting values -> tune on labelled examples (`evaluation/`).

- Only topics seen, and videos published, in the last 30 days are used. Older topics stay in the database.
- Matches below a similarity cut-off are dropped (0.40 with embeddings, 0.10 with TF-IDF). With no match
  left there is no score.
- YouTube popular-chart videos count towards the score (age from publish date, one per channel).
  Set `SCORE_YOUTUBE=false` to switch this off.

## Layout
collectors/ (google_trends, youtube, manual_import) · database/db.py · processing/classify.py ·
retrieval/ (embedder, rank) · ideas.py · service.py · app.py · evaluation/ · .github/workflows/collect_trends.yml

## Known limitations (be upfront at PP1)
- Google Trends RSS: ~10 items/country, snapshot only, news-heavy, LK availability unverified.
- Gaming/Education/Cooking coverage needs curated + manual topics on top of the feed.
- YouTube API data is purged after 30 days. Scoring with it needs YouTube's
  [derived-metrics approval](https://developers.google.com/youtube/terms/derived-metrics-policy)
  (Developer Policies III.E.4.h). Until accepted, keep this in mind or set `SCORE_YOUTUBE=false`.
- Similarity falls back to TF-IDF without `sentence-transformers` (works, but weaker; same as keyword matching on short titles).
- Sinhala / Romanised Sinhala not yet tested with embeddings; domain keyword lists are English-first.
- Lifecycle labels (new/sustained/fading) and alignment thresholds are heuristics.
- Evaluation labels in `labels_sample.csv` are for smoke-testing only; label real collected topics before reporting P@5.
