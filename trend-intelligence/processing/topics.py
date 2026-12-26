"""Finds topics by counting how many DIFFERENT channels use the same phrase in their titles.

One video may be random; several channels in the same week suggests a trend. Rise compares the share of channels using
the phrase this week with earlier weeks. Search and followed channels have earlier weeks; the popular chart only shows
today, so chart rise stays unknown until enough days have been collected. All thresholds are uncalibrated heuristics.

    python -m processing.topics          prints the top topics per category with example videos
"""
import re
from datetime import timedelta
from statistics import median

import config
from database import db
from processing.performance import add_performance
from processing.text import clean, looks_local, words

# Different spellings of the same thing, joined with "_" so they count as one word.
ALIASES = [(re.compile(p), r) for p, r in (
    (r"\ba\s?/\s?l\b|උසස් ?පෙළ|උසස්පෙළ|\badvanced level\b", " a_l "),
    (r"\bo\s?/\s?l\b|සාමාන්ය ?පෙළ|\bordinary level\b", " o_l "),
    (r"\bgta\s?(?:6|vi)\b|\bgtavi\b", " gta_6 "), (r"\bgta\s?(?:5|v)\b|\bgtav\b", " gta_5 "),
    (r"\bfree ?fire\b|ෆ්රී ?ෆයර්", " free_fire "),
    (r"\b(?:christmas|xmas|x mas)|නත්තල්?", " christmas "),
    (r"ප්රතිඵල|ප්රථිඵල|\bresults?\b", " results "), (r"\bsheru ?bhai\b", " sheru_bhai "),
    (r"කේක්|\bcakes?\b", " cake "), (r"බිරියානි|\bbiri?yani\b", " biryani "),
    (r"[ෆප]ාතිමා|\bfath?ima\b", " fatima "), (r"(?<!\S)බත්(?!\S)", " rice "), (r"(?<!\S)බස්(?!\S)", " bus "),
    (r"පුඩි(?:ං|න්|ම)\S*|\bpuddings?\b", " pudding "), (r"චිකන්|කුකුල් මස්", " chicken "), (r"කොත්තු|\bkott?h?u\b", " kottu "),
    (r"රෝල්ස්?|\brolls?\b", " rolls "), (r"නූ?ඩ්ලස්|නූඩ්ල්ස්|\bnoodles?\b", " noodles "), (r"බිත්තර\S*|\beggs?\b", " egg "),
    (r"මාළු|\bfish\b", " fish "), (r"චොක්?ල[ටේ]\S*|\bchocolates?\b", " chocolate "), (r"(?<!\S)ආප්ප(?!\S)|\bhoppers?\b", " hoppers "),
    (r"කැවුම්?|\bkaww?um\b", " kawum "), (r"කොකිස්|\bkokis\b", " kokis "), (r"සම්බෝල\S*|\bsambola?\b", " sambol "),
    (r"\bmanagement services?\b", " කළමනාකරණ සේවා "), (r"නිලධාර[ිී]", " නිලධාරී "), (r"කළමණාකරණ|කළමනාකාර(?!ණ)", " කළමනාකරණ "),
)]
NAMES = {"a_l": "A/L", "o_l": "O/L", "gta_6": "GTA 6", "gta_5": "GTA 5", "free_fire": "Free Fire", "sheru_bhai": "Sheru Bhai", "t20i": "T20I"}

_ALIASED = {r.strip() for _, r in ALIASES}

