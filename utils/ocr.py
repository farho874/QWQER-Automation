"""Reads text (and its position) from screenshots.

The QWQER Rider app is a Flutter app that does not expose its buttons/fields to Appium
(no accessibility labels), so its screens are driven by reading text on the screen.
"""
import re
from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np


@dataclass
class TextBox:
    text: str
    x: int       # centre
    y: int
    left: int
    top: int
    right: int
    bottom: int
    score: float


@lru_cache(maxsize=1)
def _engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()


def _normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def decode_png(png: bytes) -> np.ndarray:
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)


def read_text(image, top: int = 0, bottom: int | None = None) -> list[TextBox]:
    """OCR an image (file path or decoded image). With top/bottom only that horizontal band is
    read, which is much faster; positions are still screen coordinates."""
    if isinstance(image, str):
        image = cv2.imread(image)
    if top or bottom is not None:
        image = image[top:bottom]
    result, _ = _engine()(image, use_cls=False)  # app text is never upside down
    boxes = []
    for box, text, score in result or []:
        xs, ys = [p[0] for p in box], [p[1] + top for p in box]
        boxes.append(TextBox(text, int(sum(xs) / 4), int(sum(ys) / 4),
                             int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys)), float(score)))
    return boxes


def find(boxes: list[TextBox], text: str, exact: bool = False) -> list[TextBox]:
    """Boxes whose text matches `text`, ignoring case, spaces and punctuation
    (OCR often drops spaces, e.g. 'Reached Warehouse' -> 'ReachedWarehouse')."""
    wanted = _normalise(text)
    if exact:
        return [b for b in boxes if _normalise(b.text) == wanted]
    return [b for b in boxes if wanted in _normalise(b.text)]
