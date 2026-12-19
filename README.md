# SIH Legal Metrology — Automated Packaged Commodities Compliance Portal

> **Smart India Hackathon (PS 26034)** · **Department of Consumer Affairs (DoCA)**, Ministry of Consumer Affairs, Food & Public Distribution, Government of India.

An automated inspection, OCR extraction, and statutory compliance verification platform built for Legal Metrology Officers to enforce the **Legal Metrology Act, 2009** and **Legal Metrology (Packaged Commodities) Rules, 2011 (Amended 2024–2026)**.

---

## Key Capabilities

### 1. Multi-Pass OCR & Curved Label Rectification
- **Image Preprocessing (`ocr/preprocess.py`):** Lab-space CLAHE glare suppression, bilateral denoising, unsharp masking, adaptive thresholding, and inverted Otsu binarization for light-on-dark packaging.
- **Cylindrical Unwarping (`ocr/curvature.py`):** Inverse-projection rectification (`cv2.remap`) with optional vertical bow correction for bottles, cans, jars, and curved pouches.
- **Multi-Orientation Extraction (`ocr/extractor.py`):** 0°, 90°, 180°, and 270° Tesseract OCR passes with LMPC-specific noise cleanup (recovering misread `₹`, `MRP`, and metric units).

### 2. LMPC Rules Engine (2011 & 2024–2026 Amendments)
- **Rule 6 Mandatory Declarations (`backend/app/rules/validator.py`):**
  - **Rule 6(1)(a) & Rule 10:** Manufacturer / Packer / Importer details + mandatory **6-digit Indian Postal PIN code** check.
  - **Rule 6(1)(b):** Common / Generic name of the commodity.
  - **Rule 6(1)(c):** Net quantity in legal metric units (`g`, `kg`, `ml`, `l`, `m`, `cm`, `units`), excluding nutrition-table values and flagging non-metric units (`oz`, `lbs`).
  - **Rule 6(1)(d):** Month and year of manufacture / packing / import.
  - **Rule 6(1)(e):** Maximum Retail Price (MRP) + `"inclusive of all taxes"` phrase check.
  - **Rule 6(2):** Consumer Care contact details (helpline, email, address).
  - **Rule 6(11) Unit Sale Price (USP):** Detects USP, applies statutory exemptions (`1 kg`, `1 L`, `1 unit`, `≤ 10 g/ml`), and mathematically cross-checks `USP ≈ MRP / Net Qty`.
  - **Rule 6(1)(aa) & Rule 6(10A):** Case-insensitive Country of Origin verification for imported packages and e-commerce listings.
- **Rule 6(10) E-Commerce Mode:** Toggle between **Physical Retail Pack** and **E-Commerce Listing** (exempting `Mfg Date` while strictly enforcing `Country of Origin`).
- **Rule 7 & Table-I Font Height Calibration (`backend/app/rules/lmpc_constants.py`):** Computes Principal Display Panel (PDP) area for rectangular and cylindrical packs, enforces normal vs. molded/embossed minimum numeral heights, and flags undersized declarations.
- **Multi-Panel Verification & Conflict Detection:** Scans Front PDP, Back Panel, and Side Panels together, preserving Rule 7 font checks and normalizing equivalent units (`500 g` vs `0.5 kg`, `₹100` vs `Rs. 100.00`) to detect real cross-panel conflicts.

### 3. Enforcement Portal & Inspector Workflow
- **3-Step Inspection Desk:**
  1. **Upload / Capture:** Drag-and-drop image upload (`JPG`, `JPEG`, `PNG`, `WEBP`) or live **Camera Capture** (`getUserMedia`) for field inspectors.
  2. **Product Metadata & Calibration:** Enter product/batch metadata, select Physical vs. E-Commerce mode, and optionally supply PDP dimensions (cm) + surface options.
  3. **Results, Interactive OCR Override & Official PDF:** View live bounding boxes (multi-panel tab switcher), edit misread OCR text and click **Re-evaluate Rules**, generate an A4 **Official Inspection Report / Show-Cause Notice (PDF)** with an embedded **DoCA Verification QR Seal**, or escalate directly to higher authorities.
- **Compliance Analytics & Repeat Offender Watchlist:** Real-time KPIs (Pass Rate, Escalations, Average Score), Top Violated Statutory Rules, and automated Repeat Offender alerts (`≥ 2` failures under Section 36(2)).
- **Inspector History:** Searchable, filterable case repository with one-click **CSV Export**.
- **DoCA Admin Approvals:** Dedicated admin console to review submitted officer registrations and approve/reject accounts.
- **Bilingual & Accessible UI:** Full English ↔ Hindi (`हिंदी`) DOM translation (`frontend/i18n.js`), font scaling (`A- / A / A+`), high-contrast/dark mode, and responsive mobile layout (drawer navigation).

