"""Central settings for the Trend Intelligence Engine (Module B)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
# Load local secrets/settings from the project root. Existing process environment
# variables take precedence, which is useful for CI and deployment.
load_dotenv(ROOT / ".env")

DB_PATH = Path(os.getenv("TREND_DB_PATH", ROOT / "data" / "trends.db"))
MANUAL_CSV = ROOT / "data" / "manual_topics.csv"   # teammates can drop CSVs here

GEO = os.getenv("TREND_GEO", "LK")                  # Sri Lanka
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")

TREND_ANALYSIS_LOGS = os.getenv("TREND_ANALYSIS_LOGS", "false").strip().lower() in {
    "1", "true", "yes", "on",
}

DOMAINS = ["Gaming", "Education", "Cooking"]

# Retrieval score: S = W_SIM * similarity + W_FRESH * freshness  (heuristic, NOT trained)
W_SIM, W_FRESH = 0.7, 0.3
FRESHNESS_HALF_LIFE_DAYS = 7.0       # freshness halves every 7 days since last_seen_at
# Ignore topics less similar than this. The two backends are on different scales. Without a cut-off,
# freshness alone lets unrelated ideas look "partially aligned". Picked from a small probe, not calibrated.
MIN_SIMILARITY = 0.10                # TF-IDF fallback
MIN_SIMILARITY_EMBEDDING = 0.40      # sentence-transformers (tried with the default MiniLM model only)
MIN_TOPIC_MEANING = 0.55             # idea vs trending topic by meaning only; picked from 12 test ideas, not calibrated
TOP_K = 5


def _flag(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


# Evidence older than this is kept in the database but not used.
TOPIC_MAX_AGE_DAYS = 30
# Old SAMPLE (sample_seed) rows in the database are ignored unless this is set.
INCLUDE_SAMPLE_DATA = _flag("TREND_INCLUDE_SAMPLES", "false")
# Count YouTube videos in the alignment score and in topic counts. YouTube's Developer Policies (III.E.4.h)
# require accepted derived-metrics approval for this; set SCORE_YOUTUBE=false to switch it off.
SCORE_YOUTUBE = _flag("SCORE_YOUTUBE", "true")

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")
# For Sinhala tests also try: "sentence-transformers/LaBSE", "intfloat/multilingual-e5-base"

# Optional LLM idea writer (grounded in retrieved evidence only)
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-5-5")

# YouTube API policy: don't keep raw API data indefinitely
YT_RETENTION_DAYS = 30

# Broad Sinhala searches. Never put a topic name here ("A/L results", "GTA 6"): topics have to emerge from the
# titles by themselves, otherwise we only find what we already expected. YouTube allows 100 searches a day.
SEARCH_QUERIES = {
    "Gaming": ["sinhala gameplay", "ගේම්", "sinhala gaming live"],
    "Education": ["පාඩම", "sinhala lesson", "විභාග"],
    "Cooking": ["sinhala recipe", "රෙසිපි", "කෑම හදන"],
}
SEARCH_WEEKS = 3                     # this week plus the earlier weeks it is compared with
SEARCH_REPEAT_HOURS = 20             # running collect.py again sooner does not repeat the searches
CHART_MAX_PAGES = 4                  # 50 videos per page; YouTube stops at about 200

# Topic counting: a phrase is a topic only if this many different channels used it this week.
TOPIC_MIN_CHANNELS = 4
TOPICS_SHOWN = 15                    # topics listed in the report (the idea is compared with all of them)
TOPIC_VIRAL_VIEWS = 100_000          # "going viral" also needs this many views this week, all videos together
FILTER_REPORT = ROOT / "data" / "filter_report.txt"
