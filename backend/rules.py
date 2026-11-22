from dataclasses import dataclass, field

REQUIRED_DOCS = ["aadhaar", "income_certificate", "marksheet"]

DOC_LABELS = {
    "aadhaar": "Aadhaar Card",
    "income_certificate": "Income Certificate",
    "marksheet": "Marksheet",
}

@dataclass
class Decision:
    status: str                      # APPROVED / REJECTED / NEEDS_INFO
    reasons: list = field(default_factory=list)

def check_application(app: dict) -> Decision:
    # 1. Check that all documents are present
    missing = [d for d in REQUIRED_DOCS if d not in app["documents"]]
    if missing:
        return Decision("NEEDS_INFO", [f"Missing document: {DOC_LABELS[d]}" for d in missing])

    # 2. Check the eligibility rules
    reasons = []
    if not (17 <= app["age"] <= 25):
        reasons.append("Age must be between 17 and 25")
    if app["annual_income"] > 250000:
        reasons.append("Annual family income exceeds ₹2,50,000")
    if app["marks_percent"] < 60:
        reasons.append("Marks are below the 60% minimum")

    if reasons:
        return Decision("REJECTED", reasons)
    return Decision("APPROVED", ["All eligibility rules satisfied"])