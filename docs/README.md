# Project Docs — SIH-Legal-Metrology

## Problem Statement
**PS 26034** — Software System to check compliance of Packaged Commodities
under Legal Metrology (Packaged Commodities) Rules, 2011, by scanning
products, images, and labels.
Ministry of Consumer Affairs, Food & Public Distribution · Dept of Consumer
Affairs (DoCA) · Category: Software

## Quick Start (Prototype)

### 1. Start the Backend (FastAPI + OCR + Rules Engine)
From the repository root (`SIH-Legal-Metrology/`):

```powershell
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

- Health check: `http://localhost:8000/health`
- Interactive Swagger docs: `http://localhost:8000/docs`

### 2. Start the Frontend (Government Inspector Portal)
In a second terminal from the repository root:

```powershell
python -m http.server 5173 -d frontend
```

Open **`http://localhost:5173`** in your browser.
- The top navigation bar shows **OCR Engine Connected** when the FastAPI backend is running, or **Demo Mode (OCR Offline)** if opened standalone.
- Upload one or more package label images in Step 1, optionally enter physical PDP dimensions (cm) in Step 2 for Rule 7 font-height verification, and submit to view live OCR bounding boxes, extracted text, compliance score, and a printable/PDF Official Inspection Report.

## API Endpoints Used by the Frontend
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Verifies backend availability |
| `POST` | `/api/v1/inspections/scan` | Single-panel label upload, OpenCV/Tesseract OCR, and LMPC Rule 6 & Rule 7 validation |
| `POST` | `/api/v1/inspections/scan-multi` | Multi-panel upload (e.g. front PDP + back panel) with cross-panel conflict detection |

## Mandatory Declarations Checked (Rule 6)
- Manufacturer / Packer / Importer name & address
- Country of Origin (mandatory for imported packages under Rule 6(1)(aa))
- Common / generic name of product
- Net quantity in standard metric units (Rule 6(1)(c))
- Month & year of manufacture / packing / import (Rule 6(1)(d))
- MRP inclusive of all taxes (Rule 6(1)(e)) & Unit Sale Price (Rule 6(11))
- Consumer care details (name, address, toll-free phone / email)
- Minimum font height legibility based on Principal Display Panel (PDP) area (Rule 7 & Table-I)

For e-commerce listings, all of the above apply except month/year of manufacture (Rule 6(10)). Imported products on e-commerce platforms also need a country-of-origin filter (Rule 6(10A), 2026 amendment).
