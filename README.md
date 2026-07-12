# Bill Converter

Hybrid PDF-to-Excel invoice converter with **Free** (Regex + OCR) and **Pro** (Gemini AI) modes.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run both backend + frontend
python run.py

# Or run individually:
python run.py api   # Backend only  (http://localhost:8000)
python run.py ui    # Frontend only (http://localhost:8501)
```

## Project Structure

```
billconverter/
├── backend/          # FastAPI server, extraction logic, data models
├── frontend/         # Streamlit UI, Excel renderer
├── data/templates/   # Excel template, HTML template
├── input/            # Place input PDFs here
├── output/           # Generated output files
├── logs/             # Runtime logs
├── run.py            # Single entry point
└── requirements.txt
```

## Modes

| Mode | How it works | Cost |
|------|-------------|------|
| **Free** | pdfplumber → regex (+ OCR.space fallback for scans) | Free |
| **Pro**  | pdfplumber → Gemini AI extraction | Requires API key |