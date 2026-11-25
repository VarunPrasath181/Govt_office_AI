"""Every domain, scheme, document and eligibility rule lives here as plain data.
To add a scheme, copy an entry from SCHEMES and edit it. No other file needs to change."""

DOMAINS = {
    "education": {"icon": "🎓", "title": "Education & Scholarships",
                  "desc": "Scholarships, fee support and education grants for students."},
    "health": {"icon": "🏥", "title": "Medical & Health",
               "desc": "Treatment assistance and health support for families."},
    "finance": {"icon": "💰", "title": "Finance & Subsidies",
                "desc": "Pensions, loans and subsidies for citizens and small businesses."},
    "citizen": {"icon": "🧾", "title": "Citizen Services (G2C)",
                "desc": "Everyday certificates and services delivered to citizens."},
    "identity": {"icon": "🪪", "title": "Identity Services",
                 "desc": "Verify your identity once and reuse it across services."},
    "regulatory": {"icon": "📜", "title": "Regulatory & Licences",
                   "desc": "Business licences, permits and compliance documentation."},
}

# "provides" = details the system can read automatically from that document
DOCS = {
    "aadhaar": {"label": "Aadhaar Card", "provides": ["name", "age"]},
    "income_certificate": {"label": "Income Certificate", "provides": ["income"]},
    "marksheet": {"label": "Marksheet", "provides": ["marks"]},
    "medical_estimate": {"label": "Hospital Treatment Estimate", "provides": []},
    "business_plan": {"label": "Business Plan", "provides": []},
    "bank_statement": {"label": "Bank Statement", "provides": []},
    "address_proof": {"label": "Address Proof", "provides": []},
    "premises_proof": {"label": "Premises Ownership / Rent Proof", "provides": []},
    "photo": {"label": "Passport-size Photograph", "provides": []},
}


def num(key, label, lo, hi, default, step=1):
    return {"key": key, "label": label, "type": "number",
            "min": lo, "max": hi, "default": default, "step": step}


def pick(key, label, options):
    return {"key": key, "label": label, "type": "select", "options": options}


def rule(field, op, value, msg):
    return {"field": field, "op": op, "value": value, "msg": msg}


INCOME = num("income", "Annual family income (₹)", 0, 10_000_000, 0, 10000)

SCHEMES = {
    "merit-scholarship": {
        "domain": "education", "code": "SCH",
        "title": "Merit Scholarship for Undergraduates",
        "summary": "Yearly support for high-scoring students from low-income families.",
        "benefit": "₹50,000 per year",
        "docs": ["aadhaar", "income_certificate", "marksheet"],
        "fields": [num("age", "Age", 10, 60, 20), INCOME,
                   num("marks", "Marks (%)", 0.0, 100.0, 70.0, 0.1)],
        "rules": [
            rule("age", "between", [17, 25], "Age must be between 17 and 25"),
            rule("income", "<=", 250000, "Annual family income must not exceed ₹2,50,000"),
            rule("marks", ">=", 60, "Marks must be at least 60%"),
        ],
    },
    "medical-assistance": {
        "domain": "health", "code": "MED",
        "title": "Medical Assistance for Low-Income Families",
        "summary": "Financial help towards costly treatment at empanelled hospitals.",
        "benefit": "Up to ₹2,00,000 per treatment",
        "docs": ["aadhaar", "income_certificate", "medical_estimate"],
        "fields": [INCOME,
                   num("treatment_cost", "Estimated treatment cost (₹)", 0, 10_000_000, 0, 5000),
                   pick("empanelled", "Is the hospital empanelled with the government?", ["Yes", "No"])],
        "rules": [
            rule("income", "<=", 300000, "Annual family income must not exceed ₹3,00,000"),
            rule("treatment_cost", ">=", 50000, "Treatment cost must be at least ₹50,000"),
            rule("empanelled", "==", "Yes", "Hospital must be empanelled with the government"),
        ],
    },
    "old-age-pension": {
        "domain": "finance", "code": "PEN",
        "title": "Old-Age Pension",
        "summary": "Monthly pension for senior citizens with low income.",
        "benefit": "₹3,000 per month",
        "docs": ["aadhaar", "income_certificate"],
        "fields": [num("age", "Age", 10, 110, 65), INCOME],
        "rules": [
            rule("age", ">=", 60, "Age must be 60 or above"),
            rule("income", "<=", 150000, "Annual income must not exceed ₹1,50,000"),
        ],
    },
    "business-loan": {
        "domain": "finance", "code": "BIZ",
        "title": "Small Business Loan Subsidy",
        "summary": "Interest subsidy for first-time small business owners.",
        "benefit": "25% subsidy on loans up to ₹10,00,000",
        "docs": ["aadhaar", "business_plan", "bank_statement"],
        "fields": [num("age", "Age", 18, 70, 30), INCOME,
                   pick("defaulter", "Any existing loan default?", ["No", "Yes"])],
        "rules": [
            rule("age", "between", [21, 55], "Age must be between 21 and 55"),
            rule("income", "<=", 800000, "Annual income must not exceed ₹8,00,000"),
            rule("defaulter", "==", "No", "Applicants with an existing loan default are not eligible"),
        ],
    },
    "domicile-certificate": {
        "domain": "citizen", "code": "DOM",
        "title": "Domicile Certificate",
        "summary": "Official proof that you are a resident of the state.",
        "benefit": "Valid proof of residence",
        "docs": ["aadhaar", "address_proof"],
        "fields": [num("years", "Years of continuous residence", 0, 100, 0)],
        "rules": [rule("years", ">=", 5, "At least 5 years of continuous residence is required")],
    },
    "citizen-digital-id": {
        "domain": "identity", "code": "UID",
        "title": "Citizen Digital ID",
        "summary": "Verify once and reuse your identity across every government service.",
        "benefit": "One verified ID for all schemes",
        "docs": ["aadhaar", "photo"],
        "fields": [num("age", "Age", 5, 110, 20)],
        "rules": [rule("age", ">=", 18, "Applicant must be 18 or older")],
    },
    "shop-licence": {
        "domain": "regulatory", "code": "LIC",
        "title": "Shop & Establishment Licence",
        "summary": "Licence to run a shop or small establishment.",
        "benefit": "Licence valid for 3 years",
        "docs": ["aadhaar", "premises_proof"],
        "fields": [num("employees", "Number of employees", 0, 10000, 1),
                   pick("premises", "Type of premises", ["Commercial", "Mixed use", "Residential"])],
        "rules": [
            rule("employees", "<=", 100, "More than 100 employees needs a factory licence instead"),
            rule("premises", "in", ["Commercial", "Mixed use"], "Premises must be commercial or mixed-use"),
        ],
    },
}