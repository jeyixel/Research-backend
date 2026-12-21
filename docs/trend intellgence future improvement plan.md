# Sri Lanka trend coverage and evidence-based freshness

## 1. Findings and intended outcome

The current database contains only **six non-sample topics** classified into the target categories: five Education, one Gaming, and **zero Cooking**. Several Education classifications are incorrect. Meanwhile, 51 of 54 YouTube references are Gaming.

Three implementation gaps explain the weak results:

- Collection depends heavily on Google Trends and YouTube popularity charts, with little category-specific local discovery.
- Freshness decays from `last_seen_at`, allowing repeated collection or manual imports to make old material appear fresh.
- The prediction adapter uses title-only keyword matching. The current results page displays stored evidence but **does not receive or render a numerical freshness score**.

Build an experimental **“Freshness — current local relevance”** score, supported by dated evidence. Keep collection health, topical similarity, novelty, and momentum separately visible.

Confirmed scope: low-cost MVP, Sri Lankan audiences, Sinhala/English including romanized Sinhala, and collection on this Windows PC. Tamil remains explicitly limited until evaluated.

## 2. Improve collection and evidence quality

### Broaden local coverage

- Add a reviewed source registry recording category, language, Sri Lankan audience relevance, collection method, and scoring eligibility.
- Introduce RSS/Atom ingestion for local publishers. Initial candidates: Gamer.LK for Gaming, Ministry of Education announcements for Education, and Pulse Recipes for Cooking. Validate feed availability, publication dates, relevant content, and permitted use before enabling each source; these endpoints could not be verified during this investigation.
- Retain Google Trends `geo=LK` as supplementary evidence. Preserve its publication date, region, related headlines, and source-reported status.
- Replace relative-date manual imports with explicit dated evidence records: source URL, publication/observation date, category, locality rationale, and optional event dates. Reimporting unchanged records must not refresh them.
- Use official examination calendars and verified local events as **seasonal context** for suggestions. Calendar proximity alone will not increase the numerical score.

### Improve YouTube examples

