import re
import unicodedata


CANONICAL_GOVERNMENT_WARNING = (
    "GOVERNMENT WARNING: (1) ACCORDING TO THE SURGEON GENERAL, WOMEN SHOULD NOT DRINK "
    "ALCOHOLIC BEVERAGES DURING PREGNANCY BECAUSE OF THE RISK OF BIRTH DEFECTS. "
    "(2) CONSUMPTION OF ALCOHOLIC BEVERAGES IMPAIRS YOUR ABILITY TO DRIVE A CAR OR "
    "OPERATE MACHINERY, AND MAY CAUSE HEALTH PROBLEMS."
)


def ascii_fold(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value or "")
    return normalized.encode("ascii", "ignore").decode("ascii")


def normalize_text(value: str) -> str:
    folded = ascii_fold(value).lower()
    return re.sub(r"[^a-z0-9]+", "", folded)


def normalize_phrase(value: str) -> str:
    folded = ascii_fold(value).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9.%/]+", " ", folded)).strip()


def titleize_key(key: str) -> str:
    return key.replace("_", " ").title()
