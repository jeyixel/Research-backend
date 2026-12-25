# Stale trend data: findings and fix plan (2026-12-25)

## What I found in trends.db
- `collect.py` does update it: the latest observation is 2026-12-25 08:48 UTC.
- Topics never expire. Only YouTube reference videos are purged (30 days). There is no practical size limit; the file is 128 KB.
- 30 of 68 topics are fake `sample_seed` demo rows. The rest are Google Trends rows, many from 18–19 October.
- Gaming has no real recent topic: only samples and one false positive (`live score`).
- "GTA VI" scores 0.301. No GTA VI topic exists; the closest is the sample "GTA 5 mods gameplay", 81 days old, freshness 0.00.
- The score averages the top 3 matches, so two weak ones drag it down.
- The GTA VI items you saw are YouTube videos. They are not scored because YouTube's [Developer Policies](https://developers.google.com/youtube/terms/developer-policies) (III.E.4.h) forbid making your own metrics from API data without its approval.
- "0 new observations" is expected when the same topics were already logged that hour (UTC).

## Recommendation: expire at read time, don't auto-delete
History is small and is needed later for momentum and evaluation.

## Steps
1. In `database/db.py` `load_topics`, return only topics seen in the last 30 days (new `TOPIC_MAX_AGE_DAYS` in `config.py`).
2. Exclude `sample_seed` there too, unless a demo flag is set.
3. Apply the same rules in `creator-performance-backend/app/pp1.py`, checking whether it uses `load_topics`.
4. When nothing qualifies, report "insufficient recent evidence" with no score, in `rank.alignment`, `service.py`, `app.py` and `demo.py`.
5. Re-run the classifier once over stored Google rows (backup first), so `real madrid` stops being Education.
6. Purge old reference videos even when the YouTube key is missing.
7. Add tests for the age limit, sample exclusion and the empty result.
8. Count YouTube chart videos in the score, as you prefer: freshness from publish date, one per channel in the top 3, labelled as our score (not YouTube's), with a `SCORE_YOUTUBE` off switch.
9. Apply for [derived-metrics approval](https://developers.google.com/youtube/terms/derived-metrics-policy) through YouTube's [API form](https://support.google.com/youtube/contact/yt_api_form). Until accepted, step 8 breaks the policy and YouTube can cut or end your API access; it may also refuse a trend score.

## What to expect
- With step 8, "GTA VI" scores about 0.71 instead of 0.301 (read-only test on 53 Gaming video titles). Without it, it shows "insufficient evidence".
- Better coverage is separate work: Sri Lankan RSS sources and dated manual topics (see the project issues doc).

## Needed from you
- Note from your last run: `collect.py` finished. The one failure was YouTube Education (category 27, HTTP 404), and the overall-chart fallback ran.
- "0 new observations" from `manual_import` is expected: `manual_topics.csv` has no topics.
- `demo.py "GTA VI walkthrough"` scored 0.292 (Off-trend); all of its top 5 matches are old samples.
- Your order: fix scoring first, then broaden the database.
- Is 30 days the right window?

## Done (2026-12-25)
- Steps 1–8 are in place, not committed. 12 tests pass here and 40 in the backend.
- Added: a similarity cut-off of 0.40 for embeddings. Without it "asdf qwerty zxcv" scored 0.457. It is from a small probe, not calibrated.
- "GTA VI" now scores 0.714; an unrelated idea gets no score.
- Re-classified 6 old Google rows; the backup is `data/trends.backup-20261225.db`.
- The web app's Module B has no chart videos (it has no score), so Gaming shows no matches there for now.
- Open: step 9 (yours), then broaden the database.
