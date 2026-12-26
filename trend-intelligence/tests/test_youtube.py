"""Offline tests for the YouTube collector.

All API responses are faked, and each test uses a temporary SQLite database, so
these tests do not contact YouTube or change the project's trends.db file.
"""
import sqlite3
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import requests

import config
from collectors import youtube
from database import db


def video(video_id, title, category_id="20", channel="channel", views="100"):
    """Build a small YouTube API-shaped video item for mocked responses."""
    return {
        "id": video_id,
        "snippet": {
            "title": title, "channelId": channel, "channelTitle": "Channel",
            "publishedAt": db.iso(db.now_utc() - timedelta(days=2)).replace("+00:00", "Z"), "categoryId": category_id,
        },
        "statistics": {"viewCount": views, "likeCount": "5"},
        "contentDetails": {"duration": "PT1M5S"},
    }


class FakeResponse:
    """Stand-in for requests.Response with just the methods the collector uses."""

    def __init__(self, items=None, status=200, next_page=None):
        self.data = {"items": items or []}
        if next_page:
            self.data["nextPageToken"] = next_page
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            error = requests.HTTPError(f"HTTP {self.status_code}")
            error.response = self
            raise error

    def json(self):
        return self.data


class FakeYouTube:
    """Answers each endpoint from simple tables and records the calls."""

    def __init__(self, charts=None, categories=("20", "27", "26"), search=None, uploads=None, extra=()):
        self.charts, self.categories = charts or {}, categories
        self.search, self.uploads, self.calls = search or {}, uploads or [], []
        items = [v for c in self.charts.values() if isinstance(c, list) for v in c]
        items += [v for vs in self.search.values() for v in vs] + self.uploads + list(extra)
        self.videos = {v["id"]: v for v in items}

    def get(self, url, params, timeout):
        self.calls.append((url, dict(params)))
        if url == youtube.CATEGORY_API:
            return FakeResponse([{"id": c, "snippet": {"assignable": True}} for c in self.categories])
        if url == youtube.CHANNEL_API:
            ids = params["id"].split(",") if "id" in params else ["UCfollowed"]
            return FakeResponse([{"id": i, "snippet": {"title": i, "country": "LK"},
                                  "statistics": {"subscriberCount": "1500"},
                                  "contentDetails": {"relatedPlaylists": {"uploads": "UU"}}} for i in ids])
        if url == youtube.PLAYLIST_API:
            return FakeResponse([{"contentDetails": {"videoId": v["id"]}} for v in self.uploads])
        if url == youtube.SEARCH_API:
            return FakeResponse([{"id": {"videoId": v["id"]}} for v in self.search.get(params["q"], [])])
        if "chart" not in params:
            return FakeResponse([self.videos[i] for i in params["id"].split(",") if i in self.videos])
        chart = self.charts.get(params.get("videoCategoryId"), [])
        return chart if isinstance(chart, FakeResponse) else FakeResponse(chart)

    def count(self, url):
        return sum(u == url for u, _ in self.calls)


