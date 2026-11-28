"""Builds fake sample documents (no real personal data) for testing backend/extractor.py.

Run directly to write them to tests/samples/:   python tests/make_samples.py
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

AADHAAR_LABELLED = ["Government of India", "Name: Priya Sharma", "DOB: 14/08/2005", "Female", "8123 4567 9012"]
AADHAAR_PLAIN = ["Government of India", "Priya Sharma", "DOB: 14/08/2005", "Female", "8123 4567 9012"]
INCOME_CERT = [
    "Government of Tamil Nadu",
    "Revenue Department",
    "INCOME CERTIFICATE",
    "Certificate No: 2026/0045",
    "This is to certify that Priya Sharma resides in Tambaram.",
    "Annual Income of the family: Rs. 1,20,000/- (Rupees One Lakh Twenty Thousand only)",
    "Issued on 12/10/2026",
]
INCOME_LAKH = ["Income Certificate", "Annual family income: Rs 1.2 lakh"]
INCOME_RUPEE = ["Income Certificate", "Family income per annum: \u20b9 95,000/-"]
MARKSHEET_OBTAINED = [
    "Higher Secondary Examination - Statement of Marks",
    "Name: Priya Sharma",
    "Total Marks: 600",
    "Marks Obtained: 492",
]
MARKSHEET_PERCENT = ["Statement of Marks", "Name: Priya Sharma", "Percentage: 82.5%"]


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
    """A scan-like picture of a document: slight rotation, blur and speckle noise."""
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
            x, yy = random.randrange(img.width), random.randrange(img.height)
            px[x, yy] = (random.randint(90, 200),) * 3
        img = img.rotate(1.2, expand=True, fillcolor="white").filter(ImageFilter.GaussianBlur(0.8))
    return img


def image_bytes(lines, fmt="PNG", **kw) -> bytes:
    buf = io.BytesIO()
    scan_image(lines, **kw).save(buf, format=fmt)
    return buf.getvalue()


def scanned_pdf(lines, **kw) -> bytes:
    """A PDF that contains only a picture of the text, so it has no text layer."""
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
        "aadhaar_labelled.pdf": text_pdf(AADHAAR_LABELLED),
        "aadhaar_plain.pdf": text_pdf(AADHAAR_PLAIN),
        "income_cert.pdf": text_pdf(INCOME_CERT),
        "income_lakh.pdf": text_pdf(INCOME_LAKH),
        "income_rupee.pdf": text_pdf(INCOME_RUPEE),
        "marksheet_obtained.pdf": text_pdf(MARKSHEET_OBTAINED),
        "marksheet_percent.pdf": text_pdf(MARKSHEET_PERCENT),
        "aadhaar_scanned.pdf": scanned_pdf(AADHAAR_LABELLED),
        "income_scanned.pdf": scanned_pdf(INCOME_CERT),
        "aadhaar_photo.png": image_bytes(AADHAAR_LABELLED),
        "income_photo.jpg": image_bytes(INCOME_CERT, fmt="JPEG"),
        "blank.pdf": blank_pdf(),
        "encrypted.pdf": encrypted_pdf(INCOME_CERT),
        "corrupt.pdf": corrupt_pdf(),
        "empty.pdf": b"",
        "aadhaar.txt": "\n".join(AADHAAR_LABELLED).encode("utf-8"),
        "aadhaar_utf16.txt": "\n".join(AADHAAR_LABELLED).encode("utf-16"),
        "notes.docx": b"PK\x03\x04 not really a docx",
    }
    for name, data in files.items():
        with open(os.path.join(folder, name), "wb") as fh:
            fh.write(data)
    return list(files)


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "samples")
    print("Wrote", len(build_all(out)), "sample files to", out)
