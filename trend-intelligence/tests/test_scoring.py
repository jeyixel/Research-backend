"""Offline tests for what counts as evidence in the alignment score.

A temporary database is used and similarity is faked, so no model or network is needed.
"""
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import numpy as np

import config
import service
from collectors import youtube
from database import db
from retrieval import embedder


def add_video(con, video_id, channel, title="GTA VI gameplay", category="20", age_days=1, collected_days=0):
    now = db.now_utc()
    con.execute(
        "INSERT INTO reference_videos(video_id, title, channel_id, channel_title, category_id, domain, published_at,"
        " source_url, collected_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (video_id, title, channel, channel, category, "Gaming",
         (now - timedelta(days=age_days)).strftime("%Y-%m-%dT%H:%M:%SZ"),
         f"https://youtu.be/{video_id}", db.iso(now - timedelta(days=collected_days))))


def add_topic(con, text, source="google_trends", age_days=0):
    db.upsert_observation(con, text, "Gaming", source, seen_at=db.now_utc() - timedelta(days=age_days))


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        patches = [
            patch.object(config, "DB_PATH", Path(self.temp_dir.name) / "trends.db"),
            patch.object(config, "INCLUDE_SAMPLE_DATA", False),
            patch.object(config, "SCORE_YOUTUBE", True),
            patch.object(config, "TREND_ANALYSIS_LOGS", False),
            patch.object(embedder, "similarities", lambda query, docs: np.full(len(docs), 0.8)),
            patch.object(embedder, "backend_name", lambda: "fake"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.temp_dir.cleanup)

    def test_old_and_sample_topics_are_ignored_but_kept(self):
        with db.connect() as con:
            add_topic(con, "recent topic")
            add_topic(con, "old topic", age_days=31)
            add_topic(con, "sample topic", source="sample_seed")
            self.assertEqual([t["topic_text"] for t in db.load_topics(con, "Gaming")], ["recent topic"])
            with_samples = {t["topic_text"] for t in db.load_topics(con, "Gaming", include_samples=True)}
            self.assertEqual(with_samples, {"recent topic", "sample topic"})
            self.assertEqual(con.execute("SELECT COUNT(*) FROM topics").fetchone()[0], 3)

    def test_nothing_recent_gives_no_score(self):
        with db.connect() as con:
            add_topic(con, "old topic", age_days=60)
        report = service.analyse("GTA VI", "Gaming")
        self.assertIsNone(report["trend_alignment"])
        self.assertEqual(report["label"], "Insufficient recent evidence")
        self.assertEqual((report["matches"], report["ideas"], report["score_note"]), ([], [], ""))

    def test_chart_videos_are_scored_once_per_channel(self):
        with db.connect() as con:
            add_video(con, "a", "one")
            add_video(con, "b", "one", age_days=2)
            add_video(con, "c", "two")
            add_video(con, "upload", "three", category="channel")
            add_video(con, "found", "six", category="search")
            add_video(con, "old", "four", age_days=31)
            add_video(con, "expired", "five", collected_days=31)
        report = service.analyse("GTA VI", "Gaming")
        self.assertEqual(sorted(m["source_url"][-1] for m in report["matches"]), ["a", "c"])
        self.assertGreater(report["trend_alignment"], 0.5)
        self.assertEqual(report["label"], "Partially aligned")       # no shared topic, only single videos
        self.assertIn("not from YouTube", report["score_note"])
        self.assertIn("published 1 day(s) ago", report["ideas"][0]["why"])

    def test_topic_shared_by_channels_decides_the_score(self):
        with db.connect() as con:
            for i in range(5):
                add_video(con, f"t{i}", f"ch{i}", title=f"Bizon Sinhala video{i}")
                con.execute("INSERT INTO video_sources VALUES (?,?,?,?)", (f"t{i}", "chart", db.iso(db.now_utc()), db.iso(db.now_utc())))
        with patch.object(embedder, "similarities", lambda query, docs: np.zeros(len(docs))):
            report = service.analyse("Bizon guide", "Gaming")
            other = service.analyse("Chess guide", "Gaming")
        self.assertEqual([t["topic_text"] for t in report["trending_topics"]], ["bizon"])
        self.assertEqual(report["trending_topics"][0]["n_channels"], 5)
        self.assertEqual(report["label"], "Aligned with current trends")
        self.assertIn("5 channels this week", report["trend_reason"])
        self.assertIn("5 channels this week", report["ideas"][0]["why"])
        self.assertIsNone(other["trend_alignment"])
        with patch.object(config, "SCORE_YOUTUBE", False):
            self.assertEqual(service.analyse("Bizon guide", "Gaming")["topic_matches"], [])

    def test_fresh_but_unrelated_videos_give_no_score(self):
        with db.connect() as con:
            add_video(con, "a", "one", age_days=0)
        with patch.object(embedder, "_st_model", object()), \
                patch.object(embedder, "similarities", lambda query, docs: np.full(len(docs), 0.3)):
            report = service.analyse("leaking kitchen tap", "Gaming")
        self.assertIsNone(report["trend_alignment"])

    def test_youtube_scoring_can_be_switched_off(self):
        with db.connect() as con:
            add_video(con, "a", "one")
        with patch.object(config, "SCORE_YOUTUBE", False):
            report = service.analyse("GTA VI", "Gaming")
        self.assertIsNone(report["trend_alignment"])
        self.assertEqual(len(report["reference_videos"]), 1)

    def test_old_videos_are_purged_without_an_api_key(self):
        with db.connect() as con:
            add_video(con, "expired", "one", collected_days=31)
        with patch.object(config, "YOUTUBE_API_KEY", ""):
            youtube.run()
        with db.connect() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM reference_videos").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
