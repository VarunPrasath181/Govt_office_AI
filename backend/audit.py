"""Audit logging, grievance flagging, and downloadable receipt generation."""

from dataclasses import asdict, dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path

from backend.rules import Decision


@dataclass
class AuditEntry:
    ref_no: str
    timestamp: str
    applicant_name: str
    status: str
    source: str  # "DigiLocker" | "Manual"
    reasons: list[str]
    grievance_note: str = ""
    grievance_flagged: bool = False


def compute_verification_hash(ref_no: str, applicant_name: str, status: str, timestamp: str) -> str:
    """Return a short tamper-evident SHA-256 digest for the verification receipt."""
    payload = f"{ref_no}|{applicant_name}|{status}|{timestamp}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16].upper()


def generate_receipt_text(
    ref_no: str,
    timestamp: str,
    applicant_name: str,
    decision: Decision,
    source: str,
) -> str:
    """Format a plain-text official-style verification receipt for the citizen."""
    digest = compute_verification_hash(ref_no, applicant_name, decision.status, timestamp)
    lines = [
        "============================================================",
        "        SCHOLARSHIP PORTAL - VERIFICATION RECEIPT",
        "============================================================",
        f"Reference No   : {ref_no}",
        f"Timestamp      : {timestamp}",
        f"Applicant Name : {applicant_name}",
        f"Data Source    : {source}",
        f"Decision       : {decision.status}",
        f"Receipt Hash   : {digest}",
        "------------------------------------------------------------",
        "Checks Breakdown:",
    ]
    for chk in decision.checks:
        mark = "PASS" if chk.passed else "FAIL"
        lines.append(f"  [{mark}] {chk.name}: {chk.detail}")
    lines.append("------------------------------------------------------------")
    lines.append("Decision Summary:")
    for reason in decision.reasons:
        lines.append(f"  - {reason}")
    lines.append("============================================================")
    return "\n".join(lines)


def append_audit_entry(entry: AuditEntry, log_path: Path) -> None:
    """Append an audit entry as a JSON line to log_path."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")


def load_audit_entries(log_path: Path) -> list[AuditEntry]:
    """Load all audit entries from log_path (newest first)."""
    if not log_path.exists():
        return []
    entries: list[AuditEntry] = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        data = json.loads(line)
        entries.append(AuditEntry(**data))
    return list(reversed(entries))


def flag_grievance(ref_no: str, note: str, log_path: Path) -> bool:
    """Mark an existing audit entry with a citizen grievance / officer review note."""
    if not log_path.exists():
        return False
    updated = False
    rows: list[str] = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        data = json.loads(line)
        if data.get("ref_no") == ref_no:
            data["grievance_flagged"] = True
            data["grievance_note"] = note.strip()
            updated = True
        rows.append(json.dumps(data, ensure_ascii=False))
    if updated:
        log_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return updated