# Words that say nothing about the subject: grammar, promotion, and the words we searched for.
FILLER = set(words("""
the a an of for to in on at by with and or vs is are be my your our you me we i it its this that these how what when why who
new best full part ep episode day no one first last all every more most only just from as up out so do can will get got make making
made vlog live stream streaming video videos short shorts viral trending fyp foryou foryoupage youtube ytshorts youtubeshorts
subscribe like share channel please support comment reels tiktok explore viralvideo viralshorts shortsfeed shortvideo trend
sinhala sinhalen srilanka srilankan sri lanka lankan lk ceylon tamil hindi english official today
game games gaming gamer gameplay play playing player gamingvideos shortsvideo ගේම් ගේම ගෙම්
recipe recipes easy easyrecipe cooking cook food foodie foodshorts delicious tasty yummy homemade kitchen srilankanfood foodlover
resipi රෙසිපි රෙසිපිය රෙසපි කෑම කුස්සිය රසම රස රසට රසවත් ලේසිම ලේසි ලේසියෙන් පහසුවෙන් සුපිරි සුපිරිම හදන හදමු හදලා හදන්නේ හදන්න හැදුවා විදිහට විදිහ විදියට
lesson lessons learn education class online teacher sir school study exam exams grade unit syllabus paper පාඩම පාඩම් විභාග විභාගය විභාගයට විභාගයේ ශ්රේණිය කොටස වන පන්තිය
එක එකක් එකේ එකට එකෙන් එකයි එකත් එකම මම මට මගේ අපි අපේ ඔයා ඔයාට ඔයාගේ ඔයාලා ඔබ ඔබේ මේ මේක මෙහෙම මෙච්චර ඒ ඒක ඒකේ අද දැන් හා සහ ගැන වගේ නම් විතරක් තව හැම
කරන කරන්න කරමු කරලා කරා කරපු කළ කිරීම කියලා කියන්නේ කියන ගන්න ගත්ත ගත්තා ගහන්න යන්න යන ගිය ගියා ආව එන්න වෙන වෙන්න වෙලා වුනා උනා තියෙන තියෙනවා නැති නැතුව
එපා පුළුවන් පුලුවන් බලන්න බලන්නකෝ දෙන්න දාලා ඕන කොහොමද මොකද මොකක්ද ඇයි දෙකක් දෙක අලුත් අලුත්ම හොඳම ලංකාවේ ලංකාව ලංකා ශ්රී සිංහල සිංහලෙන් සිංහලෙන පළමු විශේෂ මිනිත්තු
එක්ක හදපු දාපු ගහපු කන්න බොන්න ගෙදර දවස් දවසේ වැඩ ජාති ලැබෙන දෙන සඳහා සම්පූර්ණ නිවැරදි නොමිලේ ඔක්කොම පට්ට ආතල් spoken crispy soft creamy sweet
mod mods mobile android simple perfect idea ideas style time home family watch party world super big real vs2 season funny comedy car match gun score commentary watch along prank vlog dayvlog minivlog මෙන්න හැටි ගැනීමේ song songs සිංදු සින්දු සේවා සේවය service services special මේසයට ගෙදරදීම ප්රශ්න තරග
""")) | {"2025", "2026", "2027"}


_SINHALA = re.compile(r"[\u0D80-\u0DFF]|sinhala", re.I)
_ORDINAL = re.compile(r"\d+(?:st|nd|rd|th|k|m)")


def title_words(title: str) -> list[str]:
    text = clean(title)
    for pattern, replacement in ALIASES:
        text = pattern.sub(replacement, text)
    return words(text)


def common_words(videos: list[dict], now=None) -> set[str]:
    """Words that several channels in at least two categories used in EARLIER weeks: everyday words, not subjects.

    This week is left out on purpose, so something new that spreads across categories is not mistaken for filler.
    """
    cutoff, used = (now or db.now_utc()) - timedelta(days=7), {}
    for v in videos:
        if v["published"] <= cutoff:
            for w in set(title_words(v["title"])):
                used.setdefault(w, {}).setdefault(v["domain"], set()).add(v["channel_id"])
    return {w for w, domains in used.items() if w not in _ALIASED and sum(len(c) >= 3 for c in domains.values()) >= 2}


def phrases(title: str, filler: set[str] = FILLER) -> set[str]:
    """One to three neighbouring words that do not start or end with filler."""
    ws, out = title_words(title), set()
    for n in (1, 2, 3):
        for i in range(len(ws) - n + 1):
            part = ws[i:i + n]
            if any(w in filler or _ORDINAL.fullmatch(w) for w in (part[0], part[-1])) or all(w.isdigit() for w in part):
                continue
            if n == 1 and len(part[0]) < 3:
                continue
            out.add(" ".join(part))
    return out


def display_name(phrase: str) -> str:
    name = " ".join(NAMES.get(w, w) for w in phrase.split())
    return re.sub("\u0DCA(?=[\u0DBA\u0DBB])", "\u0DCA\u200D", name)      # joined Sinhala letters, removed for counting


def _is_local(v: dict) -> bool:
    if v["country"] in (None, "LK"):
        return v["country"] == "LK" or looks_local(v["title"], v["channel_title"])
    return bool(_SINHALA.search(f"{v['title']} {v['channel_title']}"))      # Sri Lankans abroad, not foreign "vs Sri Lanka" videos


def _on_chart(v: dict, start, end) -> bool:
    seen = v["sources"].get("chart")
    return bool(seen) and db.parse_iso(seen[0]) <= end and db.parse_iso(seen[1]) > start


def _growth(now_n: int, now_total: int, before: list[tuple[int, int]]) -> float | None:
    """Share of channels this week / average earlier share. Smoothed by one channel so tiny counts cannot explode."""
    before = [(n, total) for n, total in before if total]
    if now_n < 2 or not now_total or not before:
        return None
    earlier = sum((n + 1) / (total + 1) for n, total in before) / len(before)
    return ((now_n + 1) / (now_total + 1)) / earlier


def _status(growth: float | None, performance: float | None, views: int) -> str:
    if growth is None:
        return "popular now, growth not known yet"
    if growth >= 1.5:
        viral = performance is not None and performance >= 1.5 and views >= config.TOPIC_VIRAL_VIEWS
        return "going viral" if viral else "rising"
    return "cooling" if growth < 0.67 else "steady"


