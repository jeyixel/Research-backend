"""YouTube Data API v3 collector: popular charts, broad Sinhala searches and followed channels.

Every video is stored with its views, likes, comments, length and its channel's subscriber count, and view counts
are read again on each run so growth can be measured.

POLICY NOTE: scores and topic counts made from this data are derived metrics (Developer Policies III.E.4.h), which
need YouTube's approval; apply for it, or set SCORE_YOUTUBE=false. Everything is purged after YT_RETENTION_DAYS.
Quota: 100 searches a day; every other call here costs 1 of 10,000 daily units.
"""
import csv
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import requests

import config
from database import db
from processing.classify import decide_video

BASE = "https://www.googleapis.com/youtube/v3/"
API = BASE + "videos"
CATEGORY_API = BASE + "videoCategories"
CHANNEL_API = BASE + "channels"
PLAYLIST_API = BASE + "playlistItems"
SEARCH_API = BASE + "search"
# YouTube has no 'Cooking' category: take Howto & Style (26) and keep only cooking-looking titles.
CATEGORIES = {"20": "Gaming", "27": "Education", "26": "Cooking"}
MAX_RESULTS = 50
CHANNEL_UPLOADS = 50                 # same cost as 10, and shows what is usual for the channel
VIDEO_PARTS = "snippet,statistics,contentDetails"
PARALLEL = 6                         # requests at once


def _get(url: str, params: dict) -> dict:
    response = requests.get(url, params={**params, "key": config.YOUTUBE_API_KEY}, timeout=20)
    response.raise_for_status()
    return response.json()


def _get_items(url: str, params: dict) -> list:
    return _get(url, params).get("items", [])


def _status(error: requests.RequestException):
    return error.response.status_code if error.response is not None else None


def _detail(error: requests.RequestException) -> str:
    # Never print the error itself: its URL contains the API key.
    status = _status(error)
    return f"HTTP {status}" if status is not None else type(error).__name__


def _by_id(url: str, part: str, ids) -> tuple[list, bool]:
    """Look IDs up 50 at a time. Returns the items found and whether every batch succeeded."""
    ids = sorted(set(ids))

    def batch(chunk):
        try:
            return _get_items(url, {"part": part, "id": ",".join(chunk), "maxResults": 50})
        except requests.RequestException as e:
            print(f"[youtube] details for {len(chunk)} {url.rsplit('/', 1)[-1]} failed: {_detail(e)}")
            return None

    with ThreadPoolExecutor(PARALLEL) as pool:
        results = list(pool.map(batch, [ids[i:i + 50] for i in range(0, len(ids), 50)]))
    return [item for r in results if r for item in r], None not in results


def _chart(region: str, cat_id: str | None, max_results: int) -> list:
    """All pages of a popular chart. A failure on the first page raises; later pages keep what we have."""
    params = {"part": VIDEO_PARTS, "chart": "mostPopular", "regionCode": region, "maxResults": max_results}
    if cat_id:
        params["videoCategoryId"] = cat_id
    items = []
    for page in range(config.CHART_MAX_PAGES):
        try:
            data = _get(API, params)
        except requests.RequestException as e:
            if page == 0:
                raise
            print(f"[youtube] chart page {page + 1} failed: {_detail(e)}")
            break
        items += data.get("items", [])
        if not data.get("nextPageToken"):
            break
        params["pageToken"] = data["nextPageToken"]
    return items


def _channel_rows() -> list[dict]:
    if not config.MANUAL_CSV.exists():
        return []
    with open(config.MANUAL_CSV, newline="", encoding="utf-8-sig") as f:
        return [row for row in csv.DictReader(f) if (row.get("channel_url") or "").strip()]


def _channel_lookup(url: str):
    """channels.list filter for a /channel/UC... or /@handle link, else None."""
    if m := re.search(r"/channel/(UC[\w-]+)", url):
        return {"id": m.group(1)}
    if m := re.search(r"@([^/?#\s]+)", url):
        return {"forHandle": m.group(1)}
    return None


class _Run:
    """Saves videos for one collection run and remembers what was kept, dropped and why."""

    def __init__(self, con):
        self.con, self.at = con, db.iso(db.now_utc())
        self.seen, self.log = set(), []
        self.fetched = self.accepted = self.filtered = self.stored = 0
        self.inserted = self.refreshed = self.skipped_duplicates = 0

    def note(self, where, item, domain, reason):
        sn = item.get("snippet", {})
        self.log.append({"where": where, "domain": domain, "reason": reason, "title": sn.get("title", ""),
                         "channel": sn.get("channelTitle", ""), "label": sn.get("categoryId"), "id": item.get("id")})

    def add(self, item, found_in, source, where, searched=None, domain=None) -> bool:
        self.fetched += 1
        if not item.get("id"):
            return False
        sn = item.get("snippet", {})
        if domain:
            reason = "followed channel"
        else:
            domain, reason = decide_video(sn.get("title", ""), sn.get("categoryId"), found_in, searched, sn.get("channelTitle", ""))
        self.note(where, item, domain, reason)
        if not domain:
            self.filtered += 1
            return False
        self.accepted += 1
        if item["id"] in self.seen:
            # Keep the first domain (the category charts run first), but remember the extra place it was found.
            self.con.execute("INSERT OR IGNORE INTO video_sources VALUES (?,?,?,?)", (item["id"], source, self.at, self.at))
            self.con.execute("UPDATE video_sources SET last_seen_at=? WHERE video_id=? AND source=?",
                             (self.at, item["id"], source))
            self.skipped_duplicates += 1
            return True
        new = db.save_video(self.con, item, domain, found_in, source, self.at)
        self.seen.add(item["id"])
        self.stored += 1
        self.inserted += new
        self.refreshed += not new
        return True


