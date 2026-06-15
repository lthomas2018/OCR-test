import io
import os
import shutil
from pathlib import Path

import pytesseract
from PIL import Image, ImageOps
from pytesseract import Output


COMMON_TESSERACT_PATHS = (
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
)


class OCRError(RuntimeError):
    """Raised when an uploaded file cannot be analyzed reliably."""


class OCRUnavailableError(RuntimeError):
    """Raised when the Tesseract executable is not available on the machine."""


def configure_tesseract() -> str:
    env_path = os.environ.get("TESSERACT_CMD")
    if env_path and Path(env_path).exists():
        pytesseract.pytesseract.tesseract_cmd = env_path
        return env_path

    configured = getattr(pytesseract.pytesseract, "tesseract_cmd", None)
    if configured and Path(configured).exists():
        return configured

    discovered = shutil.which("tesseract")
    if discovered:
        pytesseract.pytesseract.tesseract_cmd = discovered
        return discovered

    for candidate in COMMON_TESSERACT_PATHS:
        if candidate.exists():
            pytesseract.pytesseract.tesseract_cmd = str(candidate)
            return str(candidate)

    raise OCRUnavailableError(
        "Tesseract OCR is not installed. Install the desktop Tesseract runtime and set "
        "`TESSERACT_CMD` if it is not on PATH."
    )


def analyze_image_bytes(raw_bytes: bytes, content_type: str, filename: str) -> dict:
    configure_tesseract()

    if content_type == "application/pdf":
        raise OCRError("PDF upload is not enabled in this MVP build yet. Use PNG or JPG images.")

    try:
        image = Image.open(io.BytesIO(raw_bytes))
    except Exception as exc:  # pragma: no cover - depends on Pillow internals
        raise OCRError(f"Unable to read '{filename}' as an image.") from exc

    image = preprocess_image(image)
    data = pytesseract.image_to_data(image, output_type=Output.DICT)
    text = pytesseract.image_to_string(image)

    words = []
    confidences = []
    for index, word in enumerate(data.get("text", [])):
        cleaned = (word or "").strip()
        if not cleaned:
            continue
        try:
            confidence = float(data["conf"][index])
        except (ValueError, KeyError, TypeError):
            confidence = 0.0
        confidences.append(confidence)
        words.append({"text": cleaned, "confidence": confidence})

    average_confidence = round(sum(confidences) / len(confidences), 2) if confidences else 0.0
    quality_warning = None
    if average_confidence < 35 or len(text.strip()) < 24:
        quality_warning = "Image quality insufficient for reliable analysis."

    return {
        "text": text,
        "words": words,
        "ocr_confidence": average_confidence,
        "image_quality_warning": quality_warning,
    }


def preprocess_image(image: Image.Image) -> Image.Image:
    if image.mode != "RGB":
        image = image.convert("RGB")

    width, height = image.size
    if width < 1400:
        scale = 1400 / width
        image = image.resize((int(width * scale), int(height * scale)))

    grayscale = ImageOps.grayscale(image)
    contrasted = ImageOps.autocontrast(grayscale)
    return contrasted
