"""Offline tests for topic counting and performance."""
import unittest
from datetime import timedelta
from unittest.mock import patch

import numpy as np

import config
from database import db
from processing import topics
from retrieval import embedder, match_topics
from processing.performance import add_performance

NOW = db.parse_iso("2026-12-26T12:00:00+00:00")
_n = 0


def video(title, channel, days=2, views=1000, subs=20_000, source="search", country="LK", duration=600, first_seen_days=0,
          domain="Gaming"):
    global _n
    _n += 1
    at, seen = db.iso(NOW), db.iso(NOW - timedelta(days=first_seen_days))
    return {"video_id": str(_n), "title": title, "channel_id": channel, "channel_title": channel, "domain": domain,
            "published": NOW - timedelta(days=days), "duration_s": duration, "views": views, "subscribers": subs,
            "country": country, "history": [{"collected_at": at, "views": views}], "sources": {source: (seen, at)}}


def noise(days, n=20):
    """Unrelated uploads, so shares are measured against a realistic number of channels."""
    return [video(f"unrelated{days}x{i}", f"noise{days}-{i}", days) for i in range(n)]


def background():
    return noise(2) + noise(9) + noise(16)


class TopicTests(unittest.TestCase):
    def find(self, videos, **kw):
        return {t["topic_text"]: t for t in topics.find_topics(videos, NOW, **kw)}

    def test_new_phrase_on_several_channels_is_rising(self):
        found = self.find(background() + [video(f"Bizon update {i}", f"c{i}") for i in range(5)])
        self.assertEqual(list(found), ["bizon update"])
        self.assertEqual((found["bizon update"]["n_channels"], found["bizon update"]["status"]), (5, "rising"))

    def test_one_channel_repeating_itself_is_not_a_trend(self):
        self.assertEqual(self.find(background() + [video("Bizon update", "same") for _ in range(9)]), {})

    def test_equally_common_every_week_is_steady(self):
        vs = background() + [video("Chess", f"c{d}{i}", d) for d in (2, 9, 16) for i in range(5)]
        self.assertEqual(self.find(vs)["chess"]["status"], "steady")

    def test_viral_needs_strong_views_for_the_channel_size(self):
        peers = [video(f"peer{i}", f"p{i}", views=1000) for i in range(10)]
        weak = self.find(background() + peers + [video("Bizon", f"c{i}", views=900) for i in range(5)])
        strong = self.find(background() + peers + [video("Bizon", f"c{i}", views=60_000) for i in range(5)])
        self.assertEqual((weak["bizon"]["status"], strong["bizon"]["status"]), ("rising", "going viral"))

    def test_chart_topic_has_unknown_growth_until_there_is_history(self):
        chart = [video("Sheru Bhai", f"c{i}", source="chart", country="IN") for i in range(5)]
        t = self.find(background() + chart)["Sheru Bhai"]
        self.assertEqual((t["growth"], t["status"], t["n_local"]), (None, "popular now, growth not known yet", 0))
        old = [video("something else", f"o{i}", 20, source="chart", first_seen_days=15) for i in range(9)]
        self.assertEqual(self.find(background() + chart + old)["Sheru Bhai"]["status"], "rising")

    def test_foreign_search_results_do_not_count(self):
        self.assertEqual(self.find(background() + [video("Bizon", f"c{i}", country="US") for i in range(6)]), {})

    def test_specific_topic_survives_inside_a_bigger_one(self):
        vs = background() + [video("Free Fire Bizon", f"c{i}") for i in range(4)] + [video("FreeFire", f"d{i}") for i in range(12)]
        self.assertEqual(set(self.find(vs)), {"Free Fire", "Free Fire bizon"})

    def test_spellings_and_sinhala_count_together(self):
        titles = ["උසස් පෙළ ප්\u200dරතිඵල", "A/L Results 2026", "AL නොවේ a/l result", "උසස්පෙළ ප්‍රතිඵල නිකුත්"]
        found = self.find(background() + [video(t, f"c{i}") for i, t in enumerate(titles)])
        self.assertEqual(found["A/L results"]["n_channels"], 4)

    def test_everyday_words_are_learned_from_earlier_weeks_only(self):
        old = [video("වැඩේ", f"{d}{i}", 10, domain=d) for d in ("Gaming", "Cooking") for i in range(3)]
        new = [video("bizon", f"{d}{i}", 1, domain=d) for d in ("Gaming", "Cooking") for i in range(3)]
        self.assertEqual(topics.common_words(old + new, NOW), {"වැඩේ"})

    def test_switched_off_with_youtube_scoring(self):
        with patch.object(config, "SCORE_YOUTUBE", False):
            self.assertEqual(topics.load_trending(None, "Gaming"), [])


    def test_vague_name_gets_its_bigger_subject(self):
        found = self.find(background() + [video(f"evo gift{i} free fire", f"c{i}") for i in range(5)])
        self.assertIn("evo (Free Fire)", found)


