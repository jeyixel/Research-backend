# Following channels in manual_topics.csv

Add a row with `channel_url` (and optionally `channel_name`, `domain`), leaving `topic_text` empty:

```csv
topic_text,domain,source_url,days_ago_first,days_ago_last,channel_name,channel_url
,Gaming,,,,Example channel,https://youtube.com/@example
```

`python collect.py` then saves that channel's latest 10 uploads as reference videos. It needs `YOUTUBE_API_KEY`.

- Links must be `/@handle` or `/channel/UC...`.
- Without `domain`, each title is classified from its keywords.
- These videos are reference links only. They do not change the trend score, and are purged after 30 days.
