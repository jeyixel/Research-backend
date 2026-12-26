# Trend Intelligence (Module B) — Open Issues & Comprehensive Improvement Plan

*Updated: 2026-12-26. What was done and when is in [diary.md](diary.md); this file lists what is open.*

---

## Current status (2026-12-26)

- [x] Views, subscriber counts and performance for channel size (item 28).
- [x] Every chart page, Sinhala searches, 30 followed channels, and a list of what was filtered out.
- [x] Topics found by counting channels, checked by Janith, shown in the report and matched with the idea.

### Next up
- [ ] **YouTube derived-metrics approval (owner: Janith, not started):** apply through YouTube's [API form](https://support.google.com/youtube/contact/yt_api_form), choosing "Analytics & Reporting" under "Use Cases, API Integration, and Feature Implementation". [Policy](https://developers.google.com/youtube/terms/derived-metrics-policy). The score, topic counts and performance ratios all come from YouTube data, which may breach Developer Policies III.E.4.h until accepted. YouTube may refuse; `SCORE_YOUTUBE=false` switches all of it off.
- [ ] **Run `collect.py` daily.** Growth of chart topics is unknown until about 2 weeks are stored.
- [ ] **Web app Module B still uses the old data:** `analyze_b` in `creator-performance-backend/app/pp1.py` reads only Google and manual topics, so it disagrees with the report here.
- [ ] **Sinhala meaning:** the model was not trained on Sinhala, so matching relies on shared words and the spelling list in `processing/topics.py` (`ALIASES`). Try LaBSE (item 17).
- [ ] **Limits are guesses:** 4 channels, 1.5× growth, 1.5× views and 0.55 similarity were picked by looking at one day of data. Check them against more reviewed days.
- [ ] Some topic names are still vague ("gift", "multiplayer"), and different spellings of a word not on the list split its count.
- [ ] News and exam-site feeds (section 1, item 2).

---

## 1. Data Collection & Sri Lankan Source Coverage

1. **Too few live trend topics & over-reliance on Google Trends RSS (`collectors/google_trends.py`)**
   - Google Trends RSS (`geo=LK`) returns only ~10 snapshot items per run, heavily skewed toward breaking news, cricket, football, and entertainment. Only 1 live topic was tagged Gaming (false positive) and 0 were Cooking. Long-term LK feed availability is also not guaranteed.
   - **Feed publication dates and context are discarded:** `parse_feed()` parses `pub_date` (`pubDate`) and `news` items, but `run()` never persists `pub_date`, related headlines/sources, or region (`geo=LK`) to SQLite.
   - **Upgrade:** Retain Google Trends `geo=LK` as a *supplementary* signal only, and persist `pubDate`, region, related headlines, and source-reported traffic/status.

2. **Add a Reviewed Sri Lankan Source Registry & RSS/Atom Publisher Ingestion**
   - Build a reviewed source registry recording for every source: `source_id`, category/domain, language(s), Sri Lankan audience relevance rationale, collection method, terms/robots compliance status, and `scoring_eligible` flag.
   - Add an RSS/Atom collector for real Sri Lankan publishers across all three domains. Initial candidates to validate before enabling (verify feed availability, reliable publication dates, category relevance, and permitted use):
     - **Gaming:** e.g., Gamer.LK and verified Sri Lankan gaming/esports feeds.
     - **Education:** e.g., Ministry of Education announcements, exam/UGC notices, and verified local student/ed-tech feeds.
     - **Cooking:** e.g., Pulse Recipes and verified Sri Lankan cooking/recipe publishers.
   - **Web scraping evaluation note:** If evaluating any non-RSS/non-API site later, verify site Terms of Service and `robots.txt` first; strongly prefer official APIs and RSS/Atom feeds.

