"""Matches a creator's idea against the topics found by counting channels (processing/topics.py).

Three separate numbers, all 0-1 and all uncalibrated heuristics:
  relevance  how much the idea is about the topic (shared words, or meaning compared with the topic's own videos)
  freshness  how recently someone posted about it (halves every 7 days)
  strength   how strong the trend is: channels, growth and views for channel size
"""
import config
from database import db
from processing.topics import FILLER, describe_channels, title_words
from retrieval import embedder
from retrieval.rank import freshness

W_RELEVANCE, W_FRESHNESS, W_STRENGTH = 0.5, 0.2, 0.3
EXAMPLES = 5                         # videos per topic used for the comparison by meaning
STRONG = ("going viral", "rising", "popular now, growth not known yet")


def word_relevance(idea: str, phrase: str, full_phrase: str = "") -> float:
    """0 unless the idea contains the topic's words (two of three for long names); higher the more of the idea it covers."""
    said = {w for w in title_words(idea) if w not in FILLER and len(w) > 1}
    topic = set(phrase.split())
    present = topic & set(title_words(idea))
    if len(present) < (len(topic) if len(topic) < 3 else 2):
        return 0.0
    return 0.6 + 0.4 * len(present | set(full_phrase.split()) & said) / max(len(said | topic), 1)


def match_topics(idea: str, topics: list[dict], description: str = "", now=None, k: int = config.TOP_K) -> list[dict]:
    """Topics the idea is about, best first. Words are matched on the title only, so a stray word in the
    description cannot create a match."""
    now = now or db.now_utc()
    if not topics:
        return []
    docs = [(i, e["title"]) for i, t in enumerate(topics) for e in t["examples"][:EXAMPLES]]
    sims = embedder.similarities(f"{idea}. {description}".strip(". "), [d for _, d in docs])
    # Stricter than for single videos: the default model was not trained on Sinhala and finds most Sinhala titles alike.
    threshold, by_topic = max(embedder.min_similarity(), config.MIN_TOPIC_MEANING if embedder.uses_model() else 0.0), {}
    for (i, _), s in zip(docs, sims):
        by_topic.setdefault(i, []).append(float(s))
    out = []
    for i, t in enumerate(topics):
        # Two similar videos from the topic are needed: one lucky title is not enough.
        best = sorted(by_topic.get(i, []), reverse=True)[:2]
        meaning = sum(best) / 2 if len(best) == 2 and best[1] >= threshold else 0.0
        words = word_relevance(idea, t["phrase"], t["full_phrase"])
        relevance = max(words, meaning)
        if not relevance:
            continue
        fresh = freshness(t["last_seen_at"], now)
        score = W_RELEVANCE * relevance + W_FRESHNESS * fresh + W_STRENGTH * t["trend_strength"]
        age = max((now - db.parse_iso(t["last_seen_at"])).total_seconds() / 86400, 0.0)
        out.append({**t, "relevance": relevance, "freshness": fresh, "score": score, "age_days": age,
                    "similarity": relevance, "lifecycle": t["status"], "matched_by": "words" if words else "meaning"})
    # A shared word is surer than similar meaning, and a topic on the move says more than a steady one.
    out.sort(key=lambda t: (t["matched_by"] == "words", t["status"] in STRONG, t["score"]), reverse=True)
    return out[:k]


def topic_alignment(matches: list[dict]) -> dict | None:
    """Overall score from the best matching topic. Steady and cooling topics are never more than partially aligned."""
    if not matches:
        return None
    best = matches[0]
    aligned = best["score"] >= 0.5 and best["status"] in STRONG
    return {"trend_alignment": round(best["score"], 3),
            "label": "Aligned with current trends" if aligned else "Partially aligned",
            "trend_reason": f"Your idea matches “{best['topic_text']}” ({best['status']}): {describe_channels(best)}."}
