"""Shared word splitting. Python's \\w drops Sinhala/Tamil vowel signs, which breaks words apart; this keeps them."""
import re
import unicodedata

_JOINERS = re.compile("[\u200b-\u200d\ufe0f]")          # optional in Sinhala typing, so the same word can differ
_LOCAL = re.compile(r"[\u0D80-\u0DFF]|sinhala|sri ?lanka|lanka\b|ceylon", re.I)


def clean(text: str) -> str:
    """Lowercase, one Unicode form, no invisible joiners."""
    return _JOINERS.sub("", unicodedata.normalize("NFC", text or "")).lower()


def words(text: str) -> list[str]:
    """Letters, their vowel signs, digits and underscores, split on everything else."""
    return "".join(c if c == "_" or unicodedata.category(c)[0] in "LMN" else " " for c in clean(text)).split()


def looks_local(*texts: str) -> bool:
    """Sinhala script, or Sinhala / Sri Lanka named in any of the texts."""
    return any(_LOCAL.search(t or "") for t in texts)
