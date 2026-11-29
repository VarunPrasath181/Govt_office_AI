"""Eligibility and cross-document verification engine for scholarship applications."""

from dataclasses import dataclass, field
from datetime import date

from backend.digilocker import DigiLockerDocument

REQUIRED_DOCS = ["aadhaar", "income_certificate", "marksheet"]

DOC_LABELS = {
    "aadhaar": "Aadhaar Card",
    "income_certificate": "Income Certificate",
    "marksheet": "Marksheet",
}

MAX_INCOME_LIMIT = 250000
MIN_AGE = 17
MAX_AGE = 25
MIN_MARKS_PERCENT = 60

SCHEMES = {
    "scholarship": {
        "id": "scholarship",
        "name": "Scholarship Checking Scheme",
        "department": "Department of Higher Education",
        "description": "Financial assistance for meritorious students from eligible income households.",
        "criteria": [
            f"Applicant age must be between {MIN_AGE} and {MAX_AGE} years",
            f"Annual family income must not exceed ₹{MAX_INCOME_LIMIT:,}",
            f"Academic marks must be at least {MIN_MARKS_PERCENT}%",
        ],
        "required_docs": [DOC_LABELS[d] for d in REQUIRED_DOCS],
    }
}


@dataclass
class VerificationCheck:
    name: str
    passed: bool
    detail: str
    category: str  # "document" | "cross_check" | "eligibility"


@dataclass
class Decision:
    status: str  # APPROVED / REJECTED / NEEDS_INFO
    reasons: list[str] = field(default_factory=list)
    checks: list[VerificationCheck] = field(default_factory=list)
    score_summary: dict = field(default_factory=dict)


def _normalize_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _run_cross_checks(
    app: dict,
    digilocker_docs: list[DigiLockerDocument],
    today: date,
) -> list[VerificationCheck]:
    checks: list[VerificationCheck] = []
    docs_by_type = {d.doc_type: d for d in digilocker_docs}

    # 1. Issuer digital signature verification
    unsigned = [DOC_LABELS.get(d.doc_type, d.doc_type) for d in digilocker_docs if not d.verified_signature]
    if unsigned:
        checks.append(VerificationCheck(
            name="Digital signature verification",
            passed=False,
            detail=f"Unverified issuer signature on: {', '.join(unsigned)}",
            category="cross_check",
        ))
    else:
        checks.append(VerificationCheck(
            name="Digital signature verification",
            passed=True,
            detail="All fetched DigiLocker documents carry valid issuer signatures.",
            category="cross_check",
        ))

    # 2. Document expiry check
    expired = [
        f"{DOC_LABELS.get(d.doc_type, d.doc_type)} (expired {d.expiry_date.isoformat()})"
        for d in digilocker_docs
        if d.expiry_date is not None and d.expiry_date < today
    ]
    if expired:
        checks.append(VerificationCheck(
            name="Document validity & expiry",
            passed=False,
            detail=f"Expired document(s): {', '.join(expired)}. Please renew before applying.",
            category="cross_check",
        ))
    else:
        checks.append(VerificationCheck(
            name="Document validity & expiry",
            passed=True,
            detail="All time-bound certificates are currently valid.",
            category="cross_check",
        ))

    # 3. Cross-document name consistency
    applicant_name = _normalize_name(app.get("name", ""))
    doc_names = {
        DOC_LABELS.get(d.doc_type, d.doc_type): d.fields.get("name", "")
        for d in digilocker_docs
        if d.fields.get("name")
    }
    mismatched_names = [
        f"{label} ('{doc_name}')"
        for label, doc_name in doc_names.items()
        if applicant_name and _normalize_name(doc_name) != applicant_name
    ]
    if not applicant_name and len({_normalize_name(v) for v in doc_names.values()}) > 1:
        mismatched_names = [f"{label} ('{doc_name}')" for label, doc_name in doc_names.items()]

    if mismatched_names:
        checks.append(VerificationCheck(
            name="Cross-document name match",
            passed=False,
            detail=f"Name mismatch detected across documents: {', '.join(mismatched_names)}",
            category="cross_check",
        ))
    else:
        checks.append(VerificationCheck(
            name="Cross-document name match",
            passed=True,
            detail="Applicant name matches across all verified documents.",
            category="cross_check",
        ))

    # 4. Aadhaar age vs declared age consistency
    aadhaar_doc = docs_by_type.get("aadhaar")
    if aadhaar_doc and "age" in aadhaar_doc.fields:
        aadhaar_age = aadhaar_doc.fields["age"]
        if aadhaar_age != app["age"]:
            checks.append(VerificationCheck(
                name="Age vs Aadhaar record",
                passed=False,
                detail=f"Declared age ({app['age']}) does not match Aadhaar record ({aadhaar_age}).",
                category="cross_check",
            ))
        else:
            checks.append(VerificationCheck(
                name="Age vs Aadhaar record",
                passed=True,
                detail=f"Declared age ({app['age']}) matches Aadhaar record.",
                category="cross_check",
            ))

    return checks