3. **Upgrade Manual Curated Topics & Add Seasonal Calendar Context (`collectors/manual_import.py`, `data/manual_topics.csv`)**
   - **Relative-date bug & fabricated history:** `manual_import.py` currently uses `days_ago_first` and `days_ago_last`, loops daily to fabricate synthetic observations, and re-importing unchanged rows refreshes `last_seen_at` to today — making stale topics appear fresh.
   - **Upgrade:** Replace relative-date columns with **explicit dated evidence records**: `topic_text`, `domain`, `source_url`, `evidence_date` (or `published_at`), `language`, `locality_rationale`, and optional `event_start_date` / `event_end_date`. Re-importing an unchanged record must be idempotent and never refresh its age.
   - **Seasonal context:** Add official Sri Lankan examination calendars (O/L, A/L, Grade 5 Scholarship, university/Z-score releases) and verified local cultural/food events (Avurudu, Vesak, Ramazan, Christmas, etc.) as **seasonal context** for content suggestions. Calendar proximity alone must **not** inflate the numerical freshness score.

4. **YouTube Reference Videos — Coverage Gaps & Policy Boundaries (`collectors/youtube.py`)**
   - **Decision changed 2026-12-25 (replaces the next point for popular-chart videos):** they now count towards the score (`SCORE_YOUTUBE`, on by default). Derived-metrics approval has not been applied for yet; see "Next up" above.
   - **Excluded from scoring (deliberate policy boundary):** YouTube API metadata is shown only as attributed reference links and does **not** affect trend/freshness scores (so trending GTA 6 videos, for instance, do not raise the score). Keep YouTube out of freshness calculations and derived topic classification until YouTube's Developer Policy / derived-metrics amendment approval is explicitly confirmed for this use case. Preserve original API categories and document any future scoring integration as contingent on official approval.
   - **Education chart HTTP 404 in LK:** `videoCategoryId=27` fails with HTTP 404 for `regionCode=LK`, forcing the overall-chart fallback.
   - **`mostPopular` scope shift:** Since July 2025, YouTube narrowed `mostPopular` charts mostly to Music, Movies, and Gaming, explaining why Education (1) and Cooking (2) coverage is almost empty compared to Gaming (51). Keep `mostPopular` supplementary only.
   - **Done 2026-12-26:** all chart pages are read (up to 200 videos each).
   - **Done 2026-12-26:** 30 channels are followed. Original plan: Populate a reviewed, balanced roster of **~30 Sri Lanka-oriented YouTube channels** (~10 Gaming, ~10 Education, ~10 Cooking) so `collect_channels()` pulls recent uploads cheaply via upload playlists (`1` quota unit per call) plus batched `videos.list` metadata lookups where needed.
   - **Done 2026-12-26:** 9 searches a day; YouTube now allows 100 a day, separate from the other quota. Original plan: Optionally supplement the channel roster with at most **9 `search.list` calls/day** (rotating category and English/Sinhala/Romanised queries within quota). Preserve search provenance and explicitly note that `regionCode=LK` establishes *availability* in Sri Lanka, not verified Sri Lankan audience demand.
   - **30-day retention purge must run independently:** Currently `db.purge_old_reference_videos(con)` only runs at the end of `youtube.run()` and is skipped if `YOUTUBE_API_KEY` is missing or an error occurs. Run 30-day refresh/deletion maintenance unconditionally on every collection run (even without credentials) and also filter expired rows at query time.

5. **Scheduling, Dependable Collection & Run Ledger (`collect.py`, `.github/workflows/collect_trends.yml`)**
   - **Broken GitHub Actions workflow:** `.github/workflows/collect_trends.yml` sits below the repository root (so GitHub ignores it), uses the wrong working directory/DB paths, and tries to `git add` & commit `data/trends.db` (which is gitignored). Keep generated SQLite databases out of Git and replace the nested workflow with local scheduling instructions.
   - **Local automation (deferred for now):** A Windows Task Scheduler job was declined for now, so collection is manual. When ready for continuous tracking, configure a **6-hour Windows Task Scheduler job** with missed-run catch-up using the same configurable `TREND_DB_PATH` as the FastAPI backend.
   - **Run ledger & operational safety:**
     - Add a `collection_runs` (or `source_runs`) SQLite table recording source ID, start/end timestamps, status (`success`, `empty_success`, `failed`, `skipped`), accepted/rejected/duplicate counts, error details, and YouTube API quota units consumed.
     - Prevent overlapping collector runs (process lock / DB guard).
     - Add bounded retries, incremental fetching, transactional writes, and per-source failure isolation so one failing feed never aborts other sources.

