from pathlib import Path
import json
import shutil
import uuid
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from ocr.extractor import extract_label_text
from .rules.validator import validate_lmpc_compliance, validate_multi_panel_lmpc
from .storage import (
    init_db,
    save_report,
    list_reports,
    get_report,
    escalate_report,
    verify_inspector,
    save_registration,
)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

app = FastAPI(
    title="Automated Legal Metrology Compliance Checker",
    version="0.3.0",
    description="LM Act 2009 & Packaged Commodities Rules 2011 Verification API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")
init_db()


@app.get("/")
def root():
    return {"service": "SIH Legal Metrology Compliance API", "docs": "/docs", "health": "/health"}


@app.get("/health")
def health():
    return {"status": "ok"}


class LoginRequest(BaseModel):
    email: str
    password: str
    zone: str | None = None


@app.post("/api/v1/auth/login")
def login_inspector(req: LoginRequest):
    inspector = verify_inspector(req.email, req.password)
    if not inspector:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password. Only authorized Legal Metrology Inspectors may access this portal.",
        )
    if req.zone and req.zone.strip():
        inspector["zone"] = req.zone.strip()
    return {"authenticated": True, "inspector": inspector}


@app.post("/api/v1/auth/register")
async def register_new_inspector(
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    employee_id: str = Form(...),
    zone: str = Form(...),
    document: UploadFile = File(...),
):
    ext = Path(document.filename or "").suffix.lower()
    if ext not in {".pdf", ".jpg", ".jpeg", ".png"}:
        raise HTTPException(status_code=400, detail="Upload a PDF, JPG, or PNG verification document.")

    reg_dir = UPLOAD_DIR / "registrations"
    reg_dir.mkdir(parents=True, exist_ok=True)
    doc_name = f"{uuid.uuid4()}{ext}"
    dest = reg_dir / doc_name
    with dest.open("wb") as buffer:
        shutil.copyfileobj(document.file, buffer)

    record = save_registration(
        full_name=full_name,
        email=email,
        phone=phone,
        employee_id=employee_id,
        zone=zone,
        document_path=f"/uploads/registrations/{doc_name}",
    )
    return {
        "submitted": True,
        "message": "Registration documents submitted for verification by DoCA Admin.",
        **record,
    }


