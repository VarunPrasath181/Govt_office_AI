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


def save_application(record: ApplicationRecord, store_path: Path) -> None:
    """Append a newly submitted application to the JSONL store."""
    store_path.parent.mkdir(parents=True, exist_ok=True)
    with store_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")


def load_applications(store_path: Path) -> list[ApplicationRecord]:
    """Load all applications (newest first)."""
    if not store_path.exists():
        return []
    records: list[ApplicationRecord] = []
    for line in store_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        records.append(ApplicationRecord(**json.loads(line)))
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
    now_str = datetime.now().strftime("%d %b %Y, %I:%M %p")
    for line in store_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        data = json.loads(line)
        if data.get("ref_no", "").upper() == ref_no.strip().upper():
            data["citizen_status"] = decision_status
            data["officer_remarks"] = remarks.strip()
            data["decided_by"] = officer_name.strip() or "District Nodal Officer"
            data["decided_at"] = now_str
            updated = True
        rows.append(json.dumps(data, ensure_ascii=False))

    if updated:
        store_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return updated