def check_application(
    app: dict,
    digilocker_docs: list[DigiLockerDocument] | None = None,
    today: date | None = None,
) -> Decision:
    """Evaluate document completeness, cross-document checks, and eligibility rules."""
    current_date = today or date.today()
    checks: list[VerificationCheck] = []

    # 1. Document completeness
    provided_docs = set(app.get("documents", []))
    missing = [d for d in REQUIRED_DOCS if d not in provided_docs]
    for doc in REQUIRED_DOCS:
        present = doc in provided_docs
        checks.append(VerificationCheck(
            name=f"Document: {DOC_LABELS[doc]}",
            passed=present,
            detail="Provided" if present else f"Missing document: {DOC_LABELS[doc]}",
            category="document",
        ))

    if missing:
        reasons = [f"Missing document: {DOC_LABELS[d]}" for d in missing]
        return Decision(
            status="NEEDS_INFO",
            reasons=reasons,
            checks=checks,
            score_summary={
                "docs_present": len(REQUIRED_DOCS) - len(missing),
                "docs_total": len(REQUIRED_DOCS),
                "cross_checks_passed": 0,
                "cross_checks_total": 0,
                "rules_passed": 0,
                "rules_total": 3,
                "calibrated_confidence": 0.80,
            },
        )

    # 2. Cross-document verification (when DigiLocker docs are available)
    cross_checks: list[VerificationCheck] = []
    if digilocker_docs:
        cross_checks = _run_cross_checks(app, digilocker_docs, current_date)
        checks.extend(cross_checks)

    failed_cross = [c for c in cross_checks if not c.passed]

    # 3. Eligibility rules
    age_ok = MIN_AGE <= app["age"] <= MAX_AGE
    income_ok = app["annual_income"] <= MAX_INCOME_LIMIT
    marks_ok = app["marks_percent"] >= MIN_MARKS_PERCENT

    eligibility_checks = [
        VerificationCheck(
            name="Age eligibility (17–25)",
            passed=age_ok,
            detail="Age within 17–25 range." if age_ok else "Age must be between 17 and 25",
            category="eligibility",
        ),
        VerificationCheck(
            name="Income limit (<= ₹2,50,000)",
            passed=income_ok,
            detail="Annual family income within limit." if income_ok else "Annual family income exceeds ₹2,50,000",
            category="eligibility",
        ),
        VerificationCheck(
            name="Academic merit (>= 60%)",
            passed=marks_ok,
            detail="Marks meet the 60% minimum." if marks_ok else "Marks are below the 60% minimum",
            category="eligibility",
        ),
    ]
    checks.extend(eligibility_checks)

    rules_passed = sum(1 for c in eligibility_checks if c.passed)
    cross_passed = sum(1 for c in cross_checks if c.passed)
    if digilocker_docs:
        calibrated_conf = 0.97 if not failed_cross else 0.78
    else:
        calibrated_conf = 0.85
    summary = {
        "docs_present": len(REQUIRED_DOCS),
        "docs_total": len(REQUIRED_DOCS),
        "cross_checks_passed": cross_passed,
        "cross_checks_total": len(cross_checks),
        "rules_passed": rules_passed,
        "rules_total": len(eligibility_checks),
        "calibrated_confidence": calibrated_conf,
    }

    if failed_cross:
        return Decision(
            status="NEEDS_INFO",
            reasons=[c.detail for c in failed_cross],
            checks=checks,
            score_summary=summary,
        )

    failed_rules = [c.detail for c in eligibility_checks if not c.passed]
    if failed_rules:
        return Decision(
            status="REJECTED",
            reasons=failed_rules,
            checks=checks,
            score_summary=summary,
        )

    return Decision(
        status="APPROVED",
        reasons=["All eligibility rules and DigiLocker cross-checks satisfied"],
        checks=checks,
        score_summary=summary,
    )
