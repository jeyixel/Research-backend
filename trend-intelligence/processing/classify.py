"""Rule-based domain tagging (Gaming / Education / Cooking / Other).
Starter keyword lists -- extend with the team's own Sri Lankan vocabulary.
Short English keywords must match a whole word (so 'price' is not 'rice'); long ones may sit inside
hashtags like #easyrecipe. Sinhala terms match anywhere because they take suffixes.
TODO: an embedding-prototype classifier for topics the keywords miss."""
import re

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
                "kitchen", "airfryer", "air fryer", "vegan", "breakfast", "dinner"],
}


LOCAL_KEYWORDS = {
    "Gaming": ["freefire", "blox fruits", "ගේම්", "ගේමින්"],
    "Education": ["විභාග", "පාඩම්", "ශිෂ්‍යත්ව", "අධ්‍යාපන", "ගණිතය", "විද්‍යාව", "ඉගෙන", "උසස් පෙළ",
                  "සාමාන්‍ය පෙළ", "paadam", "vibhagaya"],
    "Cooking": ["වට්ටෝරු", "උයන", "ඉවුම්", "කෑම", "කොත්තු", "ආප්ප", "කිරිබත්", "වටලප්පන්", "කේක්",
                "kema", "uyana", "wattoru"],
}


def _pattern(keyword: str) -> str:
    k = re.escape(keyword)
    if not keyword.isascii():
        return k
    if len(keyword) >= 6:
        return k
    return rf"(?<![a-z0-9]){k}(?:s|es)?(?![a-z0-9])"


PATTERNS = {d: [re.compile(_pattern(k)) for k in kws + LOCAL_KEYWORDS[d]] for d, kws in KEYWORDS.items()}


def classify(text: str) -> str:
    t = re.sub(r"\s+", " ", text.lower())
    scores = {d: sum(1 for p in patterns if p.search(t)) for d, patterns in PATTERNS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "Other"
