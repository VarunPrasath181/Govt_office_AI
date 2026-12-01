"""Unit tests for Govt Office AI 8-step workflow (DigiLocker, AI, Rules, Officer Store)."""

from pathlib import Path

from backend.ai_processor import process_documents_with_ai
from backend.audit import generate_receipt_text
from backend.config import LLMConfig
from backend.digilocker import (
    DEMO_OTP,
    list_demo_citizens,
    request_otp,
    verify_otp_and_fetch,
)
from backend.rag import (
    answer_guideline_question,
    list_available_schemes,
    retrieve_guidelines,
    save_uploaded_scheme_md,
)
from backend.rules import SCHEMES, check_application
from backend.store import (
    ApplicationRecord,
    get_application,
    load_applications,
    record_officer_decision,
    save_application,
)


def test_single_scholarship_scheme_configured():
    assert "scholarship" in SCHEMES
    assert len(SCHEMES) == 1


def test_digilocker_otp_and_autofill_eligible_citizen():
    citizens = list_demo_citizens()
    assert len(citizens) >= 4

    challenge = request_otp("4821")
    assert challenge is not None
    assert request_otp("CIT-001") is not None

    bad_res = verify_otp_and_fetch(challenge.challenge_id, "000000", consent_given=True)
    assert not bad_res.success

    no_consent = verify_otp_and_fetch(challenge.challenge_id, DEMO_OTP, consent_given=False)
    assert not no_consent.success

    ok_res = verify_otp_and_fetch(challenge.challenge_id, DEMO_OTP, consent_given=True)
    assert ok_res.success
    assert ok_res.autofill_payload["name"] == "Aarav Sharma"

    decision = check_application(ok_res.autofill_payload, digilocker_docs=ok_res.documents)
    assert decision.status == "APPROVED"


def test_digilocker_missing_expired_and_rejected_cases():
    # Missing income cert
    c2 = request_otp("7390")
    r2 = verify_otp_and_fetch(c2.challenge_id, DEMO_OTP, consent_given=True)
    d2 = check_application(r2.autofill_payload, digilocker_docs=r2.documents)
    assert d2.status == "NEEDS_INFO"

    # Ineligible (income + marks)
    c3 = request_otp("1156")
    r3 = verify_otp_and_fetch(c3.challenge_id, DEMO_OTP, consent_given=True)
    d3 = check_application(r3.autofill_payload, digilocker_docs=r3.documents)
    assert d3.status == "REJECTED"

    # Expired + name mismatch
    c4 = request_otp("6042")
    r4 = verify_otp_and_fetch(c4.challenge_id, DEMO_OTP, consent_given=True)
    d4 = check_application(r4.autofill_payload, digilocker_docs=r4.documents)
    assert d4.status == "NEEDS_INFO"


def test_ai_processor_mock_and_cloud_placeholder_fallback():
    form = {
        "name": "Aarav Sharma",
        "age": 20,
        "annual_income": 180000,
        "marks_percent": 84,
        "documents": ["aadhaar", "income_certificate", "marksheet"],
    }
    res_mock = process_documents_with_ai(form, config=LLMConfig(provider="mock"))
    assert res_mock.recommendation == "APPROVE"
    assert res_mock.used_fallback is True

    # Cloud placeholder without API key should safely fall back
    res_cloud = process_documents_with_ai(
        form,
        config=LLMConfig(provider="gemini", api_key="your-api-key-here"),
    )
    assert res_cloud.recommendation == "APPROVE"
    assert res_cloud.used_fallback is True


