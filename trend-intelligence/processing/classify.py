"""Rule-based domain tagging (Gaming / Education / Cooking / Other).
Starter keyword lists -- extend with the team's own Sri Lankan vocabulary.
Short English keywords must match a whole word (so 'price' is not 'rice'); long ones may sit inside
hashtags like #easyrecipe. Sinhala terms match anywhere because they take suffixes. Broad words (WEAK) only
count when a second keyword agrees, so "just food" or "match results" alone decides nothing.
TODO: an embedding-prototype classifier for topics the keywords miss."""
import re

from processing.text import clean

KEYWORDS = {
    "Gaming": ["minecraft", "roblox", "free fire", "pubg", "bgmi", "gta", "fortnite", "valorant", "call of duty",
               "cod mobile", "mobile legends", "fifa", "ea fc", "ps5", "xbox", "steam", "esports", "gameplay",
               "walkthrough", "speedrun", "survival", "hardcore", "game", "gaming", "gamer", "twitch", "pokemon",
               "elden ring", "among us", "clash of clans", "league of legends", "dota"],
    "Education": ["o/l", "a/l", "al exam", "past paper", "scholarship", "grade 5", "grade 11", "exam",
                  "syllabus", "tutorial", "lesson", "learn", "course", "university", "sliit", "ict", "maths",
                  "science", "english", "study", "tuition", "ielts", "python", "coding", "programming",
                  "ai tools", "chatgpt", "results", "z-score", "z score", "degree", "free certificate"],
    "Cooking": ["recipe", "cooking", "cook", "kottu", "hoppers", "string hoppers", "pol sambol", "lamprais", "curry",
                "rice", "watalappan", "kiribath", "biryani", "cake", "baking", "street food", "dessert",
                "sambol", "dhal", "parippu", "fish curry", "ambul thiyal", "kokis", "pasta", "chicken", "food",
                "kitchen", "airfryer", "air fryer", "vegan", "breakfast", "dinner", "gravy", "toffee", "pudding", "cooks",
                "samosa", "noodles", "dodol", "achcharu", "lankan food", "lankanfood"],
}


LOCAL_KEYWORDS = {
    "Gaming": ["freefire", "blox fruits", "ගේම්", "ගේමින්"],
    "Education": ["විභාග", "පාඩම්", "ශිෂ්‍යත්ව", "අධ්‍යාපන", "ගණිතය", "විද්‍යාව", "ඉගෙන", "උසස් පෙළ",
                  "සාමාන්‍ය පෙළ", "ශ්‍රේණිය", "ශේණිය", "වන පාඩම", "paadam", "vibhagaya"],
    "Cooking": ["වට්ටෝරු", "උයන", "ඉවුම්", "කෑම", "කොත්තු", "ආප්ප", "කිරිබත්", "වටලප්පන්", "කේක්",
                "රෙසිපි", "රෙසපි", "ටොෆී", "බිරියානි", "කැවුම්", "කොකිස්", "පුඩිං", "ව්‍යංජන", "සම්බෝල",
                "මැල්ලුම", "රොටී", "රොටි", "කට්ලට්", "වඩේ", "සමෝසා", "බත් එක", "අච්චාරු", "කුස්සිය",
                "kema", "uyana", "wattoru"],
}

WEAK = {"game", "survival", "hardcore", "steam",
        "results", "english", "course", "science", "learn", "degree", "study", "lesson",
        "food", "kitchen", "chicken", "breakfast", "dinner"}
YT_LABELS = {"20": "Gaming", "27": "Education", "26": "Cooking"}      # 26 is Howto & Style


def _pattern(keyword: str) -> str:
    k = re.escape(clean(keyword))
    if not keyword.isascii():
        return k
    if len(keyword) >= 6:
        return k
    return rf"(?<![a-z0-9]){k}(?:s|es)?(?![a-z0-9])"


PATTERNS = {d: [(k, re.compile(_pattern(k))) for k in kws + LOCAL_KEYWORDS[d]] for d, kws in KEYWORDS.items()}


def keyword_hits(text: str) -> dict[str, list[str]]:
    """Matching keywords per domain."""
    t = re.sub(r"\s+", " ", clean(text))
    return {d: [k for k, p in patterns if p.search(t)] for d, patterns in PATTERNS.items()}


def classify(text: str) -> str:
    hits = keyword_hits(text)
    hits = {d: ks for d, ks in hits.items() if len(ks) > 1 or (ks and ks[0] not in WEAK)}
    return max(hits, key=lambda d: len(hits[d])) if hits else "Other"


def decide_video(title: str, yt_category: str | None, found_in: str, searched: str | None = None,
                 channel: str = "") -> tuple[str | None, str]:
    """(domain or None to drop, reason) for a video, from its title keywords and YouTube's category label.

    The label alone is not trusted for Education and Cooking on the charts, because uploaders often pick it loosely.
    For search results one keyword is enough, also in the channel name, because the search itself already points there.
    """
    domain, label = classify(title), YT_LABELS.get(yt_category or "")
    found = ", ".join(k for ks in keyword_hits(title).values() for k in ks) or "none"
    if found_in == "20":                       # YouTube's own Gaming chart
        ok = label == "Gaming" or yt_category is None or keyword_hits(title)["Gaming"]
        return ("Gaming", "Gaming chart") if ok else (None, f"no Gaming label or keyword (keywords: {found})")
    if found_in == "26":                       # Howto & Style is mostly unrelated Shorts
        return ("Cooking", f"keywords: {found}") if domain == "Cooking" else (None, f"not Cooking (keywords: {found})")
    if domain != "Other":
        return domain, f"keywords: {found}"
    if label == "Gaming" or (searched and label == searched):
        return label, "YouTube category label"
    if searched and (near := keyword_hits(f"{title} {channel}")[searched]):
        return searched, f"search, with keywords in title or channel: {', '.join(near)}"
    return None, f"no category matched (keywords: {found})"
