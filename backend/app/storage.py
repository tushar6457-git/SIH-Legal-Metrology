from __future__ import annotations

import hashlib
import json
import random
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path("backend/data/inspections.db")

SEEDED_INSPECTORS = [
    ("rishuraj1223334@gmail.com", "ZXCVBNM", "Rishuraj (Inspector)", "Delhi — Central Enforcement Zone"),
    ("tushar6457@gmail.com", "ASDFGHJKL", "Tushar (Inspector)", "Maharashtra — Zone 1 (Mumbai HQ)"),
    ("tester101@gmail.com", "tester101", "Tester 101 (Inspector)", "Karnataka — Bengaluru Urban Zone"),
]


def _hash_password(password: str) -> str:
    return hashlib.sha256(f"lmpc_salt_2026:{password}".encode("utf-8")).hexdigest()


def _get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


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
            conn.execute(
                """
                INSERT INTO inspectors (email, password_hash, full_name, zone, is_active)
                VALUES (?, ?, ?, ?, 1)
                ON CONFLICT(email) DO UPDATE SET
                    password_hash = excluded.password_hash,
                    full_name = excluded.full_name,
                    zone = excluded.zone,
                    is_active = 1
                """,
                (email.lower(), _hash_password(pwd), full_name, zone),
            )
        conn.commit()


def verify_inspector(email: str, password: str) -> dict[str, Any] | None:
    init_db()
    clean_email = (email or "").strip().lower()
    pwd_hash = _hash_password(password or "")
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT email, full_name, zone FROM inspectors WHERE email = ? AND password_hash = ? AND is_active = 1",
            (clean_email, pwd_hash),
        ).fetchone()
    return dict(row) if row else None


def save_registration(
    full_name: str,
    email: str,
    phone: str,
    employee_id: str,
    zone: str,
    document_path: str | None = None,
) -> dict[str, Any]:
    init_db()
    reg_id = f"REG-LM-2026-{random.randint(10000, 99999)}"
    now_iso = datetime.now(timezone.utc).isoformat()
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO inspector_registrations (
                reg_id, created_at, full_name, email, phone, employee_id, zone, document_path, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_VERIFICATION')
            """,
            (reg_id, now_iso, full_name.strip(), email.strip().lower(), phone.strip(), employee_id.strip(), zone.strip(), document_path),
        )
        conn.commit()
    return {
        "reg_id": reg_id,
        "status": "PENDING_VERIFICATION",
        "created_at": now_iso,
        "full_name": full_name.strip(),
        "email": email.strip().lower(),
    }


def save_report(payload: dict[str, Any]) -> dict[str, Any]:
    init_db()
    scan_id = payload["scan_id"]
    now_iso = datetime.now(timezone.utc).isoformat()
    case_ref = payload.get("case_ref") or f"LM-2026-{random.randint(10000, 99999)}"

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
            conn.execute(
                """
                INSERT INTO inspectors (email, password_hash, full_name, zone, is_active)
                VALUES (?, ?, ?, ?, 1)
                ON CONFLICT(email) DO UPDATE SET
                    password_hash = excluded.password_hash,
                    full_name = excluded.full_name,
                    zone = excluded.zone,
                    is_active = 1
                """,
                (email.lower(), _hash_password(pwd), full_name, zone),
            )
        conn.commit()


def verify_inspector(email: str, password: str) -> dict[str, Any] | None:
    init_db()
    clean_email = (email or "").strip().lower()
    pwd_hash = _hash_password(password or "")
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT email, full_name, zone FROM inspectors WHERE email = ? AND password_hash = ? AND is_active = 1",
            (clean_email, pwd_hash),
        ).fetchone()
    return dict(row) if row else None


def save_registration(
    full_name: str,
    email: str,
    phone: str,
    employee_id: str,
    zone: str,
    document_path: str | None = None,
) -> dict[str, Any]:
    init_db()
    reg_id = f"REG-LM-2026-{random.randint(10000, 99999)}"
    now_iso = datetime.now(timezone.utc).isoformat()
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO inspector_registrations (
                reg_id, created_at, full_name, email, phone, employee_id, zone, document_path, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_VERIFICATION')
            """,
            (reg_id, now_iso, full_name.strip(), email.strip().lower(), phone.strip(), employee_id.strip(), zone.strip(), document_path),
        )
        conn.commit()
    return {
        "reg_id": reg_id,
        "status": "PENDING_VERIFICATION",
        "created_at": now_iso,
        "full_name": full_name.strip(),
        "email": email.strip().lower(),
    }
    return get_report(scan_id)  # type: ignore[return-value]


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    try:
        d["report_data"] = json.loads(d.pop("report_json") or "{}")
    except json.JSONDecodeError:
        d["report_data"] = {}
    d["escalated"] = bool(d["escalated"])
    return d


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
    esc_ref = f"DoCA/LM/2026/{random.randint(10000, 99999)}"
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
            conn.execute(
                """
                INSERT INTO inspectors (email, password_hash, full_name, zone, is_active)
                VALUES (?, ?, ?, ?, 1)
                ON CONFLICT(email) DO UPDATE SET
                    password_hash = excluded.password_hash,
                    full_name = excluded.full_name,
                    zone = excluded.zone,
                    is_active = 1
                """,
                (email.lower(), _hash_password(pwd), full_name, zone),
            )
        conn.commit()


def verify_inspector(email: str, password: str) -> dict[str, Any] | None:
    init_db()
    clean_email = (email or "").strip().lower()
    pwd_hash = _hash_password(password or "")
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT email, full_name, zone FROM inspectors WHERE email = ? AND password_hash = ? AND is_active = 1",
            (clean_email, pwd_hash),
        ).fetchone()
    return dict(row) if row else None


def save_registration(
    full_name: str,
    email: str,
    phone: str,
    employee_id: str,
    zone: str,
    document_path: str | None = None,
) -> dict[str, Any]:
    init_db()
    reg_id = f"REG-LM-2026-{random.randint(10000, 99999)}"
    now_iso = datetime.now(timezone.utc).isoformat()
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO inspector_registrations (
                reg_id, created_at, full_name, email, phone, employee_id, zone, document_path, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_VERIFICATION')
            """,
            (reg_id, now_iso, full_name.strip(), email.strip().lower(), phone.strip(), employee_id.strip(), zone.strip(), document_path),
        )
        conn.commit()
    return {
        "reg_id": reg_id,
        "status": "PENDING_VERIFICATION",
        "created_at": now_iso,
        "full_name": full_name.strip(),
        "email": email.strip().lower(),
    }
    return get_report(scan_id)
