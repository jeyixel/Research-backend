"""SQLite storage: topics and their observations, plus YouTube videos, channels, view history and where we found them."""
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import config
from processing.text import words

SCHEMA = """
CREATE TABLE IF NOT EXISTS topics (
    topic_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_text    TEXT NOT NULL,
    topic_key     TEXT NOT NULL,          -- normalised text, used for de-duplication
    domain        TEXT NOT NULL DEFAULT 'Other',
    language      TEXT DEFAULT 'en',
    source        TEXT NOT NULL,          -- google_trends | manual | sample_seed
    source_url    TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at  TEXT NOT NULL,
    UNIQUE(topic_key, source)
);
CREATE TABLE IF NOT EXISTS topic_observations (
    observation_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id               INTEGER NOT NULL REFERENCES topics(topic_id),
    collected_at           TEXT NOT NULL,
    run_bucket             TEXT NOT NULL,   -- collected_at truncated to the hour
    source_reported_status TEXT,
    source_reported_volume TEXT,            -- e.g. '200+' as reported by the source
    UNIQUE(topic_id, run_bucket)            -- re-running a collector can't duplicate
);
CREATE TABLE IF NOT EXISTS reference_videos (
    video_id     TEXT PRIMARY KEY,
    title        TEXT, channel_id TEXT, channel_title TEXT,
    category_id  TEXT, domain TEXT,
    published_at TEXT, source_url TEXT, collected_at TEXT,
    yt_category  TEXT,                    -- YouTube's own category label (category_id is where we found it)
    duration_s   INTEGER
);
CREATE TABLE IF NOT EXISTS video_stats (   -- one row per video per run, so growth can be measured
    video_id     TEXT NOT NULL, collected_at TEXT NOT NULL,
    views        INTEGER, likes INTEGER, comments INTEGER,       -- NULL = hidden or not returned
    PRIMARY KEY (video_id, collected_at)
);
CREATE TABLE IF NOT EXISTS channels (
    channel_id   TEXT PRIMARY KEY, title TEXT, country TEXT,
    subscribers  INTEGER,                 -- rounded by YouTube; NULL = hidden
    collected_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS video_sources (
    video_id      TEXT NOT NULL, source TEXT NOT NULL,           -- chart | search | channel
    first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
    PRIMARY KEY (video_id, source)
);
CREATE TABLE IF NOT EXISTS search_runs (   -- which weeks each search has covered (also limits searches per day)
    query TEXT NOT NULL, week_end TEXT NOT NULL, searched_at TEXT NOT NULL,
    PRIMARY KEY (query, searched_at, week_end)
);
"""
SCHEMA_VERSION = 1


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_iso(s: str) -> datetime:
    dt = datetime.fromisoformat(s)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def normalise(text: str) -> str:
    return " ".join(words(text))


def _migrate(con) -> None:
    """Bring an older trends.db up to date without losing rows."""
    if con.execute("PRAGMA user_version").fetchone()[0] >= SCHEMA_VERSION:
        return
    have = {r["name"] for r in con.execute("PRAGMA table_info(reference_videos)")}
    for column, kind in (("yt_category", "TEXT"), ("duration_s", "INTEGER")):
        if column not in have:
            con.execute(f"ALTER TABLE reference_videos ADD COLUMN {column} {kind}")
    con.execute("""INSERT OR IGNORE INTO video_sources
                   SELECT video_id, CASE category_id WHEN 'channel' THEN 'channel' ELSE 'chart' END,
                          collected_at, collected_at FROM reference_videos""")
    # Old keys had their Sinhala/Tamil vowel signs stripped.
    for r in con.execute("SELECT topic_id, topic_text, topic_key FROM topics").fetchall():
        key = normalise(r["topic_text"])
        if key and key != r["topic_key"]:
            con.execute("UPDATE OR IGNORE topics SET topic_key=? WHERE topic_id=?", (key, r["topic_id"]))
    con.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
    con.commit()


@contextmanager
def connect(path=None):
    path = path or config.DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(SCHEMA)
        _migrate(con)
        yield con
        con.commit()
    finally:
        con.close()


