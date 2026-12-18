"""
Extraction module: handles PDF text extraction, OCR fallback, Gemini AI, and regex parsing.
"""
import os
import re
import json
import logging
from datetime import date

import pdfplumber
import requests
import google.generativeai as genai

from backend.schema import (
    Invoice, Seller, Customer, InvoiceMeta,
    InvoiceItem, InvoiceTotals, BankDetails,
)

logger = logging.getLogger("Extractor")


# ---------------------------------------------------------------------------
# 1. Local PDF text extraction
# ---------------------------------------------------------------------------
def extract_pdf_text(file_path: str) -> str:
    text = ""
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"
        logger.info(f"Local PDF extracted {len(text)} chars.")
    except Exception as e:
        logger.error(f"Local PDF extraction failed: {e}")
    return text


# ---------------------------------------------------------------------------
# 2. OCR.space fallback
# ---------------------------------------------------------------------------
def extract_with_ocr_space(
    filename: str,
    api_key: str | None = None,
    language: str = "eng",
) -> str:
    api_key = api_key or os.getenv("OCR_SPACE_API_KEY")
    if not api_key:
        logger.warning("OCR_SPACE_API_KEY is not set; skipping OCR fallback.")
        return ""

    logger.info("Starting OCR.space extraction...")
    payload = {
        "isOverlayRequired": False,
        "apikey": api_key,
        "language": language,
    }
    try:
        with open(filename, "rb") as f:
            resp = requests.post(
                "https://api.ocr.space/parse/image",
                files={filename: f},
                data=payload,
            )
        result = resp.json()

        if result.get("IsErroredOnProcessing"):
            logger.error(f"OCR Error: {result.get('ErrorMessage')}")

        extracted_text = ""
        for page in result.get("ParsedResults", []):
            extracted_text += page.get("ParsedText", "") + "\n"

        logger.info(f"OCR extraction successful. Length: {len(extracted_text)}")
        return extracted_text
    except Exception as e:
        logger.error(f"Error with OCR.space: {e}")
        return ""


# ---------------------------------------------------------------------------
# 3. Google Gemini extraction (Pro mode)
# ---------------------------------------------------------------------------
def extract_with_gemini(text: str, api_key: str) -> Invoice | None:
    genai.configure(api_key=api_key)

    prompt = f"""
    Extract the invoice details from the following text into a JSON format.

    Text:
    {text}

    Required JSON Structure:
    {{
        "seller": {{ "name": "...", "address": "...", "email": "...", "mobile": "...", "gst": "..." }},
        "customer": {{ "name": "...", "address": "...", "gst": "..." }},
        "invoice_meta": {{ "invoice_number": "...", "invoice_date": "YYYY-MM-DD" }},
        "items": [
            {{ "part_name": "...", "qty": 1.0, "rate": 100.0, "amount": 100.0, "hsn_code": "..." }}
        ],
        "totals": {{ "taxable_total": 0.0, "invoice_total": 0.0, "invoice_total_words": "..." }},
        "bank_details": {{ "bank_name": "...", "account_no": "...", "ifsc": "..." }}
    }}

    Return ONLY VALID JSON.
    """

    model = genai.GenerativeModel("gemini-2.0-flash")
    try:
        response = model.generate_content(prompt)
    except Exception as e:
        logger.warning(f"gemini-2.0-flash failed: {e}. Trying gemini-pro.")
        model = genai.GenerativeModel("gemini-pro")
        response = model.generate_content(prompt)

    try:
        json_str = response.text.replace("```json", "").replace("```", "").strip()
        data = json.loads(json_str)
        return Invoice(**data)
    except Exception as e:
        logger.error(f"Gemini extraction error: {e}")
        return None


# ---------------------------------------------------------------------------
# 4. Regex parsing (Free mode)
# ---------------------------------------------------------------------------
def parse_with_regex(text: str) -> Invoice:
    bank_name = re.search(r"Bank Name\s*[:\-]\s*(.*)", text, re.IGNORECASE)
    ac_name = re.search(r"Account Name\s*[:\-]\s*(.*)", text, re.IGNORECASE)
    ifsc = re.search(r"IFSC Code\s*[:\-]\s*([A-Z0-9]+)", text, re.IGNORECASE)
    ac_no = re.search(r"Account No\s*[:\-]\s*(\d+)", text, re.IGNORECASE)
    upi = re.search(r"Bank UPI\s*[:\-]\s*(\S+)", text, re.IGNORECASE)

    bank_details_obj = None
    if bank_name:
        bank_details_obj = BankDetails(
            bank_name=bank_name.group(1).strip(),
            account_name=ac_name.group(1).strip() if ac_name else None,
            ifsc=ifsc.group(1).strip() if ifsc else None,
            account_no=ac_no.group(1).strip() if ac_no else None,
            upi=upi.group(1).strip() if upi else None,
        )

    lines = [line.strip() for line in text.split("\n") if line.strip()]
    seller_name = lines[0] if lines else "Unknown Seller"
    seller_address = lines[1] if len(lines) > 1 else ""

    total_match = re.search(
        r"(?:Grand Total|Invoice Total)\s*[:\-]?\s*([\d,]+\.?\d*)", text, re.IGNORECASE
    )
    invoice_total = 0.0
    if total_match:
        try:
            invoice_total = float(total_match.group(1).replace(",", ""))
        except ValueError:
            pass

    invoice_no_match = re.search(
        r"Invoice No\.?\s*[:\-]?\s*([A-Za-z0-9/-]+)", text, re.IGNORECASE
    )

    return Invoice(
        seller=Seller(name=seller_name, address=seller_address),
        customer=Customer(name="Cash/General", address="N/A"),
        invoice_meta=InvoiceMeta(
            invoice_number=invoice_no_match.group(1) if invoice_no_match else "INV-001",
            invoice_date=date.today(),
        ),
        items=[],
        totals=InvoiceTotals(taxable_total=invoice_total, invoice_total=invoice_total),
        bank_details=bank_details_obj,
    )
