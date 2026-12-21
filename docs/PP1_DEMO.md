# PP1 demonstration — October 23, 2026

## Start the two local services

Use the existing environments and packages. From `Research-backend/creator-performance-backend`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

From `Research-Frontend` in another terminal:

```powershell
$env:VIDEO_PREDICTION_API_URL = "http://127.0.0.1:8000"
npm.cmd run dev -- --hostname 127.0.0.1 --port 3000
```

Open `http://127.0.0.1:3000/video-prediction`. If port 8000 is in use, run FastAPI on another port and set `VIDEO_PREDICTION_API_URL` to match. No trend collector, model training, package install, or live API key is needed for the default demo. The existing standalone Module C studio remains at `http://127.0.0.1:8000/`.

Gemini wording: set `MODULE_C_WRITER=gemini`, `GEMINI_API_KEY`, and (optionally) `MODULE_C_GEMINI_MODEL` in the backend's local environment or `.env`, restart FastAPI, then tick the consent checkbox in the page. **This makes one provider API call per analysis.** Gemini receives a JSON allowlist of the locally written summary, approved actions and evidence IDs, Module C findings and explanations, Module B suggestions, Module A local observations, and report limitations. It does not receive the image or raw form fields. Gemini only rewords these local results; Module A transcript comparison remains local. The backend checks returned IDs and wording, and falls back to local text for missing keys, quota limits, timeouts, invalid responses, disabled Gemini, or absent consent. Existing request and daily caps apply.

## Live example verified during implementation

The existing public-corpus thumbnail `--3C_KNBTyQ.jpg` was uploaded through the **Next.js route handler** to the new FastAPI endpoint with category `education`, title `How to study with ChatGPT`, manually entered thumbnail text `Study better`, and a supplied example transcript. Gemini consent was false. The page returned HTTP 200, and the combined response had `status=partial`:

| Module | Execution result | Example evidence |
|---|---|---|
| A | Limited | Local term overlap only; no truth or contradiction verdict. Thumbnail words marked `user_supplied`. |
| B | Completed retrieval; experimental capability | `How to study with ChatGPT` matched a **sample fixture**. Its stored date and sample label were returned; no momentum claim. |
| C | Completed diagnostic; experimental advice | Actual brightness `0.857056`, contrast `0.251971`, saturation `0.12429`, text-region area `0.204049`, nine detected regions, and six historical visual matches. Explanations came from local rules. |
| D, E | Unavailable | Visible coming-soon sections with no synthetic retention or channel metrics. |
| F | Partial report | Four evidence-based checks from the available modules, no overall performance score. |

Those numbers are one executed example, not hardcoded demo output or model accuracy claims. The original `/api/module-c/analyze` endpoint also returned HTTP 200 for the same genuine image. The existing Module C tests and new PP1 failure-isolation tests pass. The frontend page and route were checked with HTTP requests, TypeScript, and ESLint. A manual browser click-through remains a sensible final rehearsal on the presentation machine.

The production Next.js build passed, and the built page and upload route both returned HTTP 200. The existing frontend Vitest command could not start in this managed Windows environment because esbuild was denied access while resolving `vitest.config.ts`; this is a test-runner startup issue, not a failing application test. No new package was installed to work around it.

## What is implemented

- **Module C:** Existing upload validation, measurements, CRAFT text-region geometry when available, CLIP retrieval, historical comparisons, rule recommendations, mobile preview, and standalone studio are preserved. New report keeps its raw response and adds separate explanations. Existing research-only outcome predictors remain unused.
- **Gemini wording:** One optional, consented request rewrites the unified summary, prioritized actions, and approved Module C explanations. It can change wording only; the backend retains findings, measurements, action order, evidence, and limitations. Invalid output falls back to local text.
- **Module A:** Uses local term overlap to compare supplied wording with the transcript. It does not call Gemini or make a truth judgment. A supplied transcript does not independently establish truth.
- **Module B:** Reads the existing SQLite topic database, calls Module B's keyword ranker without downloading an embedding model, and shows dated matches and sample provenance. Matching is experimental and does not prove a topic is trending or growing. Missing or unmatched data produces an explicit unavailable/limited result.
- **Module F:** One backend response with independent A/B/C statuses, raw Module C values, suggestions, limitations, and up to five combined actions. D and E explicitly return unavailable.
- **Frontend:** One page with upload, title, category, title language, optional description, manually entered thumbnail words, transcript, completeness and Gemini consent controls, and all six module sections. It uses `VIDEO_PREDICTION_API_URL` on the Next.js server only.

## Scope and limitations

- The CLIP image/title cosine is an experimental similarity measurement for explicitly selected English titles. It is not an integrity judgment.
- CRAFT detects possible text regions but does **not** recognize the words. Pretrained OCR recognition was skipped for PP1 because it adds model/dependency and language reliability risk. Manual thumbnail text is explicitly labeled as user supplied.
- Module A's local term overlap is limited and cannot make a full integrity conclusion or independently verify truth.
- Module B's stored database currently contains sample fixtures and collected topic observations. Dates are observation dates, not a popularity-growth measure; some source domain assignments require review.
- Rule suggestions and historical relative views are design hypotheses and descriptive records. The trained outcome models have weak held-out results and are kept research-only. No CTR, view, confidence, or retention forecast is returned.
- Modules D (hook/retention) and E (private channel-history baselines) have no implemented analysis.

## After PP1

1. Conduct human review of C findings and recommendations, including Sinhala/Tamil readability and retrieval relevance; validate any OCR option before claiming language support.
2. Evaluate B topic classification, provenance, source freshness, and retrieval on labeled local examples; separate fixtures from collected observations at storage level.
3. Validate A transcript completeness and evidence judgments with human annotations; add robust timestamp parsing and claim extraction if useful.
4. Implement D only with genuine opening-video data and retention evidence; implement E only with consented private YouTube Studio CSV uploads and creator-specific baselines.
5. Design and validate a fusion rubric only after module evidence quality and coverage are measured. Preserve the current research weights and held-out evaluation artifacts.