@app.post("/api/v1/inspections/scan")
async def scan_package_label(
    file: UploadFile = File(...),
    package_shape: str = Form("rectangular"),
    is_curved: bool = Form(False),
    curvature_strength: float = Form(0.75),
    vertical_bow: float = Form(0.0),
    scan_rotated_text: bool = Form(True),
    panel_width_cm: float | None = Form(None),
    panel_height_cm: float | None = Form(None),
    circumference_cm: float | None = Form(None),
    is_imported: bool = Form(False),
    is_molded_or_embossed: bool = Form(False),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG, or WEBP package image.")

    scan_id = str(uuid.uuid4())
    dest = UPLOAD_DIR / f"{scan_id}{ext}"
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    ocr_result = extract_label_text(
        dest,
        is_curved=is_curved or package_shape == "cylindrical",
        curvature_strength=curvature_strength,
        vertical_bow=vertical_bow,
        scan_rotated_text=scan_rotated_text,
    )
    report = validate_lmpc_compliance(
        ocr_result,
        package_shape=package_shape,
        panel_width_cm=panel_width_cm,
        panel_height_cm=panel_height_cm,
        circumference_cm=circumference_cm,
        is_imported=is_imported,
        is_molded_or_embossed=is_molded_or_embossed,
    )

    return {
        "scan_id": scan_id,
        "filename": file.filename,
        "image_url": f"/uploads/{dest.name}",
        "image_dimensions_px": {
            "width": ocr_result.image_width_px,
            "height": ocr_result.image_height_px,
        },
        **report,
    }

def _parse_list_param(raw: str | None, default: list) -> list:
    if not raw or not raw.strip():
        return default
    text = raw.strip()
    if text.startswith("["):
        return json.loads(text)
    return [item.strip() for item in text.split(",") if item.strip()]

@app.post("/api/v1/inspections/scan-multi")
async def scan_multi_panel_package(
    files: list[UploadFile] = File(...),
    panel_names_json: str = Form('["front_pdp","back_panel"]'),
    curved_flags_json: str = Form("[]"),
    package_shape: str = Form("rectangular"),
    curvature_strength: float = Form(0.75),
    panel_width_cm: float | None = Form(None),
    panel_height_cm: float | None = Form(None),
    circumference_cm: float | None = Form(None),
    is_imported: bool = Form(False),
    is_molded_or_embossed: bool = Form(False),
):
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one panel image.")

    try:
        panel_names = _parse_list_param(panel_names_json, ["front_pdp", "back_panel"])
        raw_flags = _parse_list_param(curved_flags_json, [])
        curved_flags = [
            v if isinstance(v, bool) else str(v).lower() in {"true", "1", "yes"}
            for v in raw_flags
        ]
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid panel metadata format.")
    
    scan_id = str(uuid.uuid4())
    panel_results = []

    for idx, upload in enumerate(files):
        ext = Path(upload.filename or "").suffix.lower()
        if ext not in ALLOWED_EXTS:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {upload.filename}")

        panel_label = panel_names[idx] if idx < len(panel_names) else f"panel_{idx + 1}"
        curved = (
            bool(curved_flags[idx])
            if idx < len(curved_flags)
            else (package_shape == "cylindrical")
        )
        dest = UPLOAD_DIR / f"{scan_id}_{panel_label}{ext}"
        with dest.open("wb") as buffer:
            shutil.copyfileobj(upload.file, buffer)

        ocr_res = extract_label_text(
            dest,
            is_curved=curved,
            curvature_strength=curvature_strength,
            scan_rotated_text=True,
        )
        panel_results.append((panel_label, ocr_res))

    report = validate_multi_panel_lmpc(
        panel_results,
        package_shape=package_shape,
        panel_width_cm=panel_width_cm,
        panel_height_cm=panel_height_cm,
        circumference_cm=circumference_cm,
        is_imported=is_imported,
        is_molded_or_embossed=is_molded_or_embossed,
    )
    return {"scan_id": scan_id, **report}


class SaveReportRequest(BaseModel):
    scan_id: str | None = None
    case_ref: str | None = None
    officer_name: str = "Sh. Rajesh Sharma"
    officer_zone: str = "Delhi Central"
    product_name: str
    category: str = "FMCG / Packaged Goods"
    batch_id: str = "BATCH-2026-REG"
    declared_qty: str = "—"
    notes: str = ""
    status: str = "NON_COMPLIANT"
    compliance_score: int = 0
    attempt: int = 1
    image_url: str | None = None
    report_data: dict = {}


class EscalateRequest(BaseModel):
    target_authority: str = "Central Enforcement Cell (DoCA)"
    remarks: str = ""


@app.post("/api/v1/inspections/reports")
def save_inspection_report(req: SaveReportRequest):
    scan_id = req.scan_id or str(uuid.uuid4())
    payload = req.model_dump()
    payload["scan_id"] = scan_id
    saved = save_report(payload)
    return saved


@app.get("/api/v1/inspections/history")
def get_inspection_history(officer_name: str | None = None, limit: int = 50):
    items = list_reports(officer_name=officer_name, limit=limit)
    return {"items": items, "count": len(items)}


@app.get("/api/v1/inspections/{scan_id}")
def get_inspection_by_id(scan_id: str):
    item = get_report(scan_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inspection report not found.")
    return item


@app.post("/api/v1/inspections/{scan_id}/escalate")
def escalate_to_higher_officials(scan_id: str, req: EscalateRequest):
    updated = escalate_report(
        scan_id,
        target_authority=req.target_authority,
        remarks=req.remarks,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Inspection report not found. Save report first.")
    return updated