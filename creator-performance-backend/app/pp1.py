"""Small PP1 report adapters. No research estimators or collection jobs run here."""

import re
import sqlite3
import sys
from pathlib import Path

from app.modules.module_c.schemas import Report

TREND_ROOT = Path(__file__).resolve().parents[2] / "trend-intelligence"
_EXPLANATIONS = {
    "brightness": "Average brightness describes the whole image. Check important details in the mobile preview; this measure cannot establish their visibility.",
    "contrast": "Global contrast describes variation in light and dark areas. Inspect the actual subject and text before testing a stronger separation.",
    "saturation": "Average saturation describes overall colour intensity. Compare a possible colour edit at mobile size rather than treating this measure as a quality target.",
    "text_coverage": "This is the area of detected text regions, not recognized words. Check the intended words yourself at mobile size.",
    "min_text_height_mobile": "The smallest detected region may appear small at mobile size. A person still needs to check whether its words are readable.",
}


def explain_c(report: Report) -> dict:
    """Prepare local explanations for the optional report narrator."""
    findings = {f.metric: f for f in report.findings}
    rows = [(key, findings[key]) for key in _EXPLANATIONS if key in findings]
    return {
        "items": [
            {"finding_id": finding.id, "metric": key, "text": _EXPLANATIONS[key], "source": "rules"}
            for key, finding in rows
        ],
    }


def analyze_b(title: str, category: str) -> dict:
    """Use Module B's stored topics and keyword ranker without downloading a model."""
    db_path = TREND_ROOT / "data" / "trends.db"
    if not db_path.is_file():
        return {"status": "unavailable", "maturity": "experimental", "matches": [], "suggestions": [],
                "limitations": ["The local topic database is unavailable."]}
    # This module is a sibling application with absolute imports; add its project root once.
    if str(TREND_ROOT) not in sys.path:
        sys.path.insert(0, str(TREND_ROOT))
    from database import db  # type: ignore
    from retrieval import rank  # type: ignore

    domain = category.capitalize()
    with sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        topics = db.load_topics(con, domain)
    matches = rank.rank_topics(title, topics, mode="keyword", k=5)
    evidence = [{
        "topic": m["topic_text"], "source": m["source"],
        "evidence_type": "sample" if m["source"] == "sample_seed" else "collected_observation",
        "source_url": m.get("source_url"), "first_seen_at": m["first_seen_at"],
        "last_seen_at": m["last_seen_at"], "matched_terms": sorted(rank.tokens(title) & rank.tokens(m["topic_text"])),
    } for m in matches]
    suggestions = [
        {"text": f"Consider an angle connecting your idea with “{m['topic']}”. Check whether that connection fits the actual video.",
         "topic": m["topic"], "evidence_type": m["evidence_type"]}
        for m in evidence[:3]
    ]
    limits = [
        "Topic matching is keyword based and experimental; a match does not show popularity growth or a viral trend.",
        "Collection dates are observation dates, not evidence of current momentum.",
    ]
    if any(t["source"] == "sample_seed" for t in topics):
        limits.append("Sample seed topics are illustrative fixtures, not real observations.")
    if not evidence:
        limits.append("Insufficient recent evidence: no recent stored topic matched the title. "
                      "This is not evidence that the idea is unpopular.")
    return {"status": "completed" if evidence else "limited", "maturity": "experimental",
            "source_data": "stored topics", "matches": evidence, "suggestions": suggestions,
            "topics_in_category": len(topics), "limitations": limits}


def _local_integrity(title: str, description: str, thumbnail_text: str, transcript: str,
                     complete: bool, reason: str) -> dict:
    stop = {"with", "from", "that", "this", "have", "your", "about", "there", "will", "what", "when"}
    from_title = {x for x in re.findall(r"\w+", f"{title} {description} {thumbnail_text}".lower()) if len(x) >= 4 and x not in stop}
    from_transcript = {x for x in re.findall(r"\w+", transcript.lower()) if len(x) >= 4 and x not in stop}
    shared = sorted(from_title & from_transcript)[:8]
    observations = []
    if shared:
        observations.append({"category": "Not verifiable from supplied material", "claim": "Title or thumbnail wording",
                             "explanation": f"The transcript repeats some terms from the proposed wording: {', '.join(shared)}. Word overlap does not verify the promise or the video's truth.",
                             "evidence_excerpt": None, "timestamp": None})
    return {"status": "limited", "maturity": "experimental", "observations": observations,
            "thumbnail_text_source": "user_supplied" if thumbnail_text else "unavailable",
            "method": "local_term_overlap", "limitations": [reason,
                "A supplied transcript is not independent factual verification.",
                "No automatic contradiction or truth judgment was made."]}


async def analyze_a(title: str, description: str, thumbnail_text: str, transcript: str, complete: bool) -> dict:
    if not transcript.strip():
        return {"status": "unavailable", "maturity": "experimental", "observations": [],
                "thumbnail_text_source": "user_supplied" if thumbnail_text else "unavailable", "method": "none",
                "limitations": ["No transcript was supplied, so content integrity cannot be assessed."]}
    if not complete or len(transcript.strip()) < 200:
        return _local_integrity(title, description, thumbnail_text, transcript, complete,
                                "The supplied transcript is not marked complete or is too short for a full comparison.")
    return _local_integrity(title, description, thumbnail_text, transcript, complete,
                            "Transcript comparison uses local term overlap only; no automatic truth judgment was made.")


def combine(a: dict, b: dict, c: dict) -> dict:
    actions = []
    if c.get("status") == "completed":
        actions.extend({"action": r["action"], "basis": "Module C rule", "evidence_ids": r["evidence_ids"]}
                       for r in c["raw"]["recommendations"])
        if c["raw"]["measurements"].get("text_coverage") is not None:
            actions.append({"action": "Read the actual thumbnail words at mobile size; text regions do not reveal the words.",
                            "basis": "Module C text-region measurement", "evidence_ids": ["measure_text_coverage"]})
    if b.get("matches"):
        actions.append({"action": b["suggestions"][0]["text"], "basis": "Module B stored topic match",
                        "evidence_ids": [b["matches"][0]["topic"]]})
    if a.get("observations"):
        actions.append({"action": "Check each title and thumbnail promise against the full video before publishing.",
                        "basis": "Module A supplied-text comparison", "evidence_ids": []})
    summary_parts = []
    if c.get("status") == "completed":
        summary_parts.append("Thumbnail measurements and rule-based checks are available")
    if b.get("matches"):
        summary_parts.append("stored topic matches were found, with source dates and sample labels")
    if a.get("status") == "completed":
        summary_parts.append("the supplied transcript was compared with the proposed wording")
    elif a.get("status") == "limited":
        summary_parts.append("content integrity remains limited to a local wording check")
    return {"status": "partial", "modules": {
                "A": a, "B": b, "C": c,
                "D": {"status": "unavailable", "maturity": "planned", "title": "Coming Soon — Hook & Retention Analysis",
                      "limitations": ["No hook or retention analysis has been implemented."]},
                "E": {"status": "unavailable", "maturity": "planned", "title": "Coming Soon — Channel Performance Analysis",
                      "limitations": ["Private YouTube Studio CSV baselines are not implemented."]}},
            "report": {"summary": "; ".join(summary_parts).capitalize() + "." if summary_parts else "No analysis completed.",
                       "recommended_actions": actions[:5],
                       "limitations": ["This is an experimental diagnostic prototype, not a performance forecast.",
                                       "Modules D and E are unavailable. No CTR, view, or retention prediction is produced."]}}