def collect_charts(run: _Run, region: str, max_results: int) -> None:
    available = None
    try:
        items = _get_items(CATEGORY_API, {"part": "snippet", "regionCode": region})
        available = {str(i["id"]) for i in items if i.get("snippet", {}).get("assignable", True)}
    except requests.RequestException as e:
        # Continue probing configured charts if the region lookup itself fails.
        print(f"[youtube] category availability lookup failed: {_detail(e)}; trying configured charts")
    for cat_id, domain in CATEGORIES.items():
        if available is not None and cat_id not in available:
            print(f"[youtube] category {cat_id} ({domain}) unavailable in region {region}")
            continue
        try:
            items = _chart(region, cat_id, max_results)
        except requests.RequestException as e:
            known = " (YouTube has no Education chart here; search covers it)" if (cat_id, _status(e)) == ("27", 404) else ""
            print(f"[youtube] {domain} chart failed: {_detail(e)}{known}")
            continue
        for item in items:
            run.add(item, cat_id, "chart", f"{domain} chart")
    try:
        for item in _chart(region, None, max_results):
            run.add(item, "overall", "chart", "overall chart")
    except requests.RequestException as e:
        print(f"[youtube] overall popular chart failed: {_detail(e)}")


def collect_searches(run: _Run, region: str) -> int:
    """Most-viewed results of each broad search for this week, plus any earlier comparison week not covered yet."""
    now, searches = db.now_utc(), 0
    for domain, queries in config.SEARCH_QUERIES.items():
        for query in queries:
            done = [(db.parse_iso(r["week_end"]), db.parse_iso(r["searched_at"])) for r in
                    run.con.execute("SELECT week_end, searched_at FROM search_runs WHERE query=?", (query,))]
            for week in range(config.SEARCH_WEEKS):
                end = now - timedelta(days=7 * week)
                if week == 0:
                    covered = any(now - at < timedelta(hours=config.SEARCH_REPEAT_HOURS) and now - e < timedelta(days=1)
                                  for e, at in done)
                else:
                    covered = any(abs(e - end) <= timedelta(days=3.5) for e, _ in done)
                if covered:
                    continue
                window = {"publishedAfter": (end - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                          "publishedBefore": end.strftime("%Y-%m-%dT%H:%M:%SZ")}
                searches += 1
                try:
                    found = _get_items(SEARCH_API, {"part": "id", "type": "video", "regionCode": region, "q": query,
                                                    "order": "viewCount", "maxResults": MAX_RESULTS, **window})
                except requests.RequestException as e:
                    print(f"[youtube] search '{query}' failed: {_detail(e)}")
                    if _status(e) in (403, 429):         # quota used up: the rest would fail too
                        return searches
                    continue
                items, complete = _by_id(API, VIDEO_PARTS, [i["id"]["videoId"] for i in found if i.get("id", {}).get("videoId")])
                for item in items:
                    run.add(item, "search", "search", f"search '{query}'", searched=domain)
                if complete:
                    run.con.execute("INSERT OR IGNORE INTO search_runs VALUES (?,?,?)", (query, db.iso(end), db.iso(now)))
                run.con.commit()
    return searches


def _channel_uploads(row: dict) -> tuple[dict, list] | None:
    """(channel, upload video IDs) for one followed channel, or None after printing what went wrong."""
    url = row["channel_url"].strip()
    name = (row.get("channel_name") or "").strip() or url
    lookup = _channel_lookup(url)
    if not lookup:
        print(f"[youtube] channel '{name}': use a youtube.com/@handle or /channel/UC... link")
        return None
    try:
        found = _get_items(CHANNEL_API, {"part": "snippet,statistics,contentDetails", **lookup})
        if not found:
            print(f"[youtube] channel '{name}' not found")
            return None
        uploads = _get_items(PLAYLIST_API, {
            "part": "contentDetails", "maxResults": CHANNEL_UPLOADS,
            "playlistId": found[0]["contentDetails"]["relatedPlaylists"]["uploads"]})
    except requests.RequestException as e:
        print(f"[youtube] channel '{name}' failed: {_detail(e)}")
        return None
    return found[0], [u["contentDetails"]["videoId"] for u in uploads]


def collect_channels(run: _Run) -> int:
    """Store the latest uploads of channels listed in manual_topics.csv."""
    rows = _channel_rows()
    if not rows:
        return 0
    with ThreadPoolExecutor(PARALLEL) as pool:
        results = list(pool.map(_channel_uploads, rows))
    owner = {}
    for row, result in zip(rows, results):
        if result:
            db.save_channel(run.con, result[0], run.at)
            owner.update(dict.fromkeys(result[1], row))
    items, _ = _by_id(API, VIDEO_PARTS, owner)
    stored = 0
    for item in items:
        row = owner[item["id"]]
        name = (row.get("channel_name") or "").strip() or row["channel_url"].strip()
        stored += run.add(item, "channel", "channel", f"channel {name}", domain=(row.get("domain") or "").strip() or None)
    run.con.commit()
    print(f"[youtube] followed channels: {sum(map(bool, results))} of {len(rows)} read, {stored} recent videos")
    return stored


def refresh_stored(run: _Run) -> int:
    """Read views again for stored videos not seen in this run, and re-check their category. Returns rows dropped."""
    rows = {r["video_id"]: dict(r) for r in run.con.execute("SELECT video_id, category_id, domain FROM reference_videos")
            if r["video_id"] not in run.seen}
    items, _ = _by_id(API, VIDEO_PARTS, rows)
    dropped = []
    for item in items:
        row, sn = rows[item["id"]], item.get("snippet", {})
        domain, reason = row["domain"], "followed channel"
        if row["category_id"] != "channel":
            searched = row["domain"] if row["category_id"] == "search" else None
            domain, reason = decide_video(sn.get("title", ""), sn.get("categoryId"), row["category_id"], searched,
                                          sn.get("channelTitle", ""))
        if domain:
            db.save_video(run.con, item, domain, row["category_id"], None, run.at)
        else:
            run.note("already stored", item, None, reason)
            dropped.append(item["id"])
    db.delete_videos(run.con, dropped)
    return len(dropped)


def refresh_channels(run: _Run) -> int:
    """Subscriber counts for every channel with a stored video."""
    done = {r[0] for r in run.con.execute("SELECT channel_id FROM channels WHERE collected_at=?", (run.at,))}
    ids = {r[0] for r in run.con.execute("SELECT DISTINCT channel_id FROM reference_videos WHERE channel_id IS NOT NULL")}
    items, _ = _by_id(CHANNEL_API, "snippet,statistics", ids - done)
    for item in items:
        db.save_channel(run.con, item, run.at)
    return len(items) + len(done)


def run(region: str = None, max_results: int = MAX_RESULTS) -> dict:
    region = region or config.GEO
    max_results = max(1, min(int(max_results), MAX_RESULTS))
    # Retention applies whether or not we can collect this time.
    with db.connect() as con:
        purged = db.purge_old_reference_videos(con)
    if not config.YOUTUBE_API_KEY:
        print(f"[youtube] YOUTUBE_API_KEY not set -> skipping (purged {purged} old rows)")
        return {"source": "youtube", "fetched": 0, "stored": 0, "error": "no api key"}

    with db.connect() as con:
        r = _Run(con)
        # Each stage is saved as it finishes, so a later failure cannot lose it.
        collect_charts(r, region, max_results)
        con.commit()
        searches = collect_searches(r, region)
        channel_videos = collect_channels(r)
        dropped = refresh_stored(r)
        con.commit()
        channels = refresh_channels(r)
    print(f"[youtube] region={region}: fetched={r.fetched}, accepted={r.accepted}, filtered_out={r.filtered}, "
          f"stored={r.stored} (new={r.inserted}, refreshed={r.refreshed}), found twice={r.skipped_duplicates}, "
          f"searches={searches}, channels with subscriber data={channels}, "
          f"old rows removed: {dropped} wrong category, {purged} expired")
    return {"source": "youtube", "fetched": r.fetched, "stored": r.stored, "accepted": r.accepted,
            "filtered_out": r.filtered, "inserted": r.inserted, "refreshed": r.refreshed,
            "skipped_duplicates": r.skipped_duplicates, "searches": searches, "channel_videos": channel_videos,
            "recheck_dropped": dropped, "filter_log": r.log}


def write_filter_report(log: list[dict], path=None):
    """Every video this run kept or dropped, grouped by where it was found, with the reason."""
    path = path or config.FILTER_REPORT
    groups = {}
    for e in log:
        groups.setdefault(e["where"], ([], []))[0 if e["domain"] else 1].append(e)
    lines = [f"{where}: kept {len(kept)}, dropped {len(dropped)}" for where, (kept, dropped) in groups.items()]
    for where, pair in groups.items():
        for name, entries in zip(("KEPT", "DROPPED"), pair):
            lines.append(f"\n=== {where} - {name} ({len(entries)}) ===")
            lines += [f"{e['domain'] or '-'} | {e['title']} | {e['channel']} | {e['reason']} | "
                      f"https://youtu.be/{e['id']}" for e in entries]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


if __name__ == "__main__":
    run()
