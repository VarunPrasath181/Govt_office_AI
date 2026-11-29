"""Unit tests for DigiLocker simulator, verification rules, and audit logging."""

from datetime import date, timedelta
from pathlib import Path

from backend.audit import (
    AuditEntry,
    append_audit_entry,
    flag_grievance,
    generate_receipt_text,
    load_audit_entries,
)
from backend.digilocker import (
    DEMO_OTP,
    list_demo_citizens,
    request_otp,
    verify_otp_and_fetch,
)
from backend.rules import check_application


def test_digilocker_otp_and_autofill_eligible_citizen():
    citizens = list_demo_citizens()
    assert len(citizens) >= 4

    challenge = request_otp("4821")
    assert challenge is not None

    # Wrong OTP should fail
    bad_res = verify_otp_and_fetch(challenge.challenge_id, "000000", consent_given=True)
    assert not bad_res.success

    # Missing consent should fail
    no_consent = verify_otp_and_fetch(challenge.challenge_id, DEMO_OTP, consent_given=False)
    assert not no_consent.success

    # Valid OTP + consent should succeed and return autofill payload
    ok_res = verify_otp_and_fetch(challenge.challenge_id, DEMO_OTP, consent_given=True)
    assert ok_res.success
    assert ok_res.autofill_payload["name"] == "Aarav Sharma"
    assert len(ok_res.documents) == 3

    decision = check_application(ok_res.autofill_payload, digilocker_docs=ok_res.documents)
    assert decision.status == "APPROVED"


def test_digilocker_missing_document_returns_needs_info():
    challenge = request_otp("7390")
    assert challenge is not None
    res = verify_otp_and_fetch(challenge.challenge_id, DEMO_OTP, consent_given=True)
    assert res.success

    decision = check_application(res.autofill_payload, digilocker_docs=res.documents)
    assert decision.status == "NEEDS_INFO"
    assert any("Income Certificate" in r for r in decision.reasons)


def test_digilocker_ineligible_citizen_rejected():
    challenge = request_otp("1156")
    assert challenge is not None
    res = verify_otp_and_fetch(challenge.challenge_id, DEMO_OTP, consent_given=True)
    assert res.success

    decision = check_application(res.autofill_payload, digilocker_docs=res.documents)
    assert decision.status == "REJECTED"
    assert len(decision.reasons) == 2


def test_digilocker_expired_and_name_mismatch_detected():
    challenge = request_otp("6042")
    assert challenge is not None
    res = verify_otp_and_fetch(challenge.challenge_id, DEMO_OTP, consent_given=True)
    assert res.success

    decision = check_application(res.autofill_payload, digilocker_docs=res.documents)
    assert decision.status == "NEEDS_INFO"
    combined = " ".join(decision.reasons)
    assert "Expired document" in combined
    assert "Name mismatch" in combined


def test_manual_backward_compatible_check():
    decision = check_application({
        "age": 20,
        "annual_income": 100000,
        "marks_percent": 75,
        "documents": ["aadhaar", "income_certificate", "marksheet"],
    })
    assert decision.status == "APPROVED"


def test_audit_log_grievance_and_receipt(tmp_path: Path):
    log_file = tmp_path / "audit.jsonl"
    decision = check_application({
        "name": "Test User",
        "age": 20,
        "annual_income": 300000,
        "marks_percent": 75,
        "documents": ["aadhaar", "income_certificate", "marksheet"],
    })
    assert decision.status == "REJECTED"

    receipt = generate_receipt_text(
        ref_no="SCH-2026-12345",
        timestamp="28 Nov 2026, 09:30 PM",
        applicant_name="Test User",
        decision=decision,
        source="Manual",
    )
    assert "SCH-2026-12345" in receipt
    assert "REJECTED" in receipt
    assert "Receipt Hash" in receipt

    append_audit_entry(
        AuditEntry(
            ref_no="SCH-2026-12345",
            timestamp="28 Nov 2026, 09:30 PM",
            applicant_name="Test User",
            status=decision.status,
            source="Manual",
            reasons=decision.reasons,
        ),
        log_file,
    )
    assert flag_grievance("SCH-2026-12345", "Income updated recently", log_file)
    entries = load_audit_entries(log_file)
    assert len(entries) == 1
    assert entries[0].grievance_flagged is True
    assert entries[0].grievance_note == "Income updated recently"