### 28. Video performance relative to channel size (`collectors/youtube.py`, `database/db.py`)

**Problem:** `reference_videos` has no views or subscriber counts, so a video that flopped and one that took off look the same. 1M views is excellent for a small channel and ordinary for a very large one.

**Checked 2026-12-26** (live, read-only fetch for the 71 stored videos from 64 channels; all returned both numbers; median video age 3 days):

| Channel subscribers | Videos | Median views ÷ subscribers |
|---|---|---|
| under 10k | 2 (too few to trust) | 65 |
| 10k–100k | 24 | 1.36 |
| 100k–1M | 26 | 0.28 |
| 1M and over | 19 | 0.28 |

**Collect**
- [x] `viewCount` (also `likeCount`, `commentCount`): add `statistics` to the `part` of the existing `videos.list` chart calls (no extra quota).
- [x] `subscriberCount`: `channels.list?part=statistics`, up to 50 channel IDs per call (1 quota unit per call).
- [x] Followed-channel uploads come from `playlistItems`, which has no statistics: add a batched `videos.list` call for them.
- [x] Video duration (`contentDetails`), so Shorts and long videos can be compared separately.
- [x] Save the time the counts were read. Keep a history per run (video ID, time, views) so growth can be measured, under the same 30-day purge.
- [x] Allow missing values: channels can hide subscriber counts, and likes or comments can be absent. Counts from YouTube are rounded.

**Measure**
- [x] Do not use views ÷ subscribers alone across all sizes: it is normally higher for small channels. Compare a video with channels of a similar size, or better, with the same channel's median recent views.
- [x] Account for age: a 1-day-old and a 2-week-old video are not comparable on total views. Compare at similar ages, or use growth between runs.
- [x] Set a minimum subscriber count (a 145-subscriber channel scored 111×) and use medians, because of outliers (one video had 221M views on 121k subscribers).
- [x] Remember that the popular chart only holds videos that are already doing well. A channel's own uploads give the "normal" to compare against.

**Policy:** a performance ratio is a derived metric from YouTube API data (Developer Policies III.E.4.h), so include it in the derived-metrics application (Step 9 above) and put it behind a setting.

---

## 2. Database Schema, Provenance & Sample Isolation (`database/db.py`)

6. **Old `sample_seed` data is mixed into live results**
   - `sample_seed` topics currently live in the `topics` table and still appear in alignment scores, `trending_now()`, and `creator-performance-backend/app/pp1.py` responses.
   - **Upgrade:** Isolate sample fixtures from real collected observations at the storage and query level. Exclude `sample_seed` from all real scoring and production views by default; only allow sample fixtures in an explicit, clearly labeled demo mode.

7. **Missing provenance & temporal separation (needs versioned SQLite migrations)**
   - The current `topics` table only stores `first_seen_at`, `last_seen_at`, `source`, and `language` (which silently defaults to `'en'` even for Sinhala/Tamil text).
   - **Upgrade:** Back up `data/trends.db`, introduce versioned SQLite migrations, and store separately:
     - `published_at` (original publisher/feed timestamp, nullable)
     - `evidence_date` (verified date for manual entries)
     - `collected_at`, `first_seen_at`, `last_seen_at`
     - `source_id`, `source_type` (`rss_publisher`, `google_trends`, `manual_curated`, `sample_seed`), `evidence_type`
     - `region`, `language` (`en`, `si`, `si-Latn`, `ta`, `mixed`, `unknown`), `locality_basis`
     - `scoring_eligible` boolean
   - Preserve legacy rows during migration without fabricating missing timestamps; legacy rows become score-eligible only after verifiable recollection or manual review.

