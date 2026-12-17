# SIH-Legal-Metrology

Automated compliance checking system for packaged commodities under Legal Metrology Rules, 2011. Scans labels, detects mandatory declarations, verifies font/MRP compliance, and flags violations via an enforcement dashboard.
Automated Legal Metrology Compliance Checker

An intelligent inspection and audit platform built for enforcement authorities to automate compliance checking of packaged commodities under India's Legal Metrology Act, 2009 and Packaged Commodities Rules, 2011.

Key Capabilities

    Automated OCR & Detection: Scans product images/labels to extract mandatory declarations (MRP, net quantity, manufacturer/packer details, dates, and consumer care info).

    Rule-Based Validation: Analyzes text placement, font size legibility, missing attributes, and non-standard declarations.

    Audit & Reporting: Generates exportable violation summaries (PDF/editable formats) backed by photographic evidence.

    Enforcement Dashboard: Role-based portal providing scan history, centralized product registries, and compliance analytics.

## Project Structure

# SIH Legal Metrology

A compliance and inspection platform for Legal Metrology (LMPC) label verification, combining optical character recognition (OCR), rule-based validation, and an inspector review dashboard.

## Project Structure

```text
SIH-Legal-Metrology/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint, CORS, and static uploads
│   │   ├── config.py                # Environment settings (DB URL, OCR engine, upload dir)
│   │   ├── database.py              # SQLAlchemy and PostgreSQL session setup
│   │   ├── models.py                # User, Product, Inspection, Declaration, Violation models
│   │   ├── schemas.py               # Pydantic v2 request and response schemas
│   │   ├── auth.py                  # JWT authentication and RBAC (Inspector, Reviewer, Admin)
│   │   ├── rules/
│   │   │   ├── lmpc_constants.py      # Rule 6 fields, Rule 7 Table-I, Section 36 penalties
│   │   │   └── validator.py           # Rule-based declaration, unit, MRP, and font checks
│   │   ├── services/
│   │   │   ├── inspection_service.py # End-to-end label inspection orchestration
│   │   │   └── pdf_report.py        # Annotated evidence PDF generator
│   │   └── routers/
│   │       ├── auth.py              # Authentication and user routes
│   │       ├── inspections.py       # Label upload -> OCR -> validate -> save pipeline
│   │       ├── products.py          # Centralized product registry endpoints
│   │       └── analytics.py         # Dashboard KPIs and CSV/PDF exports
│   └── requirements.txt
├── ocr/
│   ├── __init__.py
│   ├── preprocess.py                # OpenCV deskew, CLAHE contrast enhancement, and denoise
│   └── extractor.py                 # EasyOCR / Tesseract wrapper returning text and bounding boxes
├── frontend/                        # React + Vite + Tailwind CSS
│   ├── src/
│   │   ├── api/
│   │   │   └── client.js            # API client and auth/request helpers
│   │   ├── pages/
│   │   │   ├── Login.jsx            # Authentication screen
│   │   │   ├── Dashboard.jsx        # KPIs, violation trends, and recent scans
│   │   │   ├── ScanLabel.jsx        # Image upload, PDP dimension input, and live bbox overlay
│   │   │   ├── InspectionDetail.jsx # Rule breakdown, inspector override, and PDF download
│   │   │   └── ProductsRegistry.jsx # Centralized product catalog management
│   │   └── App.jsx                  # Root router and layout
│   └── package.json
└── docs/
    └── lmpc_rules_reference.md      # Legal Metrology rules and compliance reference notes
```

## Architecture Overview

| Layer             | Responsibility                                                                                                   | Key Files                                                                |
| :---------------- | :--------------------------------------------------------------------------------------------------------------- | :----------------------------------------------------------------------- |
| **Frontend**      | Inspector & reviewer UI, label upload with PDP dimensions, bounding-box preview, analytics, and report downloads | `frontend/src/pages/*`, `frontend/src/api/client.js`                     |
| **Backend API**   | Auth/RBAC, inspection workflow, product registry, analytics/exports, and evidence PDF generation                 | `backend/app/main.py`, `backend/app/routers/*`, `backend/app/services/*` |
| **Rules Engine**  | Encodes LMPC statutory constants and validates declarations, units, MRP, and typography rules                    | `backend/app/rules/lmpc_constants.py`, `backend/app/rules/validator.py`  |
| **OCR Pipeline**  | Image cleanup and text + bounding-box extraction via EasyOCR or Tesseract                                        | `ocr/preprocess.py`, `ocr/extractor.py`                                  |
| **Documentation** | Domain rules and regulatory reference material                                                                   | `docs/lmpc_rules_reference.md`                                           |

## Getting Started

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```