class YouTubeCollectorTests(unittest.TestCase):
    """Test collection behavior without credentials, network access, or real data."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        folder = Path(self.temp_dir.name)
        for name, value in (("YOUTUBE_API_KEY", "test-key"), ("DB_PATH", folder / "trends.db"),
                            ("MANUAL_CSV", folder / "manual.csv"), ("SEARCH_QUERIES", {})):
            p = patch.object(config, name, value)
            p.start()
            self.addCleanup(p.stop)

    def run_with(self, fake, **kwargs):
        with patch.object(youtube.requests, "get", side_effect=fake.get), patch("builtins.print"):
            return youtube.run(**kwargs)

    def rows(self, table="reference_videos"):
        with db.connect() as con:
            return [dict(r) for r in con.execute(f"SELECT * FROM {table}")]

    def test_caps_requested_results_at_fifty_and_counts_new_and_refreshed(self):
        """Large limits are capped at 50; repeat IDs refresh rather than add rows."""
        fake = FakeYouTube({"20": [video("a", "Minecraft gameplay")], "27": [video("b", "Minecraft gameplay")],
                            "26": [video("c", "How to cook kottu")]})
        first, second = self.run_with(fake, max_results=100), self.run_with(fake, max_results=100)
        self.assertTrue(all(p["maxResults"] == 50 for _, p in fake.calls if "maxResults" in p))
        self.assertEqual((first["inserted"], first["refreshed"]), (3, 0))
        self.assertEqual((second["inserted"], second["refreshed"], second["stored"]), (0, 3, 3))

    def test_education_404_uses_overall_chart_without_overwriting_category_rows(self):
        gaming = video("same-id", "Minecraft gameplay")
        result = self.run_with(FakeYouTube({
            "20": [gaming], "27": FakeResponse(status=404), "26": [video("cook-id", "How to cook kottu")],
            None: [gaming, video("edu-id", "Grade 5 scholarship exam study", "22"),
                   video("other-id", "Daily news update", "25")]}))
        self.assertEqual((result["inserted"], result["stored"]), (3, 3))
        self.assertEqual((result["filtered_out"], result["skipped_duplicates"]), (1, 1))
        rows = {r["video_id"]: r for r in self.rows()}
        self.assertEqual((rows["same-id"]["domain"], rows["same-id"]["category_id"]), ("Gaming", "20"))
        self.assertEqual(rows["edu-id"]["domain"], "Education")

    def test_unavailable_education_category_uses_overall_chart(self):
        result = self.run_with(FakeYouTube({None: [video("edu-id", "Python programming tutorial", "27")]},
                                           categories=("20", "26")))
        self.assertEqual((result["inserted"], result["stored"]), (1, 1))

    def test_reads_every_chart_page(self):
        pages = {None: FakeResponse([video("one", "Minecraft gameplay")], next_page="p2"),
                 "p2": FakeResponse([video("two", "Roblox gameplay")])}
        fake = FakeYouTube(categories=("20",))
        original = fake.get

        def get(url, params, timeout):
            if params.get("videoCategoryId") == "20":
                return pages[params.get("pageToken")]
            return original(url, params, timeout)

        fake.get = get
        self.assertEqual(self.run_with(fake)["stored"], 2)

    def test_views_and_subscribers_are_stored_with_history(self):
        chart = [video("a", "Minecraft gameplay", views="100")]
        self.run_with(FakeYouTube({"20": chart}))
        with patch.object(db, "now_utc", return_value=db.now_utc() + timedelta(hours=6)):
            # It has left the chart, but its views are still read again.
            self.run_with(FakeYouTube(extra=[video("a", "Minecraft gameplay", views="900")]))
        self.assertEqual([s["views"] for s in self.rows("video_stats")], [100, 900])
        self.assertIsNone(self.rows("video_stats")[0]["comments"])
        self.assertEqual(self.rows()[0]["duration_s"], 65)
        self.assertEqual([(c["channel_id"], c["subscribers"]) for c in self.rows("channels")], [("channel", 1500)])
        # A refresh is not a new sighting, so retention still counts from when it was last found.
        self.assertEqual(self.rows()[0]["collected_at"], self.rows("video_stats")[0]["collected_at"])

    def test_search_fills_earlier_weeks_once_and_respects_the_repeat_limit(self):
        fake = FakeYouTube(search={"sinhala lesson": [video("s", "ICT පාඩම", "27"), video("x", "My cat", "22")]})
        with patch.object(config, "SEARCH_QUERIES", {"Education": ["sinhala lesson"]}):
            first, second = self.run_with(fake), self.run_with(fake)
            with patch.object(db, "now_utc", return_value=db.now_utc() + timedelta(days=1)):
                third = self.run_with(fake)
        self.assertEqual((first["searches"], second["searches"], third["searches"]), (3, 0, 1))
        self.assertEqual([(r["video_id"], r["domain"], r["category_id"]) for r in self.rows()], [("s", "Education", "search")])

    def test_search_stops_when_the_quota_is_used_up(self):
        fake = FakeYouTube()
        original = fake.get
        fake.get = lambda url, params, timeout: (FakeResponse(status=403) if url == youtube.SEARCH_API
                                                 else original(url, params, timeout))
        with patch.object(config, "SEARCH_QUERIES", {"Gaming": ["a", "b"]}):
            self.assertEqual(self.run_with(fake)["searches"], 1)
        self.assertEqual(self.rows("search_runs"), [])

    def test_followed_channel_uploads_keep_the_channel_domain(self):
        config.MANUAL_CSV.write_text("domain,channel_name,channel_url\nCooking,Ape Kussiya,https://youtube.com/@x\n", encoding="utf-8")
        result = self.run_with(FakeYouTube(uploads=[video("u", "Sunday vlog", "22")]))
        self.assertEqual(result["channel_videos"], 1)
        self.assertEqual((self.rows()[0]["domain"], self.rows()[0]["category_id"]), ("Cooking", "channel"))

    def test_stored_rows_in_the_wrong_category_are_removed(self):
        with db.connect() as con:
            db.save_video(con, video("skit", "More Like Cookie Night!", "22"), "Cooking", "26", "chart", db.iso(db.now_utc()))
        fake = FakeYouTube(extra=[video("skit", "More Like Cookie Night!", "22")])
        self.assertEqual(self.run_with(fake)["recheck_dropped"], 1)
        self.assertEqual((self.rows(), self.rows("video_stats"), self.rows("video_sources")), ([], [], []))

    def test_filter_report_lists_kept_and_dropped_with_reasons(self):
        result = self.run_with(FakeYouTube({"26": [video("c", "Kottu recipe", "26"), video("d", "Wedding dance", "22")]}))
        path = youtube.write_filter_report(result["filter_log"], Path(self.temp_dir.name) / "report.txt")
        text = path.read_text(encoding="utf-8")
        self.assertIn("Cooking chart: kept 1, dropped 1", text)
        self.assertIn("Wedding dance | Channel | not Cooking", text)


class MigrationTests(unittest.TestCase):
    def test_old_database_gains_columns_and_keeps_its_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.db"
            con = sqlite3.connect(path)
            con.executescript("""
                CREATE TABLE topics (topic_id INTEGER PRIMARY KEY, topic_text TEXT, topic_key TEXT, domain TEXT, language TEXT,
                                     source TEXT, source_url TEXT, first_seen_at TEXT, last_seen_at TEXT, UNIQUE(topic_key, source));
                CREATE TABLE reference_videos (video_id TEXT PRIMARY KEY, title TEXT, channel_id TEXT, channel_title TEXT,
                                     category_id TEXT, domain TEXT, published_at TEXT, source_url TEXT, collected_at TEXT);
                INSERT INTO topics VALUES (1, 'කොත්තු', 'ක ත ත', 'Cooking', 'en', 'manual', NULL, '2026-12-01', '2026-12-01');
                INSERT INTO reference_videos VALUES ('v', 't', 'c', 'c', '20', 'Gaming', '2026-12-01', 'u', '2026-12-02');""")
            con.close()
            for _ in range(2):                                  # opening it again must change nothing
                with db.connect(path) as con:
                    self.assertEqual(con.execute("SELECT topic_key FROM topics").fetchone()[0], "කොත්තු")
                    self.assertEqual(con.execute("SELECT title, views FROM reference_videos LEFT JOIN video_stats USING(video_id)")
                                     .fetchone()[:], ("t", None))
                    self.assertEqual(con.execute("SELECT source FROM video_sources").fetchone()[0], "chart")


if __name__ == "__main__":
    unittest.main()