8. **[Done 2026-12-26] Sinhala and Tamil combining marks (vowel signs) are stripped (`database/db.py`, `retrieval/rank.py`)**
   - `db.normalise()` uses `re.sub(r"[^\w\s]", " ", text.lower())` and `rank.tokens()` uses `re.findall(r"\w+", ...)`. Python's `\w` excludes Unicode combining marks (`Mn`/`Mc`), which strips Sinhala/Tamil vowel modifiers and halant/virama characters, corrupting `topic_key` deduplication and splitting words in keyword matching.
   - **Upgrade:** Normalize with Unicode NFC and preserve combining marks alongside letters/numbers (e.g., `unicodedata.category` filtering or `regex` `\p{L}\p{M}\p{N}`) across both `db.normalise()` and `rank.tokens()`.

9. **Deduplication & conservative topic clustering**
   - Deduplicate identical/near-identical source items across publishers and conservatively cluster equivalent non-YouTube topics with persistent cluster membership and provenance.
   - Avoid over-merging distinct exam years (e.g., `2025 A/L` vs `2026 A/L`), game versions/patches, or separate events.

10. **Read-only connections for runtime analysis**
    - Use read-only SQLite connections (with WAL mode enabled on the writer) during API/UI reads so scheduled background collection cannot lock or interfere with user requests.

---

## 3. Classifier (`processing/classify.py`)

11. **Remaining substring false positives on 6+ character English keywords**
    - Short English keywords (`len < 6`) now enforce word boundaries, which fixes traps like `rice` in `price` and `ict` in `victory`.
    - However, keywords with `len >= 6` still use unanchored substring matching (intended for hashtags like `#easyrecipe`), and broad words like `results`, `course`, `english`, `degree`, `survival`, `chicken`, `dinner`, `science` still misclassify sports/news items (e.g., match *results*, *English* Premier League, *of course*).
    - **Upgrade:** Enforce proper word/phrase boundaries for English keywords (handling `#hashtag` tokens explicitly instead of removing boundaries on all 6+ char terms), add negative/disambiguation checks for sports/news noise, and leave ambiguous items as `Other`.

12. **Keyword-only coverage gaps**
    - Titles that do not contain a listed keyword become `Other` — including relevant topics like `claude ai` and Sinhala Free Fire titles.

13. **Thin Sinhala & Romanised Sinhala lists; no Tamil support**
    - Expand Sinhala-script and Romanised Sinhala keywords and reviewed local aliases from real titles in `trends.db` and followed Sri Lankan channels.
    - Keep Tamil explicitly marked as limited until local Tamil keywords/models are evaluated by competent readers.

14. **No classification accuracy measurement & model upgrade path**
    - Hand-label a stratified sample of real collected titles before and after classifier edits to track per-category and per-script precision/recall.
    - Next step: evaluate an **embedding-prototype classifier** (or optional batch LLM-assisted classification on collected non-YouTube items) for topics keywords miss, while keeping low-confidence items as `Other`.

---

## 4. Retrieval, Embeddings & Reproducible Freshness Scoring (`retrieval/`, `config.py`)

15. **Misleading freshness decay (`last_seen_at`) and overstated lifecycle/momentum labels (`retrieval/rank.py`)**
    - `freshness()` currently decays from `last_seen_at`, so re-fetching an old article or re-importing a manual CSV resets freshness toward `1.0`.
    - `lifecycle()` (`new` / `sustained` / `fading`), `trending_now()`, and `alignment()` (`Off-trend`) overstate what snapshot observations establish.
    - **Upgrade:** Separate these concepts cleanly in data and UI:
      - **Source freshness:** time since the source was last successfully checked (including successful empty responses).
      - **Publication date** vs. **First observed** vs. **Last observed**.
      - **Popularity:** original source metric with units, region, and window (otherwise `unknown`).
      - **Momentum & saturation:** explicitly `unknown` until comparable longitudinal observations exist. Replace `new` / `sustained` / `fading` with observation-based descriptions (`first_observed_recently`, `repeatedly_observed`, `not_recently_observed`), and replace `Off-trend` / `No matching trends found` with **insufficient matching evidence** (never implying an idea is bad or unpopular).