def find_topics(videos: list[dict], now=None, k: int = 10, min_channels: int | None = None,
                filler: set[str] = frozenset()) -> list[dict]:
    """Top topics for one category. `videos` comes from db.load_video_evidence."""
    now, filler = now or db.now_utc(), FILLER | filler
    min_channels = min_channels or config.TOPIC_MIN_CHANNELS
    if not videos:
        return []
    add_performance(videos, db.parse_iso)
    week = timedelta(days=7)
    windows = [(now - week * (i + 1), now - week * i) for i in range(config.SEARCH_WEEKS)]
    # Uploads of the week from search and followed channels: comparable between weeks. Local channels only, since a
    # foreign video in search results says nothing about Sri Lanka; on the Sri Lankan chart it does.
    upload = [{}, *({} for _ in windows[1:])]
    upload_channels = [set() for _ in windows]
    chart, chart_channels = [{} for _ in windows], [set() for _ in windows]
    by_phrase, chart_start = {}, None
    for v in videos:
        found = phrases(v["title"], filler)
        v["local"] = _is_local(v)
        seen = v["sources"].get("chart")
        if seen:
            chart_start = min(filter(None, (chart_start, db.parse_iso(seen[0]))))
        for i, (start, end) in enumerate(windows):
            on_chart = _on_chart(v, start, end)
            uploaded = v["local"] and start < v["published"] <= end and ("search" in v["sources"] or "channel" in v["sources"])
            for active, table, channels in ((on_chart, chart, chart_channels), (uploaded, upload, upload_channels)):
                if active:
                    channels[i].add(v["channel_id"])
                    for p in found:
                        table[i].setdefault(p, set()).add(v["channel_id"])
            if i == 0 and (on_chart or uploaded):
                for p in found:
                    by_phrase.setdefault(p, []).append(v)

    rows = []
    for phrase, vs in by_phrase.items():
        channels = {v["channel_id"] for v in vs}
        if len(channels) < min_channels:
            continue
        local = {v["channel_id"] for v in vs if v["local"]}
        growth = _growth(len(upload[0].get(phrase, ())), len(upload_channels[0]),
                         [(len(upload[i].get(phrase, ())), len(upload_channels[i])) for i in range(1, len(windows))])
        n_chart = len(chart[0].get(phrase, ()))
        if n_chart > len(upload[0].get(phrase, ())):         # mostly a chart topic
            if chart_start is not None and chart_start <= now - 2 * week:
                growth = _growth(n_chart, len(chart_channels[0]), [(len(chart[1].get(phrase, ())), len(chart_channels[1]))])
            elif len(upload[0].get(phrase, ())) < min_channels:      # too few uploads to stand in for the chart
                growth = None
        ratings = {}
        for v in vs:
            if v["performance"] is not None:
                ratings.setdefault(v["channel_id"], []).append(v["performance"])
        rated = [median(r) for r in ratings.values()]        # one value per channel
        performance = median(rated) if len(rated) >= 3 else None
        strength = (len(local) + 0.5 * (len(channels) - len(local))) * min(max(growth or 1.0, 0.4), 3.0) \
            * min(max(performance or 1.0, 0.7), 1.5)
        views = sum(v["views"] or 0 for v in vs)
        best = sorted(vs, key=lambda v: v["views"] or 0, reverse=True)
        rows.append({
            "phrase": phrase, "topic_text": display_name(phrase), "domain": best[0]["domain"],
            "n_channels": len(channels), "n_local": len(local), "n_videos": len(vs), "channels": channels,
            "n_uploads": len(upload[0].get(phrase, ())),     # like "earlier", without the chart, so they can be compared
            "earlier": [len(upload[i].get(phrase, ())) for i in range(1, len(windows))],
            "growth": growth, "performance": performance, "status": _status(growth, performance, views), "strength": strength,
            "views": views, "sources": sorted({s for v in vs for s in v["sources"]}),
            "last_published": max(v["published"] for v in vs), "videos": best,
        })
    # Ties go to the longer, then the more specific phrase, so every run gives the same list.
    rows.sort(key=lambda r: (-r["strength"], -len(r["phrase"].split()), r["phrase"] in NAMES, r["phrase"]))
    rows = _merge(rows)
    for r in rows:
        r["full_phrase"] = _fuller_name(r, filler)
        r["topic_text"] = display_name(r["full_phrase"]) + _context(r)
    rows.sort(key=lambda r: (_ORDER.index(r["status"]), -r["strength"], r["phrase"]))
    return rows[:k]


# Steady subjects (rice, exams) are always popular, so they are listed after what is new.
_ORDER = ["going viral", "rising", "popular now, growth not known yet", "steady", "cooling"]


