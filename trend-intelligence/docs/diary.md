# Diary

A short log of what we changed in Trend Intelligence, newest day first.

## 2026-12-26

**Data**
- **New source: YouTube search in Sinhala.** 9 broad searches a day (like "විභාග" or "sinhala recipe", never a topic name), next to the popular charts and Google Trends. It gives us Education and Cooking data the charts don't have.
- **Views and subscribers are now saved** for every video, with a view history. This shows whether a topic is really going viral or just being posted about.
- **We follow 30 local channels** (10 per category, in `data/manual_topics.csv`). Cooking went from 1 rising topic to 3.
- Read every chart page instead of only the first, and filter better. "Cookie Night" and "Taxi price" are gone from Cooking.
- `python collect.py --show-filtered` lists every video kept or dropped, and why.
- The database went from 71 to about 2,600 videos. Backup from before: `data/trends.backup-20261226-before-views.db`.

**Topics**
- **Topics are found by counting channels.** Several channels using the same phrase in a week makes a topic, compared with the weeks before.
- **Janith checked the 20 topics found:** 15 yes, 1 probably, 2 not sure (both about Free Fire's "Evo"), 2 no ("song", and "සේවා" as a name). Fixed: "song" is ignored, "සේවා" is now "කළමනාකරණ සේවා නිලධාරී", and "evo" shows as "evo (Free Fire)".

**Report**
- **The report shows trending topics and matches your idea against them**, with relevance, freshness and trend strength separately. English ideas can match Sinhala topics.
- Ideas that match only single videos can now be "Partially aligned" at most.
- A failed LLM call no longer breaks the report.

**Cleanup**
- Removed the sample `seed_topics.csv`, the finished review sheets, the old filter report and the old diagram (a new one is in `what each file does.md`).

**Still open**
- Run `collect.py` daily: chart topics need about 2 weeks before their growth is known.
- Apply for YouTube's derived-metrics approval.
