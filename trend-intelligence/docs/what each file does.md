## What this does

A **trend research tool for Sri Lankan creators**. You enter a video idea and pick Gaming, Education or Cooking. It shows what is trending in that category right now, whether your idea matches a trend, and how you could use it.

```mermaid
flowchart TD
    GT[Google Trends RSS] --> C[python collect.py]
    CH[YouTube popular charts] --> C
    SE[Broad Sinhala YouTube searches] --> C
    FO[Followed channels and manual topics<br/>data/manual_topics.csv] --> C
    C --> F[Keep Gaming, Education, Cooking<br/>processing/classify.py]
    F --> DB[(data/trends.db<br/>videos, views, subscribers)]
    DB --> T[Count different channels per topic<br/>processing/topics.py]
    DB --> P[Compare views with channel size<br/>processing/performance.py]
    P --> T
    T --> M[Match your idea with the topics<br/>retrieval/match_topics.py]
    I[Your idea] --> M
    M --> R[Report: service.py]
    R --> A[app.py or demo.py]
```

## How to use it

```powershell
pip install -r requirements.txt
python collect.py            # once a day
streamlit run app.py         # or: python demo.py "Christmas cake without oven" Cooking
```

`python collect.py --show-filtered` also lists every kept and dropped video in `data/filter_report.txt`.

## What the report shows

- **Trend alignment and verdict:** a 0–1 estimate, and one sentence saying which topic it comes from.
- **Trending topics your idea matches:** relevance, freshness and trend strength, separately.
- **Trending now:** topics several channels posted about this week, with their status, channel counts, views and an example.
- **Content angles:** suggestions based on the matched topics.
- **Single videos and Google searches:** weaker evidence, used for the score only when no topic matches.

| Status | Meaning |
|---|---|
| going viral | rising, with at least 1.5× usual views and 100,000 views in total |
| rising | share of channels at least 1.5× earlier weeks |
| popular now, growth not known yet | mostly on YouTube's chart, which has no earlier weeks yet |
| steady | about as common as before |
| cooling | clearly less common than before |

All limits and weights are starting guesses, not calibrated.

## Files

- [collect.py](../collect.py): runs the collectors.
- [collectors/youtube.py](../collectors/youtube.py): charts, searches, followed channels, views and subscribers. Needs `YOUTUBE_API_KEY`.
- [collectors/google_trends.py](../collectors/google_trends.py): Google Trends topics for Sri Lanka.
- [collectors/manual_import.py](../collectors/manual_import.py): topics you add by hand.
- [processing/classify.py](../processing/classify.py): decides the category, or drops the video.
- [processing/topics.py](../processing/topics.py): finds topics by counting different channels. `python -m processing.topics` prints them.
- [processing/performance.py](../processing/performance.py): compares views with what is usual for the channel or similar-sized channels.
- [processing/text.py](../processing/text.py): splits titles into words without breaking Sinhala.
- [database/db.py](../database/db.py): the SQLite tables.
- [retrieval/match_topics.py](../retrieval/match_topics.py): matches your idea with the topics.
- [retrieval/rank.py](../retrieval/rank.py) and [retrieval/embedder.py](../retrieval/embedder.py): rank single videos and searches by similar meaning.
- [ideas.py](../ideas.py): content angles, optionally written by an LLM.
- [service.py](../service.py): builds the report. [app.py](../app.py) and [demo.py](../demo.py) show it.
- [config.py](../config.py): settings, including the search words.
- [evaluation/](../evaluation): compares ranking methods. Its sample labels are only a smoke test.
- `docs/diary.md`: what changed and when. `docs/Trend intel project_issues.md`: what is still open.