def _fuller_name(row: dict, filler: set[str]) -> str:
    """The longest phrase containing the topic that at least half of its channels (and three of them) use."""
    used = {}
    for v in row["videos"]:
        for p in phrases(v["title"], filler):
            if f" {row['phrase']} " in f" {p} ":
                used.setdefault(p, set()).add(v["channel_id"])
    good = [p for p, c in used.items() if len(c) >= max(3, len(row["channels"]) / 2)]
    return max(good, key=lambda p: (len(p.split()), len(used[p]), p), default=row["phrase"])


def _context(row: dict) -> str:
    """" (Free Fire)" for a topic like "evo", when most of its channels also name that bigger subject."""
    used = {}
    for v in row["videos"]:
        for w in set(title_words(v["title"])) & set(NAMES) - set(row["phrase"].split()):
            used.setdefault(w, set()).add(v["channel_id"])
    best = max(used, key=lambda w: (len(used[w]), w), default=None)
    return f" ({NAMES[best]})" if best and len(used[best]) >= 0.6 * len(row["channels"]) else ""


def _merge(rows: list[dict]) -> list[dict]:
    """Join phrases that describe mostly the same videos, keeping the strongest.

    A smaller subject inside a bigger one ("evo bizon" in "Free Fire") shares few of its videos, so it stays separate.
    """
    kept = []
    for r in rows:
        ids = {v["video_id"] for v in r["videos"]}
        for other in kept:
            theirs = {v["video_id"] for v in other["videos"]}
            shared, small, large = len(ids & theirs), *sorted((len(ids), len(theirs)))
            if shared / len(ids | theirs) >= 0.5 or (shared >= 0.7 * small and small >= 0.4 * large):
                break
        else:
            kept.append(r)
    return kept


def _strength(t: dict) -> float:
    """0-1 trend strength: local channels, growth and views for channel size. Unknown parts count as middling."""
    channels = min((t["n_local"] + 0.5 * (t["n_channels"] - t["n_local"])) / 10, 1.0)
    growth = 0.5 if t["growth"] is None else min(max((t["growth"] - 0.5) / 1.5, 0.0), 1.0)
    views = 0.5 if t["performance"] is None else min(t["performance"] / 2, 1.0)
    return 0.4 * channels + 0.4 * growth + 0.2 * views


def describe_channels(t: dict) -> str:
    """Channel counts in words, comparing weeks only where they were measured the same way."""
    before = " and ".join(map(str, t["earlier"]))
    if t["n_uploads"] == t["n_channels"]:
        return f"{t['n_channels']} channels this week, {before} in the weeks before"
    return (f"{t['n_channels']} channels this week. Without the popular chart, which has no earlier weeks yet: "
            f"{t['n_uploads']} this week, {before} before")


def report_topic(t: dict) -> dict:
    """The parts of a topic a report needs, without its full video list."""
    top = t["videos"][0]
    return {**{k: t[k] for k in ("phrase", "full_phrase", "topic_text", "domain", "status", "n_channels", "n_local", "n_videos", "n_uploads", "earlier",
                                 "growth", "performance", "views", "sources")},
            "source": "youtube_topic", "source_url": top["source_url"], "trend_strength": _strength(t),
            "first_seen_at": db.iso(min(v["published"] for v in t["videos"])), "last_seen_at": db.iso(t["last_published"]),
            "examples": [{"title": v["title"], "channel": v["channel_title"], "url": v["source_url"], "views": v["views"],
                          "subscribers": v["subscribers"], "performance": v["performance"]} for v in t["videos"][:5]]}


def load_trending(con, domain: str, k: int = 10, now=None) -> list[dict]:
    """Counting topics from YouTube data is a derived metric, so SCORE_YOUTUBE=false switches it off."""
    if not config.SCORE_YOUTUBE:
        return []
    videos = db.load_video_evidence(con)
    return find_topics([v for v in videos if v["domain"] == domain], now, k, filler=common_words(videos, now))


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    with db.connect() as con:
        for domain in config.DOMAINS:
            print(f"\n===== {domain} =====")
            for n, t in enumerate(load_trending(con, domain), 1):
                growth = "?" if t["growth"] is None else f"{t['growth']:.1f}x"
                perf = "?" if t["performance"] is None else f"{t['performance']:.1f}x"
                print(f"{n:2}. {t['topic_text']}  [{t['status']}]  channels {t['n_channels']} ({t['n_local']} local), earlier weeks "
                      f"{t['earlier']}, growth {growth}, performance {perf}, views {t['views']:,}, from {'+'.join(t['sources'])}")
                for v in t["videos"][:3]:
                    print(f"      {v['title'][:80]} | {v['channel_title']} | {v['views'] or 0:,} views, {v['subscribers'] or 0:,} subs")