- Maintain an initial reviewed roster of 30 Sri Lanka-oriented channels, balanced across the three categories. Discover recent uploads through channel upload playlists, then retrieve metadata in batches.
- Supplement this with at most nine search requests daily, rotating category and language queries. Preserve search provenance; `regionCode=LK` establishes availability in Sri Lanka, not Sri Lankan audience demand. [Search API documentation](https://developers.google.com/youtube/data/reference/rest/v3/search/list)
- Keep popularity charts supplementary: their scope shifted to Music, Movies, and Gaming, explaining their poor fit for Education and Cooking. [YouTube revision history](https://developers.google.com/youtube/data/revision_history)
- Because additional analytics permission is unconfirmed, keep YouTube metadata out of the freshness calculation and derived topic classification. Display attributed references separately, preserving API categories. Document a later scoring integration contingent on approval for the specific use case. [YouTube analytics permissions](https://developers.google.com/youtube/terms/developer-policies#l.-additional-policies-on-derived-metrics-and-data-storage)

**The immediate score improvement comes from better non-YouTube evidence, retrieval, and temporal handling; expanded YouTube collection improves reference coverage.**

### Make collection dependable

- Run collection every six hours through Windows Task Scheduler, including a missed-run catch-up. Use the same configurable `TREND_DB_PATH` as the prediction backend.
- Record source runs, including successful empty responses, failures, skipped requests, accepted/rejected counts, and quota consumption.
- Prevent overlapping runs; use bounded retries, incremental collection, and transactional writes.
- Replace the nested GitHub workflow’s database-commit approach with local scheduling instructions. Keep generated databases out of Git.
- Apply YouTube refresh/deletion maintenance independently of successful collection, including when credentials are unavailable.

## 3. Replace misleading freshness with a reproducible calculation

### Evidence and retrieval

- Store publication time, collection time, first observation, latest observation, source identity, language, locality basis, and evidence type separately.
- Preserve Sinhala/Tamil combining marks during normalization. Replace substring classification with Unicode-aware phrases, local vocabulary, and reviewed aliases; ambiguous material remains unclassified.
- Deduplicate source items and group equivalent non-YouTube topics conservatively. Preserve original evidence and avoid merging different exam years, game versions, or events.
- Retrieve using title and description, with title as the primary signal. Keep transcript-based expansion outside this first release to avoid introducing unrelated spoken topics.
- Evaluate a locally installed LaBSE encoder against the existing model and character TF-IDF baseline. Preload models outside requests; retain an explicit TF-IDF fallback. Choose the deployment backend by held-out relevance performance, with CPU latency breaking ties.

### Proposed scoring rule

Eligible evidence must be real, appropriately categorized, relevant to Sri Lanka, dated, and permitted for scoring. Samples, undated imports, uncertain locality, and YouTube references are excluded.

For each qualifying topic:

```text
recency = 2 ^ (-evidence_age_days / 7)
contribution = relevance × recency

freshness_score = round(100 × mean(top three distinct topic contributions))
```

Use available qualifying topics when fewer than three exist, and report limited support.

- **Publisher evidence:** age starts at publication, not the latest fetch.
- **Google Trends snapshots:** age starts at the latest successful observation of the topic as active; label this as current appearance, not novelty.
- **Manual evidence:** use its verified evidence date.
- Default evidence horizon: 30 days. The seven-day half-life is an explicit experimental baseline, configurable and versioned.
- Establish separate relevance thresholds for each retrieval backend using labeled examples. Do not reuse the current universal `0.10` threshold.
- No qualifying matches returns `score: null`, meaning insufficient evidence—not zero freshness or an unpopular idea.
- If supporting sources have not been checked successfully within 24 hours, return a stale assessment with no current numerical score; retain dated evidence for inspection.
- Recollection, duplicate articles, and repeated manual imports must not independently increase the score.
- Keep momentum and saturation unknown. Replace unsupported “rising,” “viral,” and “off-trend” wording with observation-based descriptions.

Coverage is reported separately from the score: supporting topic count, independent publishers, language limitations, and collection status. More collection volume alone must not produce a higher score.

## 4. Carry the assessment through to the final results

- Package the shared trend logic under an importable `trend_intelligence` namespace, replacing the adapter’s `sys.path` manipulation and hardcoded database path.
- Make standalone idea discovery and prediction analysis call the same evidence retrieval and freshness service.
- Extend the existing prediction response additively with:
  - `freshness`: nullable score, assessment status, calculation time, method version, and explanation.
  - `coverage`: eligible evidence counts, source health, and language limitations.
  - Evidence identifiers, publication/observation dates, timing basis, locality reasons, relevance, and score contributions.
- Pass the already-submitted description and language through the backend adapter. Preserve existing endpoints and module failure isolation.
- Update [Results.tsx](C:/Users/Janith/Desktop/Youbeyo/Research-Frontend/src/app/video-prediction/Results.tsx) to show **“Freshness — current local relevance”**, the score when available, supporting evidence, and clear insufficient/stale states.
- Include the same assessment in Module F’s unified summary. Gemini may phrase approved explanations but cannot calculate or change scores, evidence, timestamps, or uncertainty.
- Avoid introducing an overall performance score: freshness is a topical diagnostic, not a forecast of views.

## 5. Validation, rollout, and documentation

- **Migration:** back up SQLite, add versioned migrations, isolate sample data, and retain legacy evidence without inventing missing provenance. Legacy rows become score-eligible only after verifiable recollection or review.
- **Regression tests:** cover Sinhala normalization, incorrect Education matches, duplicate imports, old articles fetched today, active recurring trends, absent publication dates, future timestamps, empty feeds, source outages, missing credentials, and stale caches.
- **Integration tests:** demonstrate that a newly collected relevant local article changes the backend assessment and displayed score; unrelated articles, duplicate observations, samples, and YouTube references do not.
- **UI tests:** cover numeric, limited, stale, and unavailable assessments, plus partial failure of other modules. Verify narrator output cannot alter the assessment.
- **Evaluation:** create 180 dated Sinhala/English/romanized queries balanced across categories, including irrelevant and evergreen cases. Use two reviewers, chronological development/test splits, and frozen evidence snapshots. Compare against current keyword matching and last-seen freshness.
- **Release targets:** at least 80% precision among accepted matches on held-out examples; lower freshness-rating error than the existing baseline; and reported results for each category/language group. These are proposed acceptance targets, not achieved accuracy claims.
- Run a seven-day collection pilot before claiming improved coverage. Require verified scoring sources in each category; if a category remains sparse, retain its limited status rather than filling it with fixtures.
- Document architecture, source validation, migration, scoring examples, evaluation results, Task Scheduler setup, and recovery procedures in `Research-backend/docs/Module B/LOCAL_TRENDS_AND_FRESHNESS_PLAN.md`, with links from the existing project and module documentation.

Implement in order: **provenance and migration → reliable local collection → retrieval and scoring → prediction integration → measured evaluation**.