16. **Implement the Reproducible Experimental Freshness Score ("Freshness — current local relevance")**
    - **Eligible evidence:** Only real, correctly categorized, Sri Lanka-relevant, dated, score-permitted non-YouTube items. Exclude `sample_seed`, undated manual rows, uncertain locality, and YouTube references.
    - **Evidence age anchor (30-day default horizon, configurable 7-day half-life baseline):**
      - Publisher RSS/Atom articles → age from `published_at` (not latest fetch).
      - Google Trends snapshots → age from latest active observation (labeled *current appearance*, not novelty).
      - Manual curated evidence → age from verified `evidence_date`.
    - **Proposed scoring formula:**
      ```text
      recency = 2 ^ (-evidence_age_days / 7)
      contribution = relevance × recency
      freshness_score = round(100 × mean(top 3 distinct topic contributions))
      ```
      *(When fewer than 3 distinct qualifying topics match, average the available topics and flag `limited_support`.)*
    - **Abstention, staleness, and anti-inflation rules:**
      - Zero qualifying matches → return `score: null` (`insufficient_evidence`), not `0`.
      - Supporting sources not successfully checked within **24 hours** (warn after **12 hours**) → return `status: stale` with `score: null`, while still displaying dated evidence for inspection.
      - Duplicate articles, repeated fetches, repeated manual imports, or larger raw collection volume alone must **not** increase the score.
    - **Separate Coverage reporting:** Expose supporting topic count, independent publisher count, source health/last-checked status, and language limitations separately from the numerical score.

17. **Multilingual embedding gaps, uncalibrated thresholds & mid-request model downloads (`retrieval/embedder.py`, `config.py`)**
    - **Model language gap:** Default `paraphrase-multilingual-MiniLM-L12-v2` does **not** list Sinhala or Tamil on its model card.
    - **Model benchmark:** Evaluate locally installed **`sentence-transformers/LaBSE`** (and optionally `intfloat/multilingual-e5-base`) against `MiniLM` and character n-gram TF-IDF on held-out Sinhala, English, and Romanised queries; choose the deployment backend by held-out relevance with CPU latency breaking ties.
    - **Per-backend calibration:** Current weights (`W_SIM=0.7, W_FRESH=0.3`), half-life (`7.0`), and universal `MIN_SIMILARITY=0.10` are uncalibrated heuristics. Neural cosine and TF-IDF cosine are not on the same scale — establish **separate relevance thresholds per retrieval backend** using labeled examples.
    - **Explicit offline/backend selection & preloading:** `embedder._load_st()` currently attempts to download from Hugging Face on the first live request with no offline switch. Add explicit backend/offline configuration (`labse` / `minilm` / `tfidf` + offline guard) and preload the model outside request handlers, retaining a deterministic TF-IDF fallback.
    - **Query construction:** Retrieve using **title + description**, with title as the primary signal. Keep transcript-based expansion out of the first release so unrelated spoken tangents do not trigger false topic matches.
    - **Reference video ranking check:** Verify the newly added idea-based ordering in `db.load_reference_videos(..., query=idea)` handles Sinhala/Tamil combining marks cleanly and remains strictly separate from scoring.

---

## 5. Idea Generation & Wording (`ideas.py`)

