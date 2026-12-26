"""How well a video is doing for a channel of its size (heuristic, uncalibrated).

`performance` = views / usual views, where usual is the median at a similar age for:
  1. the channel's own other videos, when enough are stored (followed channels);
  2. otherwise other channels of similar size in the same category. Those were found through charts and "most viewed"
     searches, so they are already good performers and 1.0 means "normal for a popular video", not for any video.
Short and long videos are never compared with each other.
"""
from statistics import median

SHORT_SECONDS = 180                  # YouTube Shorts are at most 3 minutes; the API has no Shorts flag
MIN_OWN, MIN_PEERS = 5, 8
SIZE_LIMITS = (10_000, 100_000, 1_000_000)


def size_tier(subscribers: int | None) -> int | None:
    return None if subscribers is None else sum(subscribers >= limit for limit in SIZE_LIMITS)


def _age_days(video: dict, at) -> float:
    return max((at - video["published"]).total_seconds() / 86400, 0.25)


def _views_at_age(video: dict, age: float, parse) -> int | None:
    """The stored view count taken when `video` was closest to `age` days old, if within half to double that age."""
    best = None
    for s in video["history"]:
        then = _age_days(video, parse(s["collected_at"]))
        if s["views"] is not None and age / 2 <= then <= age * 2:
            distance = abs(then - age)
            if best is None or distance < best[0]:
                best = (distance, s["views"])
    return best[1] if best else None


def add_performance(videos: list[dict], parse) -> None:
    """Adds `performance`, `performance_basis` and `views_per_subscriber` to each video (None = cannot tell)."""
    by_channel, by_peer = {}, {}
    for v in videos:
        v["is_short"] = None if v["duration_s"] is None else v["duration_s"] <= SHORT_SECONDS
        by_channel.setdefault((v["channel_id"], v["is_short"]), []).append(v)
        by_peer.setdefault((v["domain"], v["is_short"], size_tier(v["subscribers"])), []).append(v)
    for v in videos:
        v["performance"] = v["performance_basis"] = None
        v["views_per_subscriber"] = v["views"] / v["subscribers"] if v["views"] is not None and v["subscribers"] else None
        if v["views"] is None or v["is_short"] is None:
            continue
        age = _age_days(v, parse(v["history"][-1]["collected_at"]))
        own = [n for o in by_channel[(v["channel_id"], v["is_short"])]
               if o is not v and (n := _views_at_age(o, age, parse)) is not None]
        usual, basis = (median(own), "own channel") if len(own) >= MIN_OWN else (None, None)
        tier = size_tier(v["subscribers"])
        if usual is None and tier is not None:
            peers = {}
            for o in by_peer[(v["domain"], v["is_short"], tier)]:
                if o["channel_id"] != v["channel_id"] and (n := _views_at_age(o, age, parse)) is not None:
                    peers.setdefault(o["channel_id"], []).append(n)
            if len(peers) >= MIN_PEERS:              # one value per channel, so a busy channel counts once
                usual, basis = median(median(n) for n in peers.values()), "similar-sized channels"
        if usual:
            v["performance"], v["performance_basis"] = v["views"] / usual, basis
