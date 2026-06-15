import re
from difflib import SequenceMatcher

from src.services.extraction import extract_fields
from src.services.normalization import CANONICAL_GOVERNMENT_WARNING, normalize_phrase, normalize_text, titleize_key


def evaluate_label(application_data: dict[str, str], analysis: dict) -> dict:
    extracted = extract_fields(analysis["text"], analysis["ocr_confidence"])
    comparisons = {}

    for field in (
        "brand_name",
        "class_type",
        "alcohol_content",
        "net_contents",
        "producer_name",
        "producer_address",
        "country_of_origin",
    ):
        comparisons[field] = compare_field(field, application_data.get(field, ""), extracted[field]["value"])

    warning_result = validate_government_warning(extracted["government_warning"]["value"])
    comparison_statuses = [item["status"] for item in comparisons.values()]
    summary_status = "Mismatch"
    if all(status == "Match" for status in comparison_statuses if status != "Missing Data") and warning_result["status"] in {"Pass", "Review Needed"}:
        summary_status = "Match"
    elif "Mismatch" not in comparison_statuses and warning_result["status"] != "Fail":
        summary_status = "Review Needed"

    return {
        "summary_status": summary_status,
        "application_data": application_data,
        "ocr_text": analysis["text"],
        "ocr_confidence": analysis["ocr_confidence"],
        "image_quality_warning": analysis["image_quality_warning"],
        "extracted_fields": extracted,
        "comparisons": comparisons,
        "government_warning_result": warning_result,
    }


def compare_field(field_name: str, expected: str, actual: str) -> dict:
    if not expected:
        return {
            "field": titleize_key(field_name),
            "status": "Missing Data",
            "confidence": 0.0,
            "expected": expected,
            "actual": actual,
            "reason": "No application data supplied for this field.",
        }

    if not actual:
        return {
            "field": titleize_key(field_name),
            "status": "Mismatch",
            "confidence": 0.0,
            "expected": expected,
            "actual": actual,
            "reason": f"{titleize_key(field_name)} was not detected on the label.",
        }

    if field_name == "alcohol_content":
        return compare_alcohol_content(expected, actual)
    if field_name == "net_contents":
        return compare_net_contents(expected, actual)

    expected_normalized = normalize_text(expected)
    actual_normalized = normalize_text(actual)
    similarity = SequenceMatcher(None, expected_normalized, actual_normalized).ratio()

    if expected_normalized == actual_normalized:
        status = "Match"
        reason = f"{titleize_key(field_name)} matches the application data."
    elif similarity >= 0.84:
        status = "Possible Match"
        reason = f"{titleize_key(field_name)} is likely equivalent with formatting or OCR differences."
    else:
        status = "Mismatch"
        reason = f"{titleize_key(field_name)} does not match the application data."

    return {
        "field": titleize_key(field_name),
        "status": status,
        "confidence": round(similarity, 2),
        "expected": expected,
        "actual": actual,
        "reason": reason,
    }


def compare_alcohol_content(expected: str, actual: str) -> dict:
    expected_value = extract_percentage(expected)
    actual_value = extract_percentage(actual)
    if expected_value is None or actual_value is None:
        return {
            "field": "Alcohol Content",
            "status": "Mismatch",
            "confidence": 0.0,
            "expected": expected,
            "actual": actual,
            "reason": "Alcohol content could not be parsed reliably.",
        }

    if abs(expected_value - actual_value) < 0.001:
        status = "Match"
        reason = "Alcohol content matches the application data."
        confidence = 1.0
    else:
        status = "Mismatch"
        reason = f"Alcohol content mismatch: Application = {expected}; Label = {actual}"
        confidence = 0.0

    return {
        "field": "Alcohol Content",
        "status": status,
        "confidence": confidence,
        "expected": expected,
        "actual": actual,
        "reason": reason,
    }


def compare_net_contents(expected: str, actual: str) -> dict:
    expected_value = extract_volume_ml(expected)
    actual_value = extract_volume_ml(actual)
    if expected_value is None or actual_value is None:
        return {
            "field": "Net Contents",
            "status": "Mismatch",
            "confidence": 0.0,
            "expected": expected,
            "actual": actual,
            "reason": "Net contents could not be parsed reliably.",
        }

    if abs(expected_value - actual_value) <= 1:
        status = "Match"
        reason = "Net contents matches the application data."
        confidence = 1.0
    else:
        status = "Mismatch"
        reason = f"Net contents mismatch: Application = {expected}; Label = {actual}"
        confidence = 0.0

    return {
        "field": "Net Contents",
        "status": status,
        "confidence": confidence,
        "expected": expected,
        "actual": actual,
        "reason": reason,
    }


def validate_government_warning(actual_warning: str) -> dict:
    if not actual_warning:
        return {
            "status": "Fail",
            "confidence": 0.0,
            "reason": "Government warning statement was not detected on the label.",
        }

    actual_normalized = normalize_phrase(actual_warning)
    expected_normalized = normalize_phrase(CANONICAL_GOVERNMENT_WARNING)
    similarity = SequenceMatcher(None, actual_normalized, expected_normalized).ratio()

    missing_terms = []
    for required in ("surgeon general", "pregnancy", "birth defects", "drive a car", "operate machinery"):
        if required not in actual_normalized:
            missing_terms.append(required)

    header_present = "GOVERNMENT WARNING:" in actual_warning

    if similarity >= 0.94 and header_present:
        status = "Pass"
        reason = "Warning text matches the required statement. Bold formatting still should be confirmed visually."
    elif similarity >= 0.88:
        status = "Review Needed"
        reason = "Warning detected with minor text differences that should be reviewed by a compliance agent."
    else:
        status = "Fail"
        reason = "Warning text is incomplete or materially different from the required statement."

    if missing_terms:
        reason += " Missing elements: " + ", ".join(missing_terms) + "."
    if not header_present:
        reason += " 'GOVERNMENT WARNING:' was not detected in all caps."

    return {
        "status": status,
        "confidence": round(similarity, 2),
        "reason": reason,
        "actual": actual_warning,
        "expected": CANONICAL_GOVERNMENT_WARNING,
    }


def extract_percentage(value: str) -> float | None:
    match = re.search(r"(\d{1,2}(?:\.\d+)?)\s*%", value)
    return float(match.group(1)) if match else None


def extract_volume_ml(value: str) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)\s*(ml|l|liter|liters|fl\.?\s*oz\.?|oz\.?)", value, re.IGNORECASE)
    if not match:
        return None

    amount = float(match.group(1))
    unit = match.group(2).lower().replace(" ", "")
    if unit in {"ml"}:
        return amount
    if unit in {"l", "liter", "liters"}:
        return amount * 1000
    if unit in {"floz.", "floz", "oz.", "oz"}:
        return amount * 29.5735
    return None
