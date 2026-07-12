"""
Streamlit frontend for the Bill Converter.
"""
import logging

import streamlit as st
import requests

from backend.schema import Invoice
from frontend.excel_renderer import render_excel

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("Frontend")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
API_URL = "http://localhost:8000/extract"

# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
st.title("Invoice Format Converter")
st.markdown("### Hybrid Mode: Free (Offline) or Pro (Gemini AI)")

with st.sidebar:
    st.header("Settings")
    use_gemini = st.toggle("Enable Pro Mode (Gemini AI)", value=False)
    gemini_key = ""
    if use_gemini:
        gemini_key = st.text_input("Enter Gemini API Key", type="password")
        if not gemini_key:
            st.warning("Please enter an API Key to use Pro Mode.")

uploaded_file = st.file_uploader("Upload Input Invoice (PDF)", type="pdf")

if uploaded_file and st.button("Convert Invoice"):
    with st.spinner("Processing..."):
        try:
            files = {
                "file": (uploaded_file.name, uploaded_file.getvalue(), "application/pdf")
            }
            data = {
                "use_gemini": str(use_gemini).lower(),
                "gemini_key": gemini_key,
            }

            response = requests.post(API_URL, files=files, data=data)

            if response.status_code == 200:
                invoice_data = response.json()
                invoice_obj = Invoice(**invoice_data) if isinstance(invoice_data, dict) else invoice_data

                output_file = "output/converted_invoice.xlsx"
                render_excel(invoice_obj, output_file)

                st.success("Invoice Converted Successfully!")

                with st.expander("View Extracted Data"):
                    st.json(invoice_data)

                with open(output_file, "rb") as f:
                    st.download_button(
                        "Download Invoice (Excel)",
                        f,
                        file_name="converted_invoice.xlsx",
                    )
            else:
                st.error(f"Error: {response.status_code} - {response.text}")

        except Exception as e:
            st.error(f"Connection Error: {e}. Is the backend running?")
