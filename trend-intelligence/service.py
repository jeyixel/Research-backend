"""One entry point the UI / Module F can call: analyse(idea, domain) -> structured report (dict)."""
import time

import config
from analysis_logging import LOGGER
from database import db
from ideas import llm_ideas, template_ideas
from processing.topics import load_trending, report_topic
from retrieval import embedder, match_topics, rank


def analyse(idea: str, domain: str, description: str = "", use_llm: bool = False) -> dict:
    """Analyze a content idea against domain trends and build a structured report.

    Args:
        idea: Core topic or headline idea from user.
        domain: Target content niche/domain (e.g., 'tech', 'fitness').
        description: Optional supplementary context or description.
        use_llm: Whether to invoke the LLM-based idea generation module.

    Returns:
        Structured dictionary report containing trend alignment, matched topics,
        trending domain items, reference videos, and suggested idea angles.
    """
    started = time.perf_counter()
    query = f"{idea}. {description}".strip(". ")
    stage = "load_data"
    if config.TREND_ANALYSIS_LOGS:
        LOGGER.info("analysis.start idea=%r domain=%r description_provided=%s",
                    idea, domain, bool(description.strip()))
    try:
        # Step 1: Load active trends, sample videos, and overall topic stats from SQLite
        with db.connect() as con:
            topics = db.load_topics(con, domain)
            videos = db.load_reference_videos(con, domain, limit=5, query=idea)
            all_topics = db.load_topics(con, None)
            video_topics = db.load_video_topics(con, domain) if config.SCORE_YOUTUBE else []
            trending = [report_topic(t) for t in load_trending(con, domain, k=100)]
        if config.TREND_ANALYSIS_LOGS:
            LOGGER.info("analysis.data_loaded domain=%r topics=%d scored_videos=%d reference_videos=%d all_topics=%d",
                        domain, len(topics), len(video_topics), len(videos), len(all_topics))

        # Step 2: Retrieve and rank candidate topics using time-aware semantic matching
        stage = "retrieve_and_rank"
        matches = rank.rank_topics(
            query, topics + video_topics, "semantic_fresh", k=config.TOP_K,
            log_candidates=config.TREND_ANALYSIS_LOGS,
        )
        topic_matches = match_topics.match_topics(idea, trending, description)
        # Counted topics decide the score. Without one, single videos and Google topics still give a weaker answer.
        single = rank.alignment(matches)
        if single["label"].startswith("Aligned"):
            single["label"] = "Partially aligned"
        verdict = match_topics.topic_alignment(topic_matches) or {
            **single,
            "trend_reason": "No topic shared by several channels matches your idea. The score comes only from single "
                            "videos or Google searches, which is weaker evidence." if matches else ""}
        backend = embedder.backend_name()
        if config.TREND_ANALYSIS_LOGS:
            LOGGER.info("analysis.retrieval_complete backend=%s candidates=%d returned_matches=%d",
                        backend, len(topics) + len(video_topics), len(matches))

        # Step 3: Assemble composite analytics report
        stage = "build_report"
        report = {
            "idea": idea, "domain": domain,
            "backend": backend,
            "sample_data": any(t["source"] == "sample_seed" for t in topics),
            "n_topics_in_domain": len(topics),
            "n_videos_scored": len(video_topics),
            "score_note": ("The alignment score is our own estimate. It is not from YouTube."
                           if topic_matches or any(m["source"] == "youtube" for m in matches) else ""),
            "trending_topics": trending[:config.TOPICS_SHOWN],
            "topic_matches": topic_matches,
            "trending_now": rank.trending_now(topics, k=8),
            "matches": matches,
            **verdict,
            "ideas": template_ideas(idea, domain, topic_matches + matches),
            "reference_videos": videos,
            "total_topics_all_domains": len(all_topics),
        }
        
        # Step 4: Optional LLM augmentation for creative angle generation
        if use_llm:
            stage = "llm_ideas"
            if config.TREND_ANALYSIS_LOGS:
                LOGGER.info("analysis.llm_started")
            report["llm_ideas"] = llm_ideas(idea, domain, topic_matches + matches)
            if config.TREND_ANALYSIS_LOGS:
                LOGGER.info("analysis.llm_complete ideas_returned=%s",
                            bool(report["llm_ideas"]))

        if config.TREND_ANALYSIS_LOGS:
            LOGGER.info(
                "analysis.complete alignment=%s label=%r matches=%d ideas=%d "
                "reference_videos=%d elapsed_ms=%.1f",
                report["trend_alignment"], report["label"], len(matches), len(report["ideas"]),
                len(videos), (time.perf_counter() - started) * 1000,
            )
        return report
    except Exception as exc:
        if config.TREND_ANALYSIS_LOGS:
            LOGGER.exception("analysis.failed stage=%s error_type=%s elapsed_ms=%.1f",
                             stage, type(exc).__name__, (time.perf_counter() - started) * 1000)
        raise