def upsert_observation(con, text, domain, source, source_url=None, language="en",
                       status=None, volume=None, seen_at: datetime | None = None) -> bool:
    """Insert/refresh a topic and log one observation. Returns True if a NEW observation row was added."""
    seen_at = seen_at or now_utc()
    key = normalise(text)
    if not key:
        return False
    row = con.execute("SELECT topic_id FROM topics WHERE topic_key=? AND source=?", (key, source)).fetchone()
    if row:
        topic_id = row["topic_id"]
        con.execute("UPDATE topics SET last_seen_at=MAX(last_seen_at, ?), source_url=COALESCE(?, source_url), domain=? WHERE topic_id=?",
                    (iso(seen_at), source_url, domain, topic_id))
    else:
        cur = con.execute(
            "INSERT INTO topics(topic_text, topic_key, domain, language, source, source_url, first_seen_at, last_seen_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (text.strip(), key, domain, language, source, source_url, iso(seen_at), iso(seen_at)))
        topic_id = cur.lastrowid
    bucket = seen_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H")
    cur = con.execute(
        "INSERT OR IGNORE INTO topic_observations(topic_id, collected_at, run_bucket, source_reported_status, source_reported_volume)"
        " VALUES (?,?,?,?,?)", (topic_id, iso(seen_at), bucket, status, volume))
    return cur.rowcount > 0


def save_video(con, item: dict, domain: str, found_in: str, source: str | None, at: str) -> bool:
    """Insert or refresh one YouTube API video. Returns True if it is new.

    `found_in` is the chart ('20', '26', 'overall'), 'search' or 'channel'; a chart outranks the other two.
    `source` None means a view-count refresh: the video was not found again, so its retention date stays.
    """
    sn, video_id = item["snippet"], item["id"]
    old = con.execute("SELECT category_id FROM reference_videos WHERE video_id=?", (video_id,)).fetchone()
    if old and found_in in ("search", "channel") and old["category_id"] not in ("search", "channel"):
        found_in = old["category_id"]
    con.execute(
        """INSERT INTO reference_videos(video_id, title, channel_id, channel_title, category_id, domain, published_at,
                                        source_url, collected_at, yt_category, duration_s)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(video_id) DO UPDATE SET title=excluded.title, channel_title=excluded.channel_title,
               category_id=excluded.category_id, domain=excluded.domain, yt_category=excluded.yt_category,
               duration_s=COALESCE(excluded.duration_s, duration_s),
               collected_at=CASE WHEN ? THEN excluded.collected_at ELSE collected_at END""",
        (video_id, sn.get("title", ""), sn.get("channelId"), sn.get("channelTitle"), found_in, domain,
         sn.get("publishedAt"), f"https://www.youtube.com/watch?v={video_id}", at, sn.get("categoryId"),
         duration_seconds(item.get("contentDetails", {}).get("duration")), source is not None))
    if source:
        con.execute("""INSERT INTO video_sources VALUES (?,?,?,?)
                       ON CONFLICT(video_id, source) DO UPDATE SET last_seen_at=excluded.last_seen_at""",
                    (video_id, source, at, at))
    stats = item.get("statistics")
    if stats:
        con.execute("INSERT OR REPLACE INTO video_stats VALUES (?,?,?,?,?)",
                    (video_id, at, *(_count(stats.get(k)) for k in ("viewCount", "likeCount", "commentCount"))))
    return old is None


def save_channel(con, item: dict, at: str) -> None:
    sn, stats = item.get("snippet", {}), item.get("statistics", {})
    subscribers = None if stats.get("hiddenSubscriberCount") else _count(stats.get("subscriberCount"))
    con.execute("INSERT OR REPLACE INTO channels VALUES (?,?,?,?,?)",
                (item["id"], sn.get("title"), sn.get("country"), subscribers, at))


def _count(value) -> int | None:
    return None if value is None else int(value)


def duration_seconds(text: str | None) -> int | None:
    """'PT1M5S' -> 65. Live streams report 'P0D', which is unknown rather than zero."""
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", text or "")
    if not m:
        return None
    d, h, mins, s = (int(x or 0) for x in m.groups())
    return (d * 86400 + h * 3600 + mins * 60 + s) or None


def delete_videos(con, video_ids) -> None:
    for table in ("reference_videos", "video_stats", "video_sources"):
        con.executemany(f"DELETE FROM {table} WHERE video_id=?", [(v,) for v in video_ids])


def purge_old_reference_videos(con, days=None):
    """Delete YouTube data past the retention limit, including counts and channels. Returns videos removed."""
    cutoff = iso(now_utc() - timedelta(days=days or config.YT_RETENTION_DAYS))
    removed = con.execute("DELETE FROM reference_videos WHERE collected_at < ?", (cutoff,)).rowcount
    con.execute("DELETE FROM video_stats WHERE collected_at < ?", (cutoff,))
    con.execute("DELETE FROM channels WHERE collected_at < ?", (cutoff,))
    for table in ("video_stats", "video_sources"):
        con.execute(f"DELETE FROM {table} WHERE video_id NOT IN (SELECT video_id FROM reference_videos)")
    return removed


def load_topics(con, domain=None, include_samples=None, max_age_days=config.TOPIC_MAX_AGE_DAYS):
    """Topics + observation stats needed for ranking.

    Only topics seen within `max_age_days` are returned (None = no limit). SAMPLE seed topics are left out
    unless `include_samples` (default: config.INCLUDE_SAMPLE_DATA). Nothing is deleted.
    """
    if include_samples is None:
        include_samples = config.INCLUDE_SAMPLE_DATA
    q = """SELECT t.*, COUNT(o.observation_id) AS n_obs,
                  COUNT(DISTINCT substr(o.collected_at,1,10)) AS n_days,
                  (SELECT source_reported_volume FROM topic_observations o2
                   WHERE o2.topic_id=t.topic_id ORDER BY collected_at DESC LIMIT 1) AS last_volume
           FROM topics t LEFT JOIN topic_observations o ON o.topic_id=t.topic_id"""
    where, args = [], []
    if domain and domain != "Any":
        where.append("t.domain=?")
        args.append(domain)
    if not include_samples:
        where.append("t.source != 'sample_seed'")
    if max_age_days is not None:
        where.append("t.last_seen_at >= ?")
        args.append(iso(now_utc() - timedelta(days=max_age_days)))
    if where:
        q += " WHERE " + " AND ".join(where)
    q += " GROUP BY t.topic_id"
    return [dict(r) for r in con.execute(q, args).fetchall()]


def _current_videos(con, domain=None):
    """Reference videos still inside YouTube's retention window, newest first."""
    q = "SELECT * FROM reference_videos WHERE collected_at >= ?"
    args = [iso(now_utc() - timedelta(days=config.YT_RETENTION_DAYS))]
    if domain and domain != "Any":
        q += " AND domain=?"
        args.append(domain)
    q += " ORDER BY published_at DESC"
    return [dict(r) for r in con.execute(q, args).fetchall()]


def load_video_topics(con, domain=None, max_age_days=config.TOPIC_MAX_AGE_DAYS):
    """Popular-chart videos shaped like topics so they can be scored; age is counted from publish date.

    Followed-channel uploads and search results are left out: one upload alone is not a trend.
    """
    cutoff = None if max_age_days is None else now_utc() - timedelta(days=max_age_days)
    out = []
    for v in _current_videos(con, domain):
        if v["category_id"] in ("channel", "search") or not v["title"] or not v["published_at"]:
            continue
        published = parse_iso(v["published_at"].replace("Z", "+00:00"))
        if cutoff and published < cutoff:
            continue
        out.append({
            "topic_text": v["title"], "domain": v["domain"], "source": "youtube",
            "source_url": v["source_url"], "channel_id": v["channel_id"],
            "first_seen_at": iso(published), "last_seen_at": iso(published),
        })
    return out


def load_video_evidence(con, domain=None):
    """Every current video with its latest counts, view history, channel size and where it was found."""
    history, sources = {}, {}
    for r in con.execute("SELECT * FROM video_stats ORDER BY collected_at"):
        history.setdefault(r["video_id"], []).append(dict(r))
    for r in con.execute("SELECT * FROM video_sources"):
        sources.setdefault(r["video_id"], {})[r["source"]] = (r["first_seen_at"], r["last_seen_at"])
    channels = {r["channel_id"]: dict(r) for r in con.execute("SELECT * FROM channels")}
    out = []
    for v in _current_videos(con, domain):
        if not v["title"] or not v["published_at"]:
            continue
        channel, stats = channels.get(v["channel_id"], {}), history.get(v["video_id"], [])
        out.append({**v, "published": parse_iso(v["published_at"].replace("Z", "+00:00")), "history": stats,
                    "views": stats[-1]["views"] if stats else None, "subscribers": channel.get("subscribers"),
                    "country": channel.get("country"), "sources": sources.get(v["video_id"], {})})
    return out


def _title_words(text: str) -> set[str]:
    words = set(re.findall(r"[a-z0-9]+", text.lower()))
    return {"6" if w == "vi" else "5" if w == "v" else w for w in words}


def load_reference_videos(con, domain=None, limit=5, query=""):
    """Newest reference videos, with titles sharing words with `query` listed first (display order only)."""
    rows = _current_videos(con, domain)
    wanted = _title_words(query)
    rows.sort(key=lambda r: len(wanted & _title_words(r["title"] or "")), reverse=True)
    return rows[:limit]
