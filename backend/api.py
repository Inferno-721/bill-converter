"""
FastAPI backend for invoice extraction.
"""
import os
import shutil
import logging
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Form, HTTPException

from backend.extractor import (
    extract_pdf_text,
    extract_with_ocr_space,
    extract_with_gemini,
    parse_with_regex,
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger("API")

# Read OCR_SPACE_API_KEY (and other settings) from a local .env file if present.
load_dotenv()

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title="Bill Converter API", version="1.0.0")

TEMP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")
os.makedirs(TEMP_DIR, exist_ok=True)


ALLOWED_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg"}


def _temp_name(upload_name: str | None) -> str:
    """Server-generated temp file name.

    The client's filename is never used as a path: it could contain "../" or be absolute,
    and the file is deleted afterwards. Only a known extension is kept, because OCR.space
    detects the file type from it.
    """
    suffix = os.path.splitext(upload_name or "")[1].lower()
    if suffix not in ALLOWED_SUFFIXES:
        suffix = ".pdf"
    return f"temp_{uuid.uuid4().hex}{suffix}"


@app.post("/extract")
async def extract_invoice(
    file: UploadFile = File(...),
    use_gemini: bool = Form(False),
    gemini_key: str = Form(None),
):
    temp_path = os.path.join(TEMP_DIR, _temp_name(file.filename))
    logger.info(f"Received file: {file.filename} | Gemini: {use_gemini}")

    try:
        with open(temp_path, "wb") as buf:
            shutil.copyfileobj(file.file, buf)

        # --- GEMINI MODE ---
        if use_gemini and gemini_key:
            logger.info("Processing with Gemini Mode")
            text = extract_pdf_text(temp_path)
            logger.info(f"Local extraction: {len(text)} chars")

            if not text or len(text) < 50:
                logger.info("Falling back to OCR for Gemini context...")
                text = extract_with_ocr_space(temp_path)

            if not text or len(text) < 10:
                logger.error("No text extracted for Gemini.")
                raise HTTPException(400, "Could not extract text for Gemini.")

            result = extract_with_gemini(text, gemini_key)
            if not result:
                logger.error("Gemini returned no result.")
                raise HTTPException(500, "Gemini failed to process the text.")

            logger.info("Gemini extraction successful.")
            return result

        # --- FREE MODE ---
        else:
            logger.info("Processing with Free Mode (Regex/OCR)")
            text = extract_pdf_text(temp_path)

            if not text or len(text) < 50:
                logger.info("Falling back to OCR.space...")
                text = extract_with_ocr_space(temp_path)

            if not text or len(text) < 10:
                logger.error("Text extraction failed completely.")
                raise HTTPException(400, "Could not extract text (even with OCR).")

            logger.info("Parsing with Regex...")
            result = parse_with_regex(text)
            logger.info("Regex parsing complete.")
            return result

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        raise HTTPException(500, str(e))
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
            logger.info(f"Cleaned up: {temp_path}")
