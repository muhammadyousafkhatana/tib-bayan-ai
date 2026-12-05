
# TIB BAYAAN AI

**Understand your medical documents.**

TIB BAYAAN AI is an educational medical-document explainer prototype developed by Matrix Hub.

## Team

- Muhammad Yousaf
- Muhammad Haziq

## Project scope

The current MVP focuses on printed CBC laboratory reports.

It extracts text from uploaded images and PDFs, organizes recognized CBC fields, compares numerical results with reference ranges printed on the report, and retrieves educational information to generate simple explanations.

## Features

- Printed document upload: JPG, PNG and PDF
- Text extraction using PaddleOCR
- CBC field and result parsing
- Reference-range comparison
- OCR confidence and manual verification indicators
- CSV and JSON result exports
- Medical knowledge retrieval using multilingual E5 embeddings
- FAISS vector similarity search
- Grounded educational explanations using Groq
- English, Urdu and Roman Urdu output modes
- Retrieved source references
- Basic personal identifier redaction before external AI requests

## Technology stack

- Python 3.13
- Streamlit
- PaddleOCR and PaddlePaddle
- PyMuPDF and Pillow
- Sentence Transformers
- multilingual-e5-small
- FAISS CPU
- Groq API
- Unittest

## Installation

Create and activate the virtual environment:

```bash
python3.13 -m venv .venv313
source .venv313/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the Groq API key:

1. Copy `.env.example` to `.env`.
2. Add your own Groq API key.
3. Never upload `.env` to GitHub.

Build the medical knowledge index:

```bash
python scripts/build_knowledge_index.py
```

Run the application:

```bash
streamlit run app.py
```

## Testing

Run the unit tests:

```bash
python -m unittest discover -s tests -v
```

Evaluate retrieval:

```bash
python scripts/evaluate_retrieval.py
```

Test Groq connectivity:

```bash
python scripts/test_groq_connection.py
```

## Medical safety

TIB BAYAAN AI is an educational prototype, not a diagnostic or treatment system.

- It does not diagnose diseases.
- It does not prescribe or adjust medication.
- Results outside a printed reference range are not automatically diagnoses.
- OCR output must be checked against the original document.
- Uncertain results require professional verification.
- A doctor or pharmacist must answer personal treatment and dosage questions.

## Privacy

OCR and document processing are performed in the application environment.

The explanation engine sends the user's question, retrieved educational passages and, when selected with consent, selected report fields to the external Groq service.

Basic identifier patterns are redacted, but this is not a complete de-identification system. Do not submit identifiable patient information.

Do not use real patient documents for demonstrations without appropriate authorization.

## Current limitations

- The MVP focuses on printed CBC reports.
- Handwritten Pakistani prescriptions are not part of the supported MVP.
- The initial medical knowledge base is small and requires clinical review.
- Urdu and Roman Urdu retrieval and explanation quality require further evaluation.
- The application has not undergone clinical validation.

## Future development

- More laboratory report types
- Medicine and prescription document support
- Clinically reviewed knowledge corpus
- Better multilingual evaluation
- Pakistani prescription handwriting beta
- Flutter mobile application
<img width="1180" height="1599" alt="Screenshot From 2026-12-05 16-17-27" src="https://github.com/user-attachments/assets/a8e14be9-9d30-49ac-a663-2ddc32ddc769" />
