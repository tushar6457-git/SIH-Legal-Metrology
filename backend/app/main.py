from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ocr.extractor import OcrLine, OcrResult, extract_label_text
from .rules.validator import validate_lmpc_compliance, validate_multi_panel_lmpc
from .storage import (
    decide_registration,
    escalate_report,
    get_analytics,
    get_report,
    init_db,
    list_registrations,
    list_reports,
    save_registration,
    save_report,
    verify_inspector,
)

ADMIN_EMAILS = {"rishuraj1223334@gmail.com", "tester101@gmail.com"}

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
REG_UPLOAD_DIR = Path("backend/data/registrations")
REG_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB per file

JWT_SECRET = os.getenv("LMPC_JWT_SECRET", "dev-lmpc-secret-change-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = 12

bearer_scheme = HTTPBearer(auto_error=False)

app = FastAPI(
    title="Automated Legal Metrology Compliance Checker",
    version="0.4.0",
    description="LM Act 2009 & Packaged Commodities Rules 2011 Verification API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")
init_db()


def _create_access_token(inspector: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": inspector["email"],
        "full_name": inspector["full_name"],
        "zone": inspector["zone"],
        "iat": now,
        "exp": now + timedelta(hours=JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_inspector(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if not creds or not creds.credentials:
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        payload = jwt.decode(creds.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return {
            "email": payload["sub"],
            "full_name": payload["full_name"],
            "zone": payload.get("zone", ""),
        }
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")


async def _save_upload_limited(upload: UploadFile, dest: Path, allowed_exts: set[str]) -> str:
    ext = Path(upload.filename or "").suffix.lower()
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext or 'unknown'}'. Allowed: {', '.join(sorted(allowed_exts))}",
        )
    data = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds 10 MB size limit.")
    dest.write_bytes(data)
    return ext


def _sanitize_panel_label(raw_label: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", (raw_label or "").strip())
    return cleaned[:32] or fallback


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
    inspector["is_admin"] = inspector["email"].lower() in ADMIN_EMAILS
    token = _create_access_token(inspector)
    return {"authenticated": True, "access_token": token, "token_type": "bearer", "inspector": inspector}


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

    doc_name = f"{uuid.uuid4()}{ext}"
    dest = REG_UPLOAD_DIR / doc_name
    await _save_upload_limited(document, dest, {".pdf", ".jpg", ".jpeg", ".png"})

    record = save_registration(
        full_name=full_name,
        email=email,
        phone=phone,
        employee_id=employee_id,
        zone=zone,
        document_path=str(dest),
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
    inspection_mode: str = Form("physical"),
    _inspector: dict = Depends(get_current_inspector),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG, or WEBP package image.")

    scan_id = str(uuid.uuid4())
    dest = UPLOAD_DIR / f"{scan_id}{ext}"
    await _save_upload_limited(file, dest, ALLOWED_EXTS)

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
        inspection_mode=inspection_mode,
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
    inspection_mode: str = Form("physical"),
    _inspector: dict = Depends(get_current_inspector),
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
    panel_image_urls = []

    for idx, upload in enumerate(files):
        ext = Path(upload.filename or "").suffix.lower()
        if ext not in ALLOWED_EXTS:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {upload.filename}")

        raw_label = panel_names[idx] if idx < len(panel_names) else f"panel_{idx + 1}"
        panel_label = _sanitize_panel_label(str(raw_label), f"panel_{idx + 1}")
        curved = (
            bool(curved_flags[idx])
            if idx < len(curved_flags)
            else (package_shape == "cylindrical")
        )
        dest = UPLOAD_DIR / f"{scan_id}_{panel_label}{ext}"
        await _save_upload_limited(upload, dest, ALLOWED_EXTS)
        panel_image_urls.append(f"/uploads/{dest.name}")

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
        inspection_mode=inspection_mode,
    )
    for idx, p_rep in enumerate(report.get("panels", [])):
        if idx < len(panel_image_urls):
            p_rep["image_url"] = panel_image_urls[idx]
    first_ocr = panel_results[0][1]
    return {
        "scan_id": scan_id,
        "image_url": panel_image_urls[0] if panel_image_urls else None,
        "image_dimensions_px": {
            "width": first_ocr.image_width_px,
            "height": first_ocr.image_height_px,
        },
        **report,
    }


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
def save_inspection_report(
    req: SaveReportRequest,
    inspector: dict = Depends(get_current_inspector),
):
    scan_id = req.scan_id or str(uuid.uuid4())
    payload = req.model_dump()
    payload["scan_id"] = scan_id
    payload["officer_name"] = inspector["full_name"]
    if inspector.get("zone"):
        payload["officer_zone"] = inspector["zone"]
    return save_report(payload)


@app.get("/api/v1/inspections/history")
def get_inspection_history(
    officer_name: str | None = None,
    limit: int = 50,
    inspector: dict = Depends(get_current_inspector),
):
    effective_officer = inspector["full_name"]
    items = list_reports(officer_name=effective_officer, limit=limit)
    return {"items": items, "count": len(items)}


class ReEvaluateRequest(BaseModel):
    raw_text: str
    package_shape: str = "rectangular"
    panel_width_cm: float | None = None
    panel_height_cm: float | None = None
    circumference_cm: float | None = None
    is_imported: bool = False
    is_molded_or_embossed: bool = False
    inspection_mode: str = "physical"


@app.post("/api/v1/inspections/re-evaluate")
def re_evaluate_corrected_ocr(
    req: ReEvaluateRequest,
    _inspector: dict = Depends(get_current_inspector),
):
    text_lines = [ln.strip() for ln in (req.raw_text or "").splitlines() if ln.strip()]
    ocr_lines = [
        OcrLine(text=ln, confidence=1.0, bbox=(0, 0, 0, 0), pass_source="inspector_override")
        for ln in text_lines
    ]
    ocr_res = OcrResult(
        engine="inspector_override",
        image_width_px=0,
        image_height_px=0,
        lines=ocr_lines,
        full_text="\n".join(text_lines),
    )
    return validate_lmpc_compliance(
        ocr_res,
        package_shape=req.package_shape,
        panel_width_cm=req.panel_width_cm,
        panel_height_cm=req.panel_height_cm,
        circumference_cm=req.circumference_cm,
        is_imported=req.is_imported,
        is_molded_or_embossed=req.is_molded_or_embossed,
        inspection_mode=req.inspection_mode,
    )


@app.get("/api/v1/inspections/analytics")
def get_inspection_analytics(
    scope: str = "mine",
    inspector: dict = Depends(get_current_inspector),
):
    officer_filter = None if (scope == "all" and inspector["email"].lower() in ADMIN_EMAILS) else inspector["full_name"]
    return get_analytics(officer_name=officer_filter)


class RegistrationDecisionRequest(BaseModel):
    decision: str  # APPROVED | REJECTED
    initial_password: str = "Inspector@2026"


@app.get("/api/v1/admin/registrations")
def admin_list_registrations(inspector: dict = Depends(get_current_inspector)):
    if inspector["email"].lower() not in ADMIN_EMAILS:
        raise HTTPException(status_code=403, detail="DoCA Admin privileges required.")
    items = list_registrations()
    return {"items": items, "count": len(items)}


@app.post("/api/v1/admin/registrations/{reg_id}/decision")
def admin_decide_registration(
    reg_id: str,
    req: RegistrationDecisionRequest,
    inspector: dict = Depends(get_current_inspector),
):
    if inspector["email"].lower() not in ADMIN_EMAILS:
        raise HTTPException(status_code=403, detail="DoCA Admin privileges required.")
    try:
        updated = decide_registration(reg_id, req.decision, req.initial_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not updated:
        raise HTTPException(status_code=404, detail="Registration record not found.")
    return updated


@app.get("/api/v1/inspections/{scan_id}")
def get_inspection_by_id(
    scan_id: str,
    inspector: dict = Depends(get_current_inspector),
):
    item = get_report(scan_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inspection report not found.")
    if item["officer_name"].lower() != inspector["full_name"].lower():
        raise HTTPException(status_code=403, detail="Not authorized to access this report.")
    return item


@app.post("/api/v1/inspections/{scan_id}/escalate")
def escalate_to_higher_officials(
    scan_id: str,
    req: EscalateRequest,
    inspector: dict = Depends(get_current_inspector),
):
    existing = get_report(scan_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Inspection report not found. Save report first.")
    if existing["officer_name"].lower() != inspector["full_name"].lower():
        raise HTTPException(status_code=403, detail="Not authorized to escalate this report.")
    updated = escalate_report(
        scan_id,
        target_authority=req.target_authority,
        remarks=req.remarks,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Inspection report not found.")
    return updated