---

## System Workflow

```mermaid
flowchart TD
    A["Inspector Login (JWT Auth)"] --> B["Step 1: Upload Label Images / Live Camera Capture"]
    B --> C["Step 2: Product Metadata, Mode (Physical / E-Commerce) & PDP Dimensions"]
    C --> D["FastAPI Backend (/scan or /scan-multi)"]
    D --> E["OpenCV Preprocessing + Cylindrical Unwarping + Multi-Pass Tesseract OCR"]
    E --> F["LMPC Rules Engine (Rule 6, Rule 6(10), Rule 6(11) USP Math, Rule 7 Table-I)"]
    F --> G["Step 3: Bounding-Box Preview, Score & Violations"]
    G -->|Optional Override| H["Edit OCR Text -> Re-evaluate Rules (/re-evaluate)"]
    H --> G
    G --> I["Save to SQLite History (/reports)"]
    I --> J["Download Official PDF Notice (with QR Seal)"]
    I --> K["Escalate to Higher Officials (/escalate)"]
    I --> L["Compliance Analytics & Repeat Offender Watchlist"]
```

---

## Project Structure

```text
SIH-Legal-Metrology/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app, JWT auth, scan, re-evaluate, analytics & admin routes
│   │   ├── storage.py               # SQLite persistence, bcrypt auth, analytics & registration approvals
│   │   └── rules/
│   │       ├── lmpc_constants.py    # Rule 7 Table-I thresholds & PDP area calculations
│   │       └── validator.py         # Rule 6 / 6(10) / 6(11) / 7 & multi-panel compliance engine
│   └── requirement.txt              # Python dependencies
├── ocr/
│   ├── preprocess.py                # CLAHE, bilateral denoise, adaptive & inverted Otsu variants
│   ├── curvature.py                 # Cylindrical inverse-projection unwarping
│   └── extractor.py                 # Multi-pass Tesseract wrapper & LMPC OCR noise cleanup
├── frontend/
│   ├── index.html                   # Official DoCA Inspector Portal UI & modals
│   ├── styles.css                   # Responsive desktop & mobile Government portal styling
│   ├── app.js                       # Portal state, API client, camera, OCR overlay, PDF & analytics
│   ├── rules2026.js                 # Client-side LMPC 2026 rule definitions
│   ├── i18n.js                      # Full English <-> Hindi translation engine
│   ├── sampleData.js                # Pre-built sample cases (available in Tester mode)
│   ├── emblem_b64.js                # Inlined State Emblem data URI for taint-free PDF export
│   └── html2pdf.bundle.min.js       # Client-side A4 PDF generator
├── tests/
│   └── test_compliance_and_api.py   # Unit tests for storage, JWT auth, validator & OCR cleanup
├── docs/
│   └── README.md                    # Problem statement & quick-start reference
└── .gitignore
```

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Backend API** | Python, FastAPI, Uvicorn, Pydantic, PyJWT, bcrypt |
| **OCR & Vision** | OpenCV (`opencv-python-headless`), Tesseract OCR (`pytesseract`), Pillow, NumPy |
| **Database** | SQLite (`backend/data/inspections.db`) |
| **Frontend** | Vanilla HTML5, CSS3, ES6 Modules, `html2pdf.js` |
| **Testing** | Python `unittest` |


---

## How to Run Locally

### 1. Prerequisites
1. **Python 3.11+**
2. **Tesseract OCR** (required for reading package labels):
   ```powershell
   winget install -e --id UB-Mannheim.TesseractOCR
   ```
   *(Default Windows install path `C:\Program Files\Tesseract-OCR\tesseract.exe` is auto-detected by `ocr/extractor.py`.)*
3. **A Web Browser** (Chrome, Edge, or Firefox).

### 2. One-Time Dependency Setup
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirement.txt
```

### 3. Start the Application (2 Terminals)

Open two PowerShell terminals inside the project root:

**Terminal 1 — Start the Backend (FastAPI + OCR):**
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
- Runs at: `http://127.0.0.1:8000`
- Health check: `http://127.0.0.1:8000/health`

**Terminal 2 — Start the Frontend (Portal UI):**
```powershell
.\.venv\Scripts\python.exe -m http.server 5173 -d frontend
```
- Open in your browser: **`http://localhost:5173`**

### 4. Logging In
- Click **Login as Tester →** on the login card for instant demo access (`tester101@gmail.com`).

### 5. Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

### 6. Stop the Servers
Press `Ctrl + C` in both terminals when done.
