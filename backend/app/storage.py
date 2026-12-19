from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import bcrypt

DB_PATH = Path("backend/data/inspections.db")

SEEDED_INSPECTORS = [
    ("rishuraj1223334@gmail.com", "ZXCVBNM", "Rishuraj (Inspector)", "Delhi — Central Enforcement Zone"),
    ("tushar6457@gmail.com", "ASDFGHJKL", "Tushar (Inspector)", "Maharashtra — Zone 1 (Mumbai HQ)"),
    ("tester101@gmail.com", "tester101", "Tester 101 (Inspector)", "Karnataka — Bengaluru Urban Zone"),
]


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, stored_hash: str) -> bool:
    if not stored_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
    except ValueError:
        return False


@contextmanager
def _get_conn() -> Iterator[sqlite3.Connection]:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inspection_reports (
                scan_id TEXT PRIMARY KEY,
                case_ref TEXT NOT NULL,
                created_at TEXT NOT NULL,
                officer_name TEXT NOT NULL,
                officer_zone TEXT NOT NULL,
                product_name TEXT NOT NULL,
                category TEXT NOT NULL,
                batch_id TEXT NOT NULL,
                declared_qty TEXT NOT NULL,
                notes TEXT NOT NULL,
                status TEXT NOT NULL,
                compliance_score INTEGER NOT NULL,
                attempt INTEGER NOT NULL DEFAULT 1,
                image_url TEXT,
                escalated INTEGER NOT NULL DEFAULT 0,
                escalation_ref TEXT,
                escalation_target TEXT,
                escalation_remarks TEXT,
                escalated_at TEXT,
                report_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inspectors (
                email TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                zone TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inspector_registrations (
                reg_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT NOT NULL,
                employee_id TEXT NOT NULL,
                zone TEXT NOT NULL,
                document_path TEXT,
                status TEXT NOT NULL DEFAULT 'PENDING_VERIFICATION'
            )
            """
        )
        for email, pwd, full_name, zone in SEEDED_INSPECTORS:
            existing = conn.execute(
                "SELECT email, password_hash FROM inspectors WHERE email = ?",
                (email.lower(),),
            ).fetchone()
            if not existing:
                conn.execute(
                    """
                    INSERT INTO inspectors (email, password_hash, full_name, zone, is_active)
                    VALUES (?, ?, ?, ?, 1)
                    """,
                    (email.lower(), _hash_password(pwd), full_name, zone),
                )
            elif not existing["password_hash"].startswith("$2"):
                # Upgrade legacy SHA-256 hashes to bcrypt on startup
                conn.execute(
                    "UPDATE inspectors SET password_hash = ? WHERE email = ?",
                    (_hash_password(pwd), email.lower()),
                )
        conn.commit()


def verify_inspector(email: str, password: str) -> dict[str, Any] | None:
    init_db()
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        return None
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT email, password_hash, full_name, zone FROM inspectors WHERE email = ? AND is_active = 1",
            (clean_email,),
        ).fetchone()
    if not row or not _verify_password(password, row["password_hash"]):
        return None
    return {"email": row["email"], "full_name": row["full_name"], "zone": row["zone"]}


def save_registration(
    full_name: str,
    email: str,
    phone: str,
    employee_id: str,
    zone: str,
    document_path: str | None = None,
) -> dict[str, Any]:
    init_db()
    reg_id = f"REG-LM-2026-{uuid.uuid4().hex[:6].upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO inspector_registrations (
                reg_id, created_at, full_name, email, phone, employee_id, zone, document_path, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_VERIFICATION')
            """,
            (
                reg_id,
                now_iso,
                full_name.strip(),
                email.strip().lower(),
                phone.strip(),
                employee_id.strip(),
                zone.strip(),
                document_path,
            ),
        )
        conn.commit()
    return {
        "reg_id": reg_id,
        "status": "PENDING_VERIFICATION",
        "created_at": now_iso,
        "full_name": full_name.strip(),
        "email": email.strip().lower(),
    }


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    try:
        d["report_data"] = json.loads(d.pop("report_json") or "{}")
    except json.JSONDecodeError:
        d["report_data"] = {}
    d["escalated"] = bool(d["escalated"])
    return d


def save_report(payload: dict[str, Any]) -> dict[str, Any]:
    init_db()
    scan_id = payload["scan_id"]
    now_iso = datetime.now(timezone.utc).isoformat()
    case_ref = payload.get("case_ref") or f"LM-2026-{uuid.uuid4().hex[:6].upper()}"

    with _get_conn() as conn:
        existing = conn.execute(
            "SELECT escalated, escalation_ref, escalation_target, escalation_remarks, escalated_at FROM inspection_reports WHERE scan_id = ?",
            (scan_id,),
        ).fetchone()

        escalated = existing["escalated"] if existing else int(bool(payload.get("escalated", False)))
        esc_ref = existing["escalation_ref"] if existing else payload.get("escalation_ref")
        esc_target = existing["escalation_target"] if existing else payload.get("escalation_target")
        esc_remarks = existing["escalation_remarks"] if existing else payload.get("escalation_remarks")
        esc_at = existing["escalated_at"] if existing else payload.get("escalated_at")

        conn.execute(
            """
            INSERT INTO inspection_reports (
                scan_id, case_ref, created_at, officer_name, officer_zone,
                product_name, category, batch_id, declared_qty, notes,
                status, compliance_score, attempt, image_url,
                escalated, escalation_ref, escalation_target, escalation_remarks, escalated_at,
                report_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(scan_id) DO UPDATE SET
                product_name = excluded.product_name,
                category = excluded.category,
                batch_id = excluded.batch_id,
                declared_qty = excluded.declared_qty,
                notes = excluded.notes,
                status = excluded.status,
                compliance_score = excluded.compliance_score,
                attempt = excluded.attempt,
                image_url = COALESCE(excluded.image_url, inspection_reports.image_url),
                report_json = excluded.report_json
            """,
            (
                scan_id,
                case_ref,
                payload.get("created_at") or now_iso,
                payload.get("officer_name") or "Sh. Rajesh Sharma",
                payload.get("officer_zone") or "Delhi Central",
                payload.get("product_name") or "Packaged Commodity",
                payload.get("category") or "FMCG / Packaged Goods",
                payload.get("batch_id") or "BATCH-2026-REG",
                payload.get("declared_qty") or "—",
                payload.get("notes") or "",
                payload.get("status") or "NON_COMPLIANT",
                int(payload.get("compliance_score", 0)),
                int(payload.get("attempt", 1)),
                payload.get("image_url"),
                escalated,
                esc_ref,
                esc_target,
                esc_remarks,
                esc_at,
                json.dumps(payload.get("report_data") or {}),
            ),
        )
        conn.commit()
    return get_report(scan_id)  # type: ignore[return-value]


def list_reports(officer_name: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    init_db()
    with _get_conn() as conn:
        if officer_name and officer_name.strip():
            rows = conn.execute(
                "SELECT * FROM inspection_reports WHERE LOWER(officer_name) = LOWER(?) ORDER BY created_at DESC LIMIT ?",
                (officer_name.strip(), limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM inspection_reports ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_report(scan_id: str) -> dict[str, Any] | None:
    init_db()
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM inspection_reports WHERE scan_id = ?",
            (scan_id,),
        ).fetchone()
    return _row_to_dict(row) if row else None


def escalate_report(
    scan_id: str,
    target_authority: str = "Central Enforcement Cell (DoCA)",
    remarks: str = "",
) -> dict[str, Any] | None:
    init_db()
    now_iso = datetime.now(timezone.utc).isoformat()
    esc_ref = f"DoCA/LM/2026/{uuid.uuid4().hex[:6].upper()}"
    with _get_conn() as conn:
        existing = conn.execute(
            "SELECT scan_id FROM inspection_reports WHERE scan_id = ?",
            (scan_id,),
        ).fetchone()
        if not existing:
            return None
        conn.execute(
            """
            UPDATE inspection_reports
            SET escalated = 1,
                escalation_ref = ?,
                escalation_target = ?,
                escalation_remarks = ?,
                escalated_at = ?
            WHERE scan_id = ?
            """,
            (esc_ref, target_authority, remarks, now_iso, scan_id),
        )
        conn.commit()
    return get_report(scan_id)


def get_analytics(officer_name: str | None = None) -> dict[str, Any]:
    init_db()
    with _get_conn() as conn:
        if officer_name and officer_name.strip():
            rows = conn.execute(
                "SELECT product_name, category, batch_id, status, compliance_score, escalated, report_json FROM inspection_reports WHERE LOWER(officer_name) = LOWER(?)",
                (officer_name.strip(),),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT product_name, category, batch_id, status, compliance_score, escalated, report_json FROM inspection_reports"
            ).fetchall()

    total = len(rows)
    compliant = sum(1 for r in rows if r["status"] == "COMPLIANT")
    non_compliant = total - compliant
    escalated = sum(1 for r in rows if r["escalated"])
    avg_score = round(sum(r["compliance_score"] for r in rows) / total, 1) if total else 0.0

    violation_counts: dict[str, dict[str, Any]] = {}
    category_counts: dict[str, dict[str, int]] = {}
    offender_counts: dict[str, dict[str, Any]] = {}

    for r in rows:
        cat = r["category"] or "Uncategorized"
        cat_entry = category_counts.setdefault(cat, {"total": 0, "fail": 0})
        cat_entry["total"] += 1
        if r["status"] != "COMPLIANT":
            cat_entry["fail"] += 1
            key = (r["product_name"] or "").strip().lower()
            if key:
                off = offender_counts.setdefault(
                    key,
                    {"product_name": r["product_name"], "batch_id": r["batch_id"], "fail_count": 0},
                )
                off["fail_count"] += 1

        try:
            rdata = json.loads(r["report_json"] or "{}")
        except json.JSONDecodeError:
            rdata = {}
        ev = rdata.get("evaluation") or {}
        for v in ev.get("violations") or []:
            code = v.get("ruleNo") or v.get("rule_code") or "LMPC_RULE"
            title = v.get("title") or code
            entry = violation_counts.setdefault(code, {"rule_code": code, "title": title, "count": 0})
            entry["count"] += 1

    top_violations = sorted(violation_counts.values(), key=lambda x: x["count"], reverse=True)[:6]
    repeat_offenders = sorted(
        [o for o in offender_counts.values() if o["fail_count"] >= 2],
        key=lambda x: x["fail_count"],
        reverse=True,
    )[:8]

    return {
        "total_inspections": total,
        "compliant_count": compliant,
        "non_compliant_count": non_compliant,
        "escalated_count": escalated,
        "avg_score": avg_score,
        "pass_rate": round((compliant / total) * 100, 1) if total else 0.0,
        "top_violations": top_violations,
        "by_category": [
            {"category": k, **v} for k, v in sorted(category_counts.items(), key=lambda x: x[1]["total"], reverse=True)
        ],
        "repeat_offenders": repeat_offenders,
    }


def list_registrations() -> list[dict[str, Any]]:
    init_db()
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT reg_id, created_at, full_name, email, phone, employee_id, zone, document_path, status FROM inspector_registrations ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def decide_registration(reg_id: str, decision: str, initial_password: str = "Inspector@2026") -> dict[str, Any] | None:
    init_db()
    norm = decision.strip().upper()
    if norm not in {"APPROVED", "REJECTED"}:
        raise ValueError("Decision must be APPROVED or REJECTED.")
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM inspector_registrations WHERE reg_id = ?",
            (reg_id,),
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE inspector_registrations SET status = ? WHERE reg_id = ?",
            (norm, reg_id),
        )
        if norm == "APPROVED":
            conn.execute(
                """
                INSERT INTO inspectors (email, password_hash, full_name, zone, is_active)
                VALUES (?, ?, ?, ?, 1)
                ON CONFLICT(email) DO UPDATE SET
                    full_name = excluded.full_name,
                    zone = excluded.zone,
                    is_active = 1
                """,
                (row["email"].lower(), _hash_password(initial_password), f"{row['full_name']} (Inspector)", row["zone"]),
            )
        conn.commit()
        updated = conn.execute(
            "SELECT reg_id, created_at, full_name, email, phone, employee_id, zone, status FROM inspector_registrations WHERE reg_id = ?",
            (reg_id,),
        ).fetchone()
    return dict(updated) if updated else None