18. **[Done 2026-12-26, except checking the default model] Prompt claim risk & unhandled exceptions in `ideas.py`**
    - The optional Anthropic prompt (`ideas.py:61-62`) explicitly permits calling topics *"rising"* or *"viral"* when `lifecycle` is merely `new` or `sustained`. Remove unsupported momentum wording and restrict claims strictly to dated observed evidence.
    - The API call (`client.messages.create(...)` on lines 65–67) is **outside** the `try/except` block, so API errors, timeouts, or bad keys crash the entire `analyse()` request instead of falling back to `template_ideas()`.
    - Default `LLM_MODEL = "claude-sonnet-5-5"` in `config.py` should be verified/updated or aligned behind a clean optional writer interface consistent with the main backend.

19. **Richer standalone discovery outputs (Goal 1 in `PROJECT_CONTEXT.md`)**
    - For creators who have **not** filmed a video yet (no video file or Studio CSV required), expand discovery ideas to include: idea title/topic, **why now** (timestamped evidence + source link), Sri Lankan category/language fit, original suggested angle, opening hook (first 10–30s), format (tutorial/challenge/comparison/etc.), freshness classification, and explicit evidence limitations — clearly separating observed recent trends from evergreen or exploratory ideas.

---

## 6. Packaging, Backend API & Frontend Integration

20. **Remove `sys.path` hacks and hardcoded DB paths (`creator-performance-backend/app/pp1.py`)**
    - `app/pp1.py` currently adds `TREND_ROOT` to `sys.path`, imports generic top-level `database`/`retrieval` names, and hardcodes `TREND_ROOT / "data" / "trends.db"`.
    - **Upgrade:** Package Module B under a clean importable `trend_intelligence` namespace with relative imports and share one configurable `TREND_DB_PATH` across the collector, standalone UI, and FastAPI backend.

21. **Upgrade FastAPI Module B adapter & unify endpoints (`app/pp1.py`, `app/main.py`)**
    - `app/pp1.py` currently runs `rank_topics(title, topics, mode="keyword", k=5)` — ignoring `description`, `title_language`, embeddings/TF-IDF, and returning **no numerical freshness score or coverage metadata**.
    - **Upgrade:**
      - Have standalone discovery (`GET /api/trends/discover`), topic alignment (`POST /api/trends/align`), and unified pre-upload analysis (`POST /api/pp1/analyze` / future `POST /api/analyze`) call the **same shared retrieval and freshness service**.
      - Pass the already-submitted `description` and `title_language` through the backend adapter while preserving existing endpoints and module failure isolation.
      - Extend the prediction response **additively** with:
        - `freshness`: nullable `score`, `status`, `calculated_at`, `method_version`, `explanation`.
        - `coverage`: eligible evidence counts, independent publishers, source health, language limitations.
        - Per-match evidence: evidence ID, publication/observation dates, timing basis, locality rationale, relevance, recency, and score contribution.

22. **Frontend display & Module F / Gemini Narrator integration (`Research-Frontend/src/app/video-prediction/Results.tsx`, `app/narrator.py`)**
    - Update `Results.tsx` to render **“Freshness — current local relevance”**, displaying the numerical score when available, supporting dated evidence, coverage/source health, and clear `limited`, `stale`, `insufficient_evidence`, and `unavailable` states.
    - Include the same freshness assessment in Module F's unified summary. Keep Gemini narrator strictly bounded to phrasing approved explanations — it must never compute or modify freshness scores, evidence, timestamps, or uncertainty states.
    - Keep freshness framed as a topical diagnostic — do **not** turn it into an overall video performance forecast.

---

## 7. Testing, Measured Evaluation & Rollout

23. **Expand automated test coverage (`tests/`)**
    - Currently only `tests/test_youtube.py` and uncommitted `tests/test_classify.py` exist. Add:
      - **Unit & regression tests:** Sinhala/Tamil combining-mark normalization, Education/Gaming false-positive traps (e.g., football results, English Premier League), duplicate RSS/manual imports, old articles fetched today (must not reset age), active recurring Google Trends snapshots, missing `published_at`, future timestamps, empty feeds vs. failed feeds, source outages, missing API credentials, stale cache (>24h), sample-fixture isolation, and `ideas.py` provider fallback.
      - **Integration tests:** Prove a newly collected relevant local article changes the backend assessment and displayed freshness score; unrelated articles, duplicate fetches, `sample_seed` rows, and YouTube references do **not**.
      - **Frontend UI tests (`Research-Frontend`):** Cover numeric, limited, stale, and unavailable Module B states, partial failures of other modules, and verify narrator output cannot alter the assessment.

