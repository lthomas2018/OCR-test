import re
from difflib import SequenceMatcher

from src.services.normalization import CANONICAL_GOVERNMENT_WARNING, normalize_phrase, normalize_text


SPIRIT_KEYWORDS = (
    "bourbon",
    "whiskey",
    "whisky",
    "vodka",
    "gin",
    "rum",
    "tequila",
    "liqueur",
    "wine",
    "lager",
    "beer",
    "brandy",
    "mezcal",
    "cognac",
)

EXCLUDED_BRAND_HINTS = (
    "government warning",
    "alc",
    "vol",
    "net contents",
    "ml",
    "bottled by",
    "produced by",
    "imported by",
)


def extract_fields(ocr_text: str, ocr_confidence: float) -> dict:
    lines = [normalize_line(line) for line in ocr_text.splitlines()]
    lines = [line for line in lines if line]

    return {
        "brand_name": value_payload(extract_brand_name(lines), ocr_confidence),
        "class_type": value_payload(extract_class_type(lines), ocr_confidence),
        "alcohol_content": value_payload(extract_regex(lines, r"\b\d{1,2}(?:\.\d+)?\s*%\s*(?:alc\.?\s*/?\s*vol\.?)?"), ocr_confidence),
        "net_contents": value_payload(extract_regex(lines, r"\b\d+(?:\.\d+)?\s*(?:ml|l|liter|liters|fl\.?\s*oz\.?|oz\.?)\b"), ocr_confidence),
        "producer_name": value_payload(extract_labeled_line(lines, ("bottled by", "produced by", "imported by", "distilled by")), ocr_confidence),
        "producer_address": value_payload(extract_address(lines), ocr_confidence),
        "country_of_origin": value_payload(extract_country(lines), ocr_confidence),
        "government_warning": extract_government_warning(lines, ocr_text, ocr_confidence),
    }


def normalize_line(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def value_payload(value: str, ocr_confidence: float) -> dict:
    confidence = round(max(0.2, min(0.99, ocr_confidence / 100)), 2) if value else 0.0
    return {"value": value, "confidence": confidence}


def extract_brand_name(lines: list[str]) -> str:
    for line in lines[:8]:
        lowered = line.lower()
        if len(line) < 3:
            continue
        if any(hint in lowered for hint in EXCLUDED_BRAND_HINTS):
            continue
        if re.search(r"\d", line) and "%" in line:
            continue
        if sum(ch.isalpha() for ch in line) < 4:
            continue
        return line
    return ""


def extract_class_type(lines: list[str]) -> str:
    for line in lines:
        lowered = line.lower()
        if any(keyword in lowered for keyword in SPIRIT_KEYWORDS):
            return line
    return ""


def extract_regex(lines: list[str], pattern: str) -> str:
    for line in lines:
        match = re.search(pattern, line, re.IGNORECASE)
        if match:
            return match.group(0)
    return ""


def extract_labeled_line(lines: list[str], prefixes: tuple[str, ...]) -> str:
    for line in lines:
        lowered = line.lower()
        if lowered.startswith(prefixes):
            return line
    return ""


def extract_address(lines: list[str]) -> str:
    for line in lines:
        if re.search(r"\b[A-Z]{2}\b", line) and re.search(r"\d", line):
            return line
    return ""


def extract_country(lines: list[str]) -> str:
    country_pattern = re.compile(
        r"\b(product of|imported from|made in)\s+([A-Za-z .'-]+)",
        re.IGNORECASE,
    )
    for line in lines:
        match = country_pattern.search(line)
        if match:
            return match.group(2).strip(" .")
    return ""


def extract_government_warning(lines: list[str], ocr_text: str, ocr_confidence: float) -> dict:
    joined = " ".join(lines)
    lowered = joined.lower()
    start = lowered.find("government warning")
    warning_text = ""
    if start >= 0:
        warning_text = joined[start:]
    else:
        normalized_full = normalize_text(ocr_text)
        if normalize_text("government warning") in normalized_full:
            warning_text = joined

    normalized_actual = normalize_phrase(warning_text)
    normalized_expected = normalize_phrase(CANONICAL_GOVERNMENT_WARNING)
    similarity = SequenceMatcher(None, normalized_actual, normalized_expected).ratio() if warning_text else 0.0

    return {
        "value": warning_text,
        "confidence": round(max(0.2, min(0.99, ocr_confidence / 100)), 2) if warning_text else 0.0,
        "similarity": round(similarity, 3),
    }