def topic(name="A/L results", phrase="a_l results", status="rising", strength=0.8):
    return {"phrase": phrase, "topic_text": name, "status": status, "full_phrase": phrase, "n_channels": 6, "n_uploads": 6, "earlier": [2, 1], "trend_strength": strength,
            "last_seen_at": db.iso(NOW), "examples": [{"title": f"video {i}"} for i in range(3)]}


class MatchTests(unittest.TestCase):
    def match(self, idea, *topics_, sims=0.0, **kw):
        fake = sims if callable(sims) else (lambda q, docs: np.full(len(docs), sims))
        with patch.object(embedder, "similarities", fake), patch.object(embedder, "min_similarity", lambda: 0.4):
            return match_topics.match_topics(idea, list(topics_), now=NOW, **kw)

    def test_english_idea_matches_sinhala_spelling(self):
        for idea in ("How to check A/L results", "උසස් පෙළ ප්‍රතිඵල බලන හැටි"):
            m = self.match(idea, topic())
            self.assertEqual((len(m), m[0]["matched_by"]), (1, "words"))
            self.assertEqual(match_topics.topic_alignment(m)["label"], "Aligned with current trends")

    def test_long_names_need_two_of_three_words(self):
        t = topic("x", "කළමනාකරණ සේවා නිලධාරී")
        self.assertEqual(len(self.match("Management service exam past paper", t)), 1)
        self.assertEqual(self.match("Management tips", t), [])

    def test_sinhala_names_show_joined_letters(self):
        self.assertEqual(topics.display_name("විද්යාව"), "විද්\u200dයාව")

    def test_unrelated_or_half_matching_idea_does_not_match(self):
        self.assertEqual(self.match("leaking kitchen tap", topic()), [])
        self.assertEqual(self.match("football results", topic()), [])
        self.assertIsNone(match_topics.topic_alignment([]))

    def test_meaning_needs_two_similar_videos(self):
        one = lambda q, docs: np.array([0.9] + [0.0] * (len(docs) - 1))
        self.assertEqual(len(self.match("exam scores", topic(), sims=0.7)), 1)
        self.assertEqual(self.match("exam scores", topic(), sims=one), [])

    def test_moving_topic_is_preferred_and_counts_are_comparable(self):
        big, new = topic("Free Fire", "free_fire", "steady", 1.0), topic("bizon evo", "bizon")
        new.update(full_phrase="bizon evo", n_channels=9)
        m = self.match("Free Fire Evo Bizon review", big, new)
        self.assertEqual(m[0]["topic_text"], "bizon evo")
        self.assertGreater(m[0]["relevance"], m[1]["relevance"])
        self.assertIn("Without the popular chart", match_topics.topic_alignment(m)["trend_reason"])

    def test_steady_and_cooling_are_only_partially_aligned(self):
        for status in ("steady", "cooling"):
            m = self.match("chicken recipe", topic("chicken", "chicken", status, 1.0))
            self.assertEqual(match_topics.topic_alignment(m)["label"], "Partially aligned")

    def test_description_words_alone_do_not_match(self):
        self.assertEqual(self.match("My vlog", topic(), description="about A/L results"), [])


class PerformanceTests(unittest.TestCase):
    def test_own_history_beats_channel_size(self):
        """A million views is ordinary for a channel that usually gets a million."""
        big = [video("a", "big", views=1_000_000, subs=5_000_000) for _ in range(7)]
        small = [video("a", "small", views=5_000, subs=9_000) for _ in range(6)] + [video("hit", "small", views=50_000, subs=9_000)]
        add_performance(big + small, db.parse_iso)
        self.assertEqual((big[0]["performance"], small[-1]["performance"]), (1.0, 10.0))
        self.assertEqual(small[-1]["performance_basis"], "own channel")

    def test_similar_sized_channels_then_unknown(self):
        vs = [video("a", f"c{i}", views=100) for i in range(9)] + [video("b", "x", views=300), video("c", "y", subs=5_000_000)]
        add_performance(vs, db.parse_iso)
        self.assertEqual((vs[9]["performance"], vs[9]["performance_basis"]), (3.0, "similar-sized channels"))
        self.assertIsNone(vs[10]["performance"])

    def test_shorts_ages_and_missing_counts_are_not_mixed(self):
        vs = [video("s", "c", views=9_000, duration=30) for _ in range(6)] + [video("old", "c", days=25) for _ in range(6)]
        new, hidden = video("long", "c", days=1, views=50), video("h", "c", views=None, subs=None)
        add_performance(vs + [new, hidden], db.parse_iso)
        self.assertIsNone(new["performance"])
        self.assertIsNone(hidden["performance"])
        self.assertIsNone(hidden["views_per_subscriber"])


if __name__ == "__main__":
    unittest.main()