def test_end_to_end_officer_dashboard_and_tracking(tmp_path: Path):
    store = tmp_path / "apps.jsonl"
    form = {
        "name": "Aarav Sharma",
        "age": 20,
        "annual_income": 180000,
        "marks_percent": 84,
        "documents": ["aadhaar", "income_certificate", "marksheet"],
    }
    decision = check_application(form)
    ai_res = process_documents_with_ai(form, config=LLMConfig(provider="mock"))

    rec = ApplicationRecord(
        ref_no="SCH-2026-99999",
        submitted_at="29 Nov 2026, 07:30 PM",
        scheme_id="scholarship",
        scheme_name=SCHEMES["scholarship"]["name"],
        applicant_name="Aarav Sharma",
        source="DigiLocker",
        form_data=form,
        digilocker_docs_summary=[],
        ai_findings=ai_res.to_dict(),
        engine_decision={"status": decision.status, "reasons": decision.reasons, "checks": []},
    )
    save_application(rec, store)
    assert len(load_applications(store)) == 1

    # Step 7: Officer approves
    ok = record_officer_decision(
        "SCH-2026-99999",
        "APPROVED",
        "All DigiLocker docs verified.",
        "Officer Rao",
        store,
    )
    assert ok is True

    # Step 8: Citizen tracks status & generates receipt
    tracked = get_application("SCH-2026-99999", store)
    assert tracked is not None
    assert tracked.citizen_status == "APPROVED"
    assert tracked.decided_by == "Officer Rao"

    receipt = generate_receipt_text(
        ref_no=tracked.ref_no,
        timestamp=tracked.decided_at,
        applicant_name=tracked.applicant_name,
        decision=decision,
        source=tracked.source,
    )
    assert "SCH-2026-99999" in receipt
    assert "Receipt Hash" in receipt



def test_rag_retrieves_relevant_guideline_sections_and_answers():
    income_hits = retrieve_guidelines("annual family income limit expired certificate", top_k=2)
    assert len(income_hits) >= 1
    assert any("Section 3" in c.section_id for c in income_hits)

    qa = answer_guideline_question(
        "What is the maximum annual income?",
        config=LLMConfig(provider="mock"),
    )
    assert qa["citations"]
    assert "Section 3" in qa["answer"]

    ai_res = process_documents_with_ai(
        {
            "name": "Aarav Sharma",
            "age": 20,
            "annual_income": 180000,
            "marks_percent": 84,
            "documents": ["aadhaar", "income_certificate", "marksheet"],
        },
        config=LLMConfig(provider="mock"),
    )
    assert len(ai_res.cited_guidelines) >= 1



def test_rag_precision_filters_unrelated_sections():
    schemes = list_available_schemes()
    assert "scholarship" in schemes
    assert "senior_pension" in schemes

    income_hits = retrieve_guidelines("What is the maximum annual income?", scheme_id="scholarship", top_k=3)
    assert len(income_hits) >= 1
    assert any(h.section_id == "Section 3" for h in income_hits)


def test_dynamic_md_scheme_upload(tmp_path: Path):
    md_text = (
        "# Official Guidelines: Skill Grant\n"
        "**Scheme ID:** skill_grant\n"
        "**Scheme Name:** Youth Skill Grant\n"
        "**Issuing Authority:** Skill Dept\n"
        "**Required Documents:** aadhaar\n\n"
        "## Section 1: Eligibility\n"
        "Applicants aged 18 to 30 receive ₹10,000 training grant.\n"
    )
    meta = save_uploaded_scheme_md("skill_grant.md", md_text, knowledge_dir=tmp_path)
    assert meta["id"] == "skill_grant"
    hits = retrieve_guidelines("training grant age", scheme_id="skill_grant", knowledge_dir=tmp_path)
    assert len(hits) == 1
    assert hits[0].scheme_id == "skill_grant"


def test_systemone_uses_d1_decision_directly(monkeypatch):
    monkeypatch.setattr(
        "backend.ai_processor._call_systemone",
        lambda state, cfg: {
            "answers": {
                "documents_complete": {"choice": "complete", "probability": 0.99},
                "documents_valid": {"choice": "valid", "probability": 0.98},
                "name_consistent": {"choice": "consistent", "probability": 0.95},
                "eligibility_met": {"choice": "ineligible", "probability": 0.90},
                "decision": {"choice": "REJECT", "probability": 0.88},
            }
        },
    )
    res = process_documents_with_ai(
        {
            "name": "Age Edge Applicant",
            "age": 16,
            "annual_income": 100000,
            "marks_percent": 80,
            "documents": ["aadhaar", "income_certificate", "marksheet"],
        },
        config=LLMConfig(provider="systemone", model="d1:3b"),
    )
    assert res.recommendation == "REJECT"
    assert res.confidence == 0.88
    assert len(res.checks) == 4
    assert res.used_fallback is False
