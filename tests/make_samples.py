
"""Build fake sample documents (no real personal data) for testing backend/extractor.py.

Run directly to write them to tests/samples/:
    python tests/make_samples.py
"""

import io
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/Library/Fonts/Arial.ttf",
]

AADHAAR_LABELLED = [
    "Government of India - SAMPLE ONLY",
    "NOT A VALID GOVERNMENT DOCUMENT",
    "Name: Priya Sharma",
    "DOB: 14/08/2005",
    "Female",
    "8123 4567 9012",
]

AADHAAR_PLAIN = [
    "SAMPLE ONLY - NOT VALID",
    "Priya Sharma",
    "DOB: 14/08/2005",
    "Female",
    "8123 4567 9012",
]

INCOME_CERT = [
    "Government of Tamil Nadu - SAMPLE ONLY",
    "Revenue Department - DEMO DOCUMENT",
    "INCOME CERTIFICATE",
    "Certificate No: DEMO/2026/0045",
    "This is to certify that Priya Sharma resides in Tambaram.",
    "Annual Income of the family: Rs. 1,20,000/-",
    "Issued on 12/10/2026",
    "NOT A VALID GOVERNMENT DOCUMENT",
]

INCOME_LAKH = [
    "Income Certificate - SAMPLE ONLY",
    "Annual family income: Rs 1.2 lakh",
]

INCOME_RUPEE = [
    "Income Certificate - SAMPLE ONLY",
    "Family income per annum: Rs 95,000/-",
]

MARKSHEET_OBTAINED = [
    "Higher Secondary Examination - SAMPLE",
    "NOT AN OFFICIAL MARKSHEET",
    "Name: Priya Sharma",
    "Total Marks: 600",
    "Marks Obtained: 492",
]

MARKSHEET_PERCENT = [
    "Statement of Marks - SAMPLE ONLY",
    "Name: Priya Sharma",
    "Percentage: 82.5%",
]

# Additional synthetic documents

RATION_CARD = [
    "FAMILY RATION CARD - DEMO SAMPLE",
    "NOT A VALID GOVERNMENT DOCUMENT",
    "Card Number: DEMO-RC-2026-001",
    "Head of Family: Priya Sharma",
    "Family Members: 3",
    "Member 1: Priya Sharma",
    "Member 2: Ravi Sharma",
    "Member 3: Meena Sharma",
    "Card Category: Priority Household (DEMO)",
    "Address: 12, Lake View Street, Tambaram",
    "District: Chengalpattu",
    "State: Tamil Nadu",
    "PIN Code: 600045",
]

ADDRESS_PROOF = [
    "RESIDENTIAL ADDRESS DECLARATION - DEMO",
    "NOT A VALID GOVERNMENT DOCUMENT",
    "Applicant Name: Priya Sharma",
    "House No: 12",
    "Street: Lake View Street",
    "Area: Tambaram",
    "District: Chengalpattu",
    "State: Tamil Nadu",
    "PIN Code: 600045",
    "Document Reference: DEMO-ADDR-2026-001",
    "Residence Status: Sample data only",
]

SELF_DECLARATION = [
    "SELF-DECLARATION FORM - DEMO SAMPLE",
    "NOT AN OFFICIAL GOVERNMENT FORM",
    "Applicant Name: Priya Sharma",
    "Age: 21",
    "Address: 12, Lake View Street, Tambaram",
    "District: Chengalpattu",
    "Annual Family Income: Rs. 1,20,000",
    "I declare that the information provided above",
    "is true to the best of my knowledge.",
    "I understand that the details may be verified.",
    "Declaration Date: 06/12/2026",
    "Signature: Priya Sharma (SAMPLE)",
]

BANK_PASSBOOK = [
    "BANK ACCOUNT DETAILS - DEMO SAMPLE",
    "NOT A REAL BANK PASSBOOK",
    "Bank Name: Sample National Bank",
    "Branch: Tambaram Demo Branch",
    "Account Holder: Priya Sharma",
    "Account Number: 000000000123",
    "IFSC: TEST0001234",
    "Account Type: Savings (DEMO)",
    "Branch Address: Tambaram, Tamil Nadu",
    "Document Reference: DEMO-BANK-2026-001",
]


def _font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def text_pdf(lines) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 780

    for line in lines:
        c.drawString(60, y, line)
        y -= 26

    c.save()
    return buf.getvalue()


