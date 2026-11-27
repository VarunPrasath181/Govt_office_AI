"""Every domain, scheme, document and eligibility rule lives here as plain data.
To add a scheme, copy an entry from SCHEMES and edit it. No other file needs to change."""

DOMAINS = {
    "education": {"icon": "🎓", "title": "Education & Scholarships",
                  "desc": "Scholarships, fee support and education grants for students.",
                  "govt_action": "The government provides school and higher-education scholarships, digital application and verification portals, and direct bank transfers to eligible students."},
    "health": {"icon": "🏥", "title": "Medical & Health",
               "desc": "Treatment assistance and health support for families."},
    "finance": {"icon": "💰", "title": "Finance & Subsidies",
                "desc": "Pensions, loans and subsidies for citizens and small businesses."},
    "citizen": {"icon": "🧾", "title": "Citizen Services (G2C)",
                "desc": "Everyday certificates and services delivered to citizens.",
                "govt_action": "The government delivers certificates, residence records and essential public proofs through digital G2C portals, local offices and verified databases."},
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
    "caste_certificate": {"label": "Caste / Community Certificate", "provides": []},
    "birth_record": {"label": "Birth Record / Hospital Certificate", "provides": []},
    "bank_passbook": {"label": "Aadhaar-linked Bank Passbook", "provides": []},
    "school_tc": {"label": "School Transfer / Study Certificate (Class 6-12)", "provides": []},
    "admission_proof": {"label": "College Admission Proof / Fee Receipt", "provides": []},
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
        "status": "Active",
        "govt_action": "The government funds merit-linked awards and uses income and academic records to reduce the cost of undergraduate study.",
        "docs": ["aadhaar", "income_certificate", "marksheet"],
        "fields": [num("age", "Age", 10, 60, 20), INCOME,
                   num("marks", "Marks (%)", 0.0, 100.0, 70.0, 0.1)],
        "rules": [
            rule("age", "between", [17, 25], "Age must be between 17 and 25"),
            rule("income", "<=", 250000, "Annual family income must not exceed ₹2,50,000"),
            rule("marks", ">=", 60, "Marks must be at least 60%"),
        ],
    },
    "post-matric-sc": {
        "domain": "education", "code": "PSC",
        "title": "Post-Matric Scholarship for SC Students",
        "summary": "Support for Scheduled Caste students pursuing post-matriculation studies.",
        "benefit": "Tuition and maintenance assistance; amount varies by course",
        "status": "Active",
        "govt_action": "The government shares scholarship assistance with participating states and enables direct payment to eligible students.",
        "docs": ["aadhaar", "income_certificate", "marksheet", "caste_certificate"],
        "fields": [num("age", "Age", 15, 40, 20), INCOME,
                   num("marks", "Previous examination marks (%)", 0.0, 100.0, 70.0, 0.1),
                   pick("category", "Community category", ["SC", "ST", "OBC", "General"])],
        "rules": [
            rule("age", "between", [17, 30], "Age must be between 17 and 30"),
            rule("income", "<=", 250000, "Annual family income must not exceed ₹2,50,000"),
            rule("marks", ">=", 50, "Previous examination marks must be at least 50%"),
            rule("category", "==", "SC", "Applicant must belong to the Scheduled Caste category"),
        ],
    },
    "central-sector-scholarship": {
        "domain": "education", "code": "CSS",
        "title": "Central Sector Scholarship for Higher Education",
        "summary": "Annual financial support for academically strong students entering college.",
        "benefit": "Up to ₹20,000 per year",
        "status": "Active",
        "govt_action": "The government provides merit-based higher education scholarships through NSP and verifies applications against income and academic data.",
        "docs": ["aadhaar", "income_certificate", "marksheet"],
        "fields": [num("age", "Age", 17, 30, 18), INCOME,
                   num("marks", "Qualifying examination marks (%)", 0.0, 100.0, 80.0, 0.1),
                   pick("college_admission", "Have you secured admission to a recognised college?", ["Yes", "No"])],
        "rules": [
            rule("age", "between", [17, 25], "Age must be between 17 and 25"),
            rule("income", "<=", 800000, "Annual family income must not exceed ₹8,00,000"),
            rule("marks", ">=", 80, "Qualifying examination marks must be at least 80%"),
            rule("college_admission", "==", "Yes", "A recognised college admission is required"),
        ],
    },
    "pudhumai-penn": {
        "domain": "education", "code": "PPN",
        "title": "Pudhumai Penn (Moovalur Ramamirtham Higher Education Assurance Scheme)",
        "summary": "Monthly support for girls from Tamil Nadu government schools who go on to higher education.",
        "benefit": "₹1,000 per month, paid by direct bank transfer",
        "status": "Active",
        "govt_action": "The Tamil Nadu government pays eligible girl students monthly through Aadhaar-linked bank accounts, with applications routed through their colleges.",
        "docs": ["aadhaar", "bank_passbook", "school_tc", "admission_proof"],
        "fields": [pick("gender", "Gender", ["Female", "Male", "Other"]),
                   pick("tn_resident", "Resident of Tamil Nadu?", ["Yes", "No"]),
                   pick("govt_school", "Studied Class 6 to 12 in a government school?", ["Yes", "No"]),
                   pick("course", "Course", ["UG degree", "Diploma", "ITI", "Postgraduate", "Other"]),
                   pick("first_degree", "Is this your first undergraduate degree / diploma / ITI?", ["Yes", "No"]),
                   pick("study_mode", "Mode of study", ["Regular", "Distance / open university"])],
        "rules": [
            rule("gender", "==", "Female", "Applicant must be a female student"),
            rule("tn_resident", "==", "Yes", "Applicant must be a resident of Tamil Nadu"),
            rule("govt_school", "==", "Yes", "Must have studied Class 6 to 12 in a government school"),
            rule("course", "in", ["UG degree", "Diploma", "ITI"], "Course must be a UG degree, diploma or ITI"),
            rule("first_degree", "==", "Yes", "Must be pursuing the first undergraduate degree / diploma / ITI"),
            rule("study_mode", "==", "Regular", "Distance and open-university courses are not covered"),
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
        "status": "Active",
        "govt_action": "The state government provides a verified residency certificate so citizens can access state jobs, admissions and welfare benefits.",
        "docs": ["aadhaar", "address_proof"],
        "fields": [num("years", "Years of continuous residence", 0, 100, 0)],
        "rules": [rule("years", ">=", 5, "At least 5 years of continuous residence is required")],
    },
    "income-certificate": {
        "domain": "citizen", "code": "INC",
        "title": "Income Certificate",
        "summary": "Government-issued proof of an individual's or family's annual income.",
        "benefit": "Valid income proof for welfare schemes and admissions",
        "status": "Active",
        "govt_action": "The government enables tehsil or municipal verification of income and issues a digitally verifiable certificate for public benefits.",
        "docs": ["aadhaar", "address_proof", "income_certificate"],
        "fields": [num("age", "Applicant age", 18, 110, 25), INCOME,
                   num("years", "Years residing at the declared address", 0, 100, 5)],
        "rules": [
            rule("age", ">=", 18, "Applicant must be 18 or older"),
            rule("years", ">=", 1, "Applicant must have resided at the declared address for at least 1 year"),
            rule("income", "<=", 5000000, "Annual family income must not exceed ₹50,00,000"),
        ],
    },
    "caste-certificate": {
        "domain": "citizen", "code": "CAS",
        "title": "Caste / Community Certificate",
        "summary": "Official classification certificate for reservation and welfare eligibility.",
        "benefit": "Valid community proof for education, employment and schemes",
        "status": "Active",
        "govt_action": "The government verifies parental community records and state residence before issuing a caste or community certificate.",
        "docs": ["aadhaar", "address_proof", "caste_certificate"],
        "fields": [num("age", "Applicant age", 5, 110, 20),
                   num("years", "Years of state residence", 0, 100, 10),
                   pick("category", "Community category", ["SC", "ST", "OBC", "General"]),
                   pick("parent_certified", "Is a parent or guardian already certified?", ["Yes", "No"])],
        "rules": [
            rule("years", ">=", 5, "At least 5 years of state residence is required"),
            rule("category", "in", ["SC", "ST", "OBC"], "Certificate category must be SC, ST or OBC"),
            rule("parent_certified", "==", "Yes", "A verified parent or guardian community record is required"),
        ],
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