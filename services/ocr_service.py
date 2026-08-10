"""
OCR service — extracts text from recipe photographs.

Provider: OCR.space (https://ocr.space/ocrapi)
Swap providers by changing the implementation of extract_text_from_image().
"""

import logging
import os

import requests

logger = logging.getLogger(__name__)

OCR_API_URL = "https://api.ocr.space/parse/image"
OCR_TIMEOUT_SECONDS = 90


class OCRError(Exception):
    """Raised when OCR processing fails. Message is safe to show the user."""


class OCRConfigError(OCRError):
    """Raised when the OCR API key is missing or invalid."""


def extract_text_from_image(image_path: str | None = None, image_bytes: bytes | None = None) -> str:
    """
    Send an image to the OCR API and return extracted plain text.

    Provide either image_path (local file) or image_bytes (cloud storage).
    """
    api_key = (
        os.environ.get("OCR_API_KEY", "").strip()
        or os.environ.get("OCR_SPACE_API_KEY", "").strip()
    )
    if not api_key:
        raise OCRConfigError(
            "OCR is not configured. Set OCR_API_KEY in your .env file."
        )

    if image_bytes is None:
        if not image_path or not os.path.isfile(image_path):
            raise OCRError("The image file could not be found.")
        logger.info("Sending image to OCR API: %s", os.path.basename(image_path))
        file_payload = open(image_path, "rb")
        should_close = True
    else:
        logger.info("Sending image bytes to OCR API (%d bytes)", len(image_bytes))
        from io import BytesIO

        file_payload = BytesIO(image_bytes)
        should_close = False

    try:
        try:
            response = requests.post(
                OCR_API_URL,
                files={"filename": ("recipe.jpg", file_payload)},
                data={
                    "apikey": api_key,
                    "language": "eng",
                    "isOverlayRequired": False,
                    "detectOrientation": True,
                    "scale": True,
                    "OCREngine": 2,
                },
                timeout=OCR_TIMEOUT_SECONDS,
            )
        except requests.ConnectionError as exc:
            logger.error("OCR network error: %s", exc)
            raise OCRError(
                "Could not reach the OCR service. Check your internet connection and try again."
            ) from exc
        except requests.Timeout as exc:
            logger.error("OCR request timed out: %s", exc)
            raise OCRError("OCR processing took too long. Please try again.") from exc
        except requests.RequestException as exc:
            logger.error("OCR request failed: %s", exc)
            raise OCRError("OCR service is temporarily unavailable. Please try again.") from exc
    finally:
        if should_close:
            file_payload.close()

    if response.status_code == 401:
        logger.error("OCR API returned 401 — invalid API key")
        raise OCRConfigError("OCR API key is invalid. Check OCR_SPACE_API_KEY in your .env file.")

    if response.status_code != 200:
        logger.error("OCR API HTTP %s: %s", response.status_code, response.text[:200])
        raise OCRError("OCR service is temporarily unavailable. Please try again.")

    try:
        data = response.json()
    except ValueError as exc:
        logger.error("OCR API returned non-JSON response")
        raise OCRError("Received an unexpected response from the OCR service.") from exc

    if data.get("IsErroredOnProcessing"):
        raw_error = data.get("ErrorMessage") or data.get("ErrorDetails") or "Unknown error"
        if isinstance(raw_error, list):
            raw_error = raw_error[0] if raw_error else "Unknown error"
        logger.error("OCR processing error: %s", raw_error)

        error_lower = str(raw_error).lower()
        if "api key" in error_lower or "invalid key" in error_lower:
            raise OCRConfigError(
                "OCR API key is invalid. Check OCR_SPACE_API_KEY in your .env file."
            )
        raise OCRError("Could not extract text from this image. Try a clearer photo.")

    parsed_results = data.get("ParsedResults") or []
    if not parsed_results:
        raise OCRError("No text was found in the image. Try a clearer, well-lit photograph.")

    text = (parsed_results[0].get("ParsedText") or "").strip()
    if not text:
        raise OCRError("No text was found in the image. Try a clearer, well-lit photograph.")

    logger.info("OCR complete — extracted %d characters", len(text))
    return text