def scan_image(lines, noisy=True, size=34) -> Image.Image:
    """Create a scan-like picture with slight rotation, blur and noise."""
    img = Image.new("RGB", (1400, 120 + 70 * len(lines)), "white")
    d = ImageDraw.Draw(img)
    f = _font(size)
    y = 50

    for line in lines:
        d.text((70, y), line, fill=(20, 20, 20), font=f)
        y += 70

    if noisy:
        random.seed(7)
        px = img.load()

        for _ in range(2500):
            x = random.randrange(img.width)
            yy = random.randrange(img.height)
            px[x, yy] = (random.randint(90, 200),) * 3

        img = (
            img.rotate(1.2, expand=True, fillcolor="white")
            .filter(ImageFilter.GaussianBlur(0.8))
        )

    return img


def image_bytes(lines, fmt="PNG", **kw) -> bytes:
    buf = io.BytesIO()
    scan_image(lines, **kw).save(buf, format=fmt)
    return buf.getvalue()


def scanned_pdf(lines, **kw) -> bytes:
    """A PDF containing only an image, with no selectable text layer."""
    buf = io.BytesIO()
    scan_image(lines, **kw).save(buf, format="PDF")
    return buf.getvalue()


def blank_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.showPage()
    c.save()
    return buf.getvalue()


def encrypted_pdf(lines, password="secret") -> bytes:
    from pypdf import PdfReader, PdfWriter

    w = PdfWriter()

    for page in PdfReader(io.BytesIO(text_pdf(lines))).pages:
        w.add_page(page)

    w.encrypt(password)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def corrupt_pdf() -> bytes:
    good = text_pdf(INCOME_CERT)
    return good[: len(good) // 3] + b"\x00\x01garbage\xff" * 20


def build_all(folder):
    os.makedirs(folder, exist_ok=True)

    files = {
        # Original identity samples
        "aadhaar_labelled.pdf": text_pdf(AADHAAR_LABELLED),
        "aadhaar_plain.pdf": text_pdf(AADHAAR_PLAIN),
        "aadhaar_scanned.pdf": scanned_pdf(AADHAAR_LABELLED),
        "aadhaar_photo.png": image_bytes(AADHAAR_LABELLED),
        "aadhaar.txt": "\n".join(AADHAAR_LABELLED).encode("utf-8"),
        "aadhaar_utf16.txt": "\n".join(AADHAAR_LABELLED).encode("utf-16"),

        # Original income samples
        "income_cert.pdf": text_pdf(INCOME_CERT),
        "income_lakh.pdf": text_pdf(INCOME_LAKH),
        "income_rupee.pdf": text_pdf(INCOME_RUPEE),
        "income_scanned.pdf": scanned_pdf(INCOME_CERT),
        "income_photo.jpg": image_bytes(INCOME_CERT, fmt="JPEG"),

        # Original marksheet samples
        "marksheet_obtained.pdf": text_pdf(MARKSHEET_OBTAINED),
        "marksheet_percent.pdf": text_pdf(MARKSHEET_PERCENT),

        # New ration card samples
        "ration_card.pdf": text_pdf(RATION_CARD),
        "ration_card_scanned.pdf": scanned_pdf(RATION_CARD),

        # New address proof samples
        "address_proof.pdf": text_pdf(ADDRESS_PROOF),
        "address_proof_scanned.pdf": scanned_pdf(ADDRESS_PROOF),

        # New self-declaration samples
        "self_declaration.pdf": text_pdf(SELF_DECLARATION),
        "self_declaration_scanned.pdf": scanned_pdf(SELF_DECLARATION),

        # New bank passbook samples
        "bank_passbook.pdf": text_pdf(BANK_PASSBOOK),
        "bank_passbook_scanned.pdf": scanned_pdf(BANK_PASSBOOK),

        # Original error-handling samples
        "blank.pdf": blank_pdf(),
        "encrypted.pdf": encrypted_pdf(INCOME_CERT),
        "corrupt.pdf": corrupt_pdf(),
        "empty.pdf": b"",
        "notes.docx": b"PK\x03\x04 not really a docx",
    }

    for name, data in files.items():
        with open(os.path.join(folder, name), "wb") as fh:
            fh.write(data)

    return list(files)


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "samples")
    print("Wrote", len(build_all(out)), "sample files to", out)
