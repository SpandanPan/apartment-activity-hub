"""Pluggable OCR. Install one of:

    pip install paddleocr paddlepaddle        # best for app screenshots
    pip install pytesseract pillow && apt install tesseract-ocr

With neither installed, the engine is "none" and callers must pass ocr_text.
"""

import io
import logging
import shutil
from functools import lru_cache

from app.config import get_settings

log = logging.getLogger(__name__)


class OCREngine:
    name = "none"

    def extract_text(self, image_bytes: bytes) -> str:  # pragma: no cover - interface
        return ""


class NoOCR(OCREngine):
    name = "none"


class TesseractOCR(OCREngine):
    name = "tesseract"

    def extract_text(self, image_bytes: bytes) -> str:
        import pytesseract
        from PIL import Image

        img = Image.open(io.BytesIO(image_bytes)).convert("L")
        return pytesseract.image_to_string(img)


class PaddleOCREngine(OCREngine):
    name = "paddle"

    def __init__(self):
        from paddleocr import PaddleOCR

        self._ocr = PaddleOCR(lang="en")

    def extract_text(self, image_bytes: bytes) -> str:
        import numpy as np
        from PIL import Image

        arr = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
        lines: list[str] = []
        if hasattr(self._ocr, "predict"):  # paddleocr >= 3
            for res in self._ocr.predict(arr):
                lines.extend(res.get("rec_texts", []) if isinstance(res, dict) else res["rec_texts"])
        else:  # paddleocr 2.x
            for page in self._ocr.ocr(arr) or []:
                lines.extend(item[1][0] for item in page or [])
        return "\n".join(lines)


@lru_cache
def get_ocr_engine() -> OCREngine:
    choice = get_settings().ocr_engine.lower()
    if choice in ("paddle", "auto"):
        try:
            return PaddleOCREngine()
        except Exception as exc:  # noqa: BLE001 - optional dependency
            if choice == "paddle":
                raise
            log.info("PaddleOCR unavailable: %s", exc)
    if choice in ("tesseract", "auto"):
        try:
            import pytesseract  # noqa: F401

            if shutil.which("tesseract"):
                return TesseractOCR()
        except ImportError:
            if choice == "tesseract":
                raise
    return NoOCR()
