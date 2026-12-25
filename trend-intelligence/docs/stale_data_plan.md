# Stale trend data: findings and fix plan (2026-12-25)

## What I found in trends.db
- `collect.py` does update it: the latest observation is 2026-12-25 08:48 UTC.
- Topics never expire. Only YouTube reference videos are purged (30 days). There is no practical size limit; the file is 128 KB.
- 30 of 68 topics are fake `sample_seed` demo rows. The rest are Google Trends rows, many from 18–19 October.
- Gaming has no real recent topic: only samples and one false positive (`live score`).
- "GTA VI" scores 0.301. No GTA VI topic exists; the closest is the sample "GTA 5 mods gameplay", 81 days old, freshness 0.00.
- The score averages the top 3 matches, so two weak ones drag it down.
- The GTA VI items you saw are YouTube reference videos, which are deliberately not scored.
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

## What to expect
- "GTA VI" will show "insufficient evidence" until a real Gaming source exists. That is honest, not a new fault.
- Better coverage is separate work: Sri Lankan RSS sources and dated manual topics (see the project issues doc).

## Needed from you
- The `collect.py` problem text: it arrived only as `[Pasted text #2 +8 lines]`.
- Is 30 days the right window?