24. **Human-labeled evaluation & 7-day collection pilot (`evaluation/evaluate_retrieval.py`)**
    - `evaluation/labels_sample.csv` is smoke-test data against `sample_seed` only — do **not** report its P@5 numbers as real results.
    - Create an evaluation dataset of **180 dated queries** (English, Sinhala, Romanised Sinhala) balanced across Gaming, Education, and Cooking, including irrelevant and evergreen cases.
    - Use **two reviewers**, chronological development/test splits, and frozen evidence snapshots to compare the upgraded pipeline against current keyword matching and `last_seen_at` freshness.
    - **Proposed release acceptance targets** *(goals, not achieved claims)*: at least **80% precision** among accepted matches on held-out examples, lower freshness-rating error than the existing baseline, and reported metrics broken down by category and language group.
    - Run a **7-day collection pilot** before claiming improved coverage. Require verified scoring sources in each category; if a category stays sparse, retain its `limited` status rather than padding it with fixtures.

---

## 8. Documentation & Repository Hygiene

25. **[Done 2026-12-26] Broken file links in `docs/what each file does.md`:** File paths currently point to an old directory (`C:/Users/Janith/Desktop/trend-intelligence/...`) instead of `Research-backend/trend-intelligence/...`.
26. **Complete Module B technical documentation:** Document the upgraded architecture, source registry & validation records, SQLite migrations, scoring examples, evaluation results, Task Scheduler setup, and failure recovery procedures (e.g., in `Research-backend/docs/Module B/LOCAL_TRENDS_AND_FRESHNESS_PLAN.md`), and link from `trend-intelligence/README.md`, `Research-backend/docs/PROJECT_CONTEXT.md`, and `Research-backend/docs/PP1_DEMO.md`.
27. **Git hygiene:** Commit or organize the uncommitted 2026-12-25 changes, keep `data/trends.db` and DB backups out of Git, and run `collect.py` after the DB migration and source updates so live data reflects the fixed classifier.

---

## Recommended Implementation Order

1. **Provenance & DB Migration:** Back up `trends.db`, add versioned migrations, isolate `sample_seed`, add temporal/provenance fields and `collection_runs` ledger, fix Unicode combining marks in `db.normalise()` and `rank.tokens()`.
2. **Classifier Hardening & Reliable Local Collection:** Fix 6+ char English boundary false positives + expand Sinhala/Romanised lists, add reviewed Sri Lankan RSS/Atom source registry, upgrade `manual_import.py` to explicit dated records + seasonal calendar, populate the 30-channel Sri Lankan YouTube roster + standalone 30-day purge, and set up local scheduling when ready.
3. **Retrieval & Reproducible Freshness Scoring:** Preload + benchmark `LaBSE` vs. `MiniLM` vs. TF-IDF with per-backend thresholds and offline guard, implement the `relevance × recency` freshness formula + coverage/staleness gates, replace overstated lifecycle wording, and harden `ideas.py`.
4. **Backend Packaging & Frontend Integration:** Package `trend_intelligence` cleanly, share `TREND_DB_PATH`, wire additive `freshness` + `coverage` + evidence into FastAPI (`app/pp1.py` / discovery & alignment endpoints), Module F narrator, and `Research-Frontend`'s `Results.tsx`.
5. **Verification, 7-Day Pilot & Measured Evaluation:** Add unit/regression/integration/UI tests, run the 7-day collection pilot, evaluate on the 180-query labeled set, and update all docs/links.
