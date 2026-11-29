"""Simulated DigiLocker / API Setu client for hackathon prototype.

Provides realistic citizen profiles, OTP + consent flow, and signed
e-document payloads used to autofill and cross-verify applications.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
import uuid


DEMO_OTP = "123456"


@dataclass
class DigiLockerDocument:
    doc_type: str
    issuer: str
    doc_number: str
    issued_date: date
    expiry_date: date | None
    verified_signature: bool
    fields: dict = field(default_factory=dict)


@dataclass
class OtpChallenge:
    challenge_id: str
    citizen_id: str
    masked_destination: str
    demo_otp: str = DEMO_OTP


@dataclass
class DigiLockerFetchResult:
    success: bool
    message: str
    citizen_name: str = ""
    autofill_payload: dict = field(default_factory=dict)
    documents: list[DigiLockerDocument] = field(default_factory=list)


def _today() -> date:
    return date.today()


def _build_demo_citizens() -> list[dict]:
    today = _today()
    return [
        {
            "citizen_id": "CIT-001",
            "aadhaar_last4": "4821",
            "mobile": "9876543210",
            "name": "Aarav Sharma",
            "scenario": "Eligible — All DigiLocker docs valid",
            "dob": date(today.year - 20, today.month, min(today.day, 28)),
            "age": 20,
            "annual_income": 180000,
            "marks_percent": 84,
            "documents": [
                DigiLockerDocument(
                    doc_type="aadhaar",
                    issuer="UIDAI",
                    doc_number="XXXX-XXXX-4821",
                    issued_date=today - timedelta(days=1200),
                    expiry_date=None,
                    verified_signature=True,
                    fields={"name": "Aarav Sharma", "age": 20},
                ),
                DigiLockerDocument(
                    doc_type="income_certificate",
                    issuer="State Revenue Dept",
                    doc_number="INC/2026/004821",
                    issued_date=today - timedelta(days=60),
                    expiry_date=today + timedelta(days=305),
                    verified_signature=True,
                    fields={"name": "Aarav Sharma", "annual_income": 180000},
                ),
                DigiLockerDocument(
                    doc_type="marksheet",
                    issuer="CBSE DigiLocker",
                    doc_number="CBSE-2025-88412",
                    issued_date=today - timedelta(days=200),
                    expiry_date=None,
                    verified_signature=True,
                    fields={"name": "Aarav Sharma", "marks_percent": 84},
                ),
            ],
        },
        {
            "citizen_id": "CIT-002",
            "aadhaar_last4": "7390",
            "mobile": "9811223344",
            "name": "Priya Nair",
            "scenario": "Missing Income Certificate in DigiLocker",
            "dob": date(today.year - 19, today.month, min(today.day, 28)),
            "age": 19,
            "annual_income": 0,
            "marks_percent": 91,
            "documents": [
                DigiLockerDocument(
                    doc_type="aadhaar",
                    issuer="UIDAI",
                    doc_number="XXXX-XXXX-7390",
                    issued_date=today - timedelta(days=900),
                    expiry_date=None,
                    verified_signature=True,
                    fields={"name": "Priya Nair", "age": 19},
                ),
                DigiLockerDocument(
                    doc_type="marksheet",
                    issuer="Kerala HSE Board",
                    doc_number="KL-2025-55190",
                    issued_date=today - timedelta(days=180),
                    expiry_date=None,
                    verified_signature=True,
                    fields={"name": "Priya Nair", "marks_percent": 91},
                ),
            ],
        },
        {
            "citizen_id": "CIT-003",
            "aadhaar_last4": "1156",
            "mobile": "9900112233",
            "name": "Rohan Verma",
            "scenario": "Ineligible — Income above limit & Marks below 60%",
            "dob": date(today.year - 21, today.month, min(today.day, 28)),
            "age": 21,
            "annual_income": 420000,
            "marks_percent": 54,
            "documents": [
                DigiLockerDocument(
                    doc_type="aadhaar",
                    issuer="UIDAI",
                    doc_number="XXXX-XXXX-1156",
                    issued_date=today - timedelta(days=1500),
                    expiry_date=None,
                    verified_signature=True,
                    fields={"name": "Rohan Verma", "age": 21},
                ),
                DigiLockerDocument(
                    doc_type="income_certificate",
                    issuer="UP e-District",
                    doc_number="INC/2026/011560",
                    issued_date=today - timedelta(days=30),
                    expiry_date=today + timedelta(days=335),
                    verified_signature=True,
                    fields={"name": "Rohan Verma", "annual_income": 420000},
                ),
                DigiLockerDocument(
                    doc_type="marksheet",
                    issuer="UP Board",
                    doc_number="UPB-2024-99321",
                    issued_date=today - timedelta(days=400),
                    expiry_date=None,
                    verified_signature=True,
                    fields={"name": "Rohan Verma", "marks_percent": 54},
                ),
            ],
        },
        {
            "citizen_id": "CIT-004",
            "aadhaar_last4": "6042",
            "mobile": "9765432109",
            "name": "Ananya Das",
            "scenario": "Discrepancy — Expired Income Cert & Name mismatch",
            "dob": date(today.year - 20, today.month, min(today.day, 28)),
            "age": 20,
            "annual_income": 150000,
            "marks_percent": 78,
            "documents": [
                DigiLockerDocument(
                    doc_type="aadhaar",
                    issuer="UIDAI",
                    doc_number="XXXX-XXXX-6042",
                    issued_date=today - timedelta(days=1100),
                    expiry_date=None,
                    verified_signature=True,
                    fields={"name": "Ananya Das", "age": 20},
                ),
                DigiLockerDocument(
                    doc_type="income_certificate",
                    issuer="WB e-District",
                    doc_number="INC/2024/006042",
                    issued_date=today - timedelta(days=420),
                    expiry_date=today - timedelta(days=55),
                    verified_signature=True,
                    fields={"name": "Ananya Das", "annual_income": 150000},
                ),
                DigiLockerDocument(
                    doc_type="marksheet",
                    issuer="WBCHSE",
                    doc_number="WB-2025-60421",
                    issued_date=today - timedelta(days=210),
                    expiry_date=None,
                    verified_signature=True,
                    fields={"name": "Ananya D.", "marks_percent": 78},
                ),
            ],
        },
    ]


_ACTIVE_CHALLENGES: dict[str, dict] = {}


def list_demo_citizens() -> list[dict]:
    """Return lightweight metadata for demo citizen profiles."""
    return [
        {
            "citizen_id": c["citizen_id"],
            "name": c["name"],
            "aadhaar_last4": c["aadhaar_last4"],
            "mobile": c["mobile"],
            "scenario": c["scenario"],
        }
        for c in _build_demo_citizens()
    ]


def _find_citizen(identifier: str) -> dict | None:
    raw = identifier.strip().upper()
    cleaned = raw.replace("-", "").replace(" ", "")
    if not cleaned:
        return None
    for citizen in _build_demo_citizens():
        if (
            raw == citizen["citizen_id"]
            or cleaned == citizen["citizen_id"].replace("-", "")
            or cleaned == citizen["mobile"]
            or cleaned == citizen["aadhaar_last4"]
            or (len(cleaned) == 12 and cleaned.endswith(citizen["aadhaar_last4"]))
        ):
            return citizen
    return None


def request_otp(identifier: str) -> OtpChallenge | None:
    """Initiate a simulated DigiLocker OTP challenge for a citizen identifier."""
    citizen = _find_citizen(identifier)
    if citizen is None:
        return None
    challenge_id = str(uuid.uuid4())
    _ACTIVE_CHALLENGES[challenge_id] = citizen
    masked_mobile = f"XXXXXX{citizen['mobile'][-4:]}"
    return OtpChallenge(
        challenge_id=challenge_id,
        citizen_id=citizen["citizen_id"],
        masked_destination=masked_mobile,
    )


def verify_otp_and_fetch(
    challenge_id: str,
    otp: str,
    consent_given: bool,
) -> DigiLockerFetchResult:
    """Verify OTP and citizen consent, then return autofill data and e-documents."""
    if not consent_given:
        return DigiLockerFetchResult(
            success=False,
            message="Citizen consent is required to fetch documents from DigiLocker.",
        )
    citizen = _ACTIVE_CHALLENGES.get(challenge_id)
    if citizen is None:
        return DigiLockerFetchResult(
            success=False,
            message="OTP session expired or invalid. Please request a new OTP.",
        )
    if otp.strip() != DEMO_OTP:
        return DigiLockerFetchResult(
            success=False,
            message=f"Invalid OTP. For this demo, enter {DEMO_OTP}.",
        )

    _ACTIVE_CHALLENGES.pop(challenge_id, None)
    docs: list[DigiLockerDocument] = citizen["documents"]
    autofill_payload = {
        "name": citizen["name"],
        "age": citizen["age"],
        "annual_income": citizen["annual_income"],
        "marks_percent": citizen["marks_percent"],
        "documents": [d.doc_type for d in docs],
    }
    return DigiLockerFetchResult(
        success=True,
        message=f"Fetched {len(docs)} verified document(s) from DigiLocker.",
        citizen_name=citizen["name"],
        autofill_payload=autofill_payload,
        documents=docs,
    )
