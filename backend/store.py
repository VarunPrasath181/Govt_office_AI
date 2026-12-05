"""Application persistence for Steps 6-8 (Officer Dashboard & Citizen Tracking)."""

from dataclasses import asdict, dataclass, field
from datetime import datetime
import json
from pathlib import Path


@dataclass
class ApplicationRecord:
    ref_no: str
    submitted_at: str
    scheme_id: str
    scheme_name: str
    applicant_name: str
    source: str                      # "DigiLocker" | "Manual"
    form_data: dict
    digilocker_docs_summary: list[dict]
    ai_findings: dict
    engine_decision: dict
    citizen_status: str = "PENDING_OFFICER_REVIEW"  # PENDING_OFFICER_REVIEW | APPROVED | REJECTED | NEEDS_INFO
    officer_remarks: str = ""
    decided_by: str = ""
    decided_at: str = ""
    decision_history: list[dict] = field(default_factory=list)
    timeline: list[dict] = field(default_factory=list)
    document_refs: list[dict] = field(default_factory=list)
    guideline_version: str = ""


def _now() -> str:
    return datetime.now().strftime("%d %b %Y, %I:%M %p")


def _ensure_workflow_fields(data: dict) -> dict:
    data.setdefault("decision_history", [])
    data.setdefault("timeline", [])
    data.setdefault("document_refs", [])
    data.setdefault("guideline_version", "")
    if not data["timeline"]:
        data["timeline"] = [{
            "event": "SUBMITTED",
            "timestamp": data.get("submitted_at", ""),
            "details": "Application submitted for officer review.",
        }]
    return data


def find_duplicate_application(
    applicant_name: str,
    scheme_id: str,
    form_data: dict,
    store_path: Path,
) -> ApplicationRecord | None:
    """Find an open application for the same applicant, scheme and submitted data."""
    name = " ".join(applicant_name.lower().split())
    for rec in load_applications(store_path):
        if rec.scheme_id != scheme_id:
            continue
        if " ".join(rec.applicant_name.lower().split()) != name:
            continue
        if rec.citizen_status in ("APPROVED", "REJECTED"):
            continue
        if rec.form_data == form_data:
            return rec
    return None


def save_application_document(
    store_path: Path,
    ref_no: str,
    document_key: str,
    original_filename: str,
    data: bytes,
) -> dict:
    """Store an original uploaded document outside the JSONL application record."""
    safe_ref = "".join(ch for ch in ref_no if ch.isalnum() or ch in "-_")
    safe_key = "".join(ch for ch in document_key if ch.isalnum() or ch in "-_")
    safe_name = Path(original_filename).name
    document_dir = store_path.parent / "application_documents" / safe_ref
    document_dir.mkdir(parents=True, exist_ok=True)
    destination = document_dir / f"{safe_key}_{safe_name}"
    destination.write_bytes(data)
    return {
        "document_key": document_key,
        "original_filename": safe_name,
        "stored_path": str(destination),
        "uploaded_at": _now(),
        "size_bytes": len(data),
    }


def save_application(record: ApplicationRecord, store_path: Path) -> None:
    """Append a newly submitted application to the JSONL store."""
    store_path.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(record)
    data = _ensure_workflow_fields(data)
    with store_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(data, ensure_ascii=False) + "\n")


def load_applications(store_path: Path) -> list[ApplicationRecord]:
    """Load all applications (newest first)."""
    if not store_path.exists():
        return []
    records: list[ApplicationRecord] = []
    for line in store_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        data = _ensure_workflow_fields(json.loads(line))
        records.append(ApplicationRecord(**data))
    return list(reversed(records))


def get_application(ref_no: str, store_path: Path) -> ApplicationRecord | None:
    """Find a single application by reference number."""
    target = ref_no.strip().upper()
    for rec in load_applications(store_path):
        if rec.ref_no.upper() == target:
            return rec
    return None


def record_officer_decision(
    ref_no: str,
    decision_status: str,
    remarks: str,
    officer_name: str,
    store_path: Path,
) -> bool:
    """Step 7: Officer approves, rejects, or requests additional info."""
    if decision_status not in ("APPROVED", "REJECTED", "NEEDS_INFO"):
        raise ValueError(f"Invalid officer decision status: {decision_status}")
    if not store_path.exists():
        return False

    updated = False
    rows: list[str] = []
    now_str = _now()
    for line in store_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        data = json.loads(line)
        if data.get("ref_no", "").upper() == ref_no.strip().upper():
            data = _ensure_workflow_fields(data)
            previous_status = data.get("citizen_status", "PENDING_OFFICER_REVIEW")
            data["citizen_status"] = decision_status
            data["officer_remarks"] = remarks.strip()
            data["decided_by"] = officer_name.strip() or "District Nodal Officer"
            data["decided_at"] = now_str
            data["decision_history"].append({
                "previous_status": previous_status,
                "status": decision_status,
                "remarks": remarks.strip(),
                "officer": data["decided_by"],
                "timestamp": now_str,
            })
            event = {
                "APPROVED": "APPROVED",
                "REJECTED": "REJECTED",
                "NEEDS_INFO": "INFORMATION_REQUESTED",
            }[decision_status]
            data["timeline"].append({
                "event": event,
                "timestamp": now_str,
                "details": remarks.strip(),
            })
            updated = True
        rows.append(json.dumps(data, ensure_ascii=False))

    if updated:
        store_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return updated


def resubmit_application(
    ref_no: str,
    store_path: Path,
    citizen_notes: str,
    document_refs: list[dict] | None = None,
) -> bool:
    """Return a clarification application to the officer review queue."""
    if not store_path.exists():
        return False

    updated = False
    rows: list[str] = []
    now_str = _now()
    for line in store_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        data = json.loads(line)
        if data.get("ref_no", "").upper() == ref_no.strip().upper():
            data = _ensure_workflow_fields(data)
            if data["citizen_status"] != "NEEDS_INFO":
                rows.append(json.dumps(data, ensure_ascii=False))
                continue
            data["citizen_status"] = "PENDING_OFFICER_REVIEW"
            data["officer_remarks"] = ""
            data["decided_by"] = ""
            data["decided_at"] = ""
            data["document_refs"].extend(document_refs or [])
            data["timeline"].append({
                "event": "RESUBMITTED",
                "timestamp": now_str,
                "details": citizen_notes.strip() or "Citizen resubmitted requested information.",
            })
            updated = True
        rows.append(json.dumps(data, ensure_ascii=False))

    if updated:
        store_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return updated
