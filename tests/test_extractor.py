"""Tests for backend/extractor.py.   Run from the project folder:   python -m pytest tests -q

Sample files are generated on the fly by tests/make_samples.py (fake data only).
OCR tests are skipped automatically for any OCR engine that is not installed.
"""
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import make_samples  # noqa: E402
from backend import extractor as ex  # noqa: E402


class FakeUpload:
    """Looks like a Streamlit UploadedFile."""

    def __init__(self, name, data):
        self.name, self._data = name, data

    def getvalue(self):
        return self._data


@pytest.fixture(scope="session")
def samples(tmp_path_factory):
    folder = tmp_path_factory.mktemp("samples")
    make_samples.build_all(str(folder))
    return folder


def load(samples, name):
    return FakeUpload(name, (samples / name).read_bytes())


def age_of(y, m, d):
    return ex._age_from(date(y, m, d))


# ---------------------------------------------------------------- text PDFs / txt
@pytest.mark.parametrize("name", ["aadhaar_labelled.pdf", "aadhaar_plain.pdf", "aadhaar.txt", "aadhaar_utf16.txt"])
def test_aadhaar_name_and_age(samples, name):
    r = ex.read_document(load(samples, name))
    assert r.status == ex.OK
    f = ex.extract_fields(r.text)
    assert f["name"] == "Priya Sharma"
    assert f["age"] == age_of(2005, 8, 14)


@pytest.mark.parametrize("name,expected", [("income_cert.pdf", 120000), ("income_lakh.pdf", 120000), ("income_rupee.pdf", 95000)])
def test_income_formats(samples, name, expected):
    r = ex.read_document(load(samples, name))
    assert ex.extract_fields(r.text)["income"] == expected


def test_marks_from_obtained_and_total(samples):
    r = ex.read_document(load(samples, "marksheet_obtained.pdf"))
    assert ex.extract_fields(r.text)["marks"] == 82.0  # 492 / 600, not the total 600


def test_marks_from_percentage(samples):
    r = ex.read_document(load(samples, "marksheet_percent.pdf"))
    assert ex.extract_fields(r.text)["marks"] == 82.5


# ---------------------------------------------------------------- bad / odd files
def test_empty_file(samples):
    r = ex.read_document(load(samples, "empty.pdf"))
    assert r.status == ex.EMPTY and r.message


def test_corrupt_pdf(samples):
    r = ex.read_document(load(samples, "corrupt.pdf"))
    assert r.status == ex.UNREADABLE and "damaged" in r.message.lower()


def test_encrypted_pdf(samples):
    r = ex.read_document(load(samples, "encrypted.pdf"))
    assert r.status == ex.ENCRYPTED and "password" in r.message.lower()


def test_unsupported_type(samples):
    r = ex.read_document(load(samples, "notes.docx"))
    assert r.status == ex.UNSUPPORTED


def test_too_large():
    r = ex.read_bytes("big.pdf", b"%PDF" + b"0" * (ex.MAX_BYTES + 1))
    assert r.status == ex.TOO_LARGE


def test_file_that_cannot_be_read_does_not_crash():
    class Broken:
        name = "x.pdf"

        def getvalue(self):
            raise OSError("disk error")

    assert ex.read_document(Broken()).status == ex.UNREADABLE


def test_extract_text_raises_friendly_error_for_unreadable(samples):
    with pytest.raises(ValueError) as e:
        ex.extract_text(load(samples, "corrupt.pdf"))
    assert "damaged" in str(e.value).lower()


def test_extract_text_still_returns_text(samples):
    assert "Priya Sharma" in ex.extract_text(load(samples, "aadhaar_labelled.pdf"))


def test_no_ocr_available_is_reported_not_silent(samples, monkeypatch):
    monkeypatch.setattr(ex, "_available_engines", lambda: [])
    r = ex.read_document(load(samples, "aadhaar_scanned.pdf"))
    assert r.status == ex.NEEDS_OCR and "ocr" in r.message.lower()


def test_ocr_can_be_switched_off(samples):
    r = ex.read_document(load(samples, "aadhaar_scanned.pdf"), use_ocr=False)
    assert r.status in (ex.NEEDS_OCR, ex.EMPTY) and not r.has_text


# ---------------------------------------------------------------- OCR (both engines)
ENGINES = ["tesseract", "rapidocr"]


@pytest.fixture(params=ENGINES)
def engine(request, monkeypatch):
    monkeypatch.setattr(ex, "PREFERRED_OCR", request.param)
    if request.param not in ex._available_engines():
        pytest.skip(f"{request.param} not installed")
    return request.param


@pytest.mark.parametrize("name", ["aadhaar_scanned.pdf", "aadhaar_photo.png"])
def test_ocr_aadhaar(samples, engine, name):
    r = ex.read_document(load(samples, name))
    assert r.status == ex.OCR and r.method == f"ocr-{engine}"
    f = ex.extract_fields(r.text)
    assert f.get("name") == "Priya Sharma" and f.get("age") == age_of(2005, 8, 14)


@pytest.mark.parametrize("name", ["income_scanned.pdf", "income_photo.jpg"])
def test_ocr_income(samples, engine, name):
    r = ex.read_document(load(samples, name))
    assert r.status == ex.OCR
    assert ex.extract_fields(r.text).get("income") == 120000


def test_blank_pdf_reports_empty(samples, engine):
    r = ex.read_document(load(samples, "blank.pdf"))
    assert r.status == ex.EMPTY and not r.has_text


# ---------------------------------------------------------------- field extraction edge cases
@pytest.mark.parametrize("text,expected", [
    ("Income Certificate No. 4512\nAnnual income: Rs. 80,000/-", 80000),  # certificate number is not the income
    ("INCOME CERTIFICATE\nCertificate No: 2026/0045\nAnnual Income: 1,50,000", 150000),
    ("Annual income Rs 2.5 lakh", 250000),
    ("Annual income: \u20b9 3 Lakhs", 300000),
    ("Annual Income of the family: Rs. 1,2O,OOO/-", 120000),  # OCR read zeros as letter O
    ("Annual Income of the family: Rs. 1,20,0oo/-", 120000),
    ("Family income\nRs. 96,000", 96000),  # amount on the next line
    ("Income certificate issued in 2026", None),  # a year is not an income
    ("No relevant details here", None),
])
def test_income_edge_cases(text, expected):
    assert ex.extract_fields(text).get("income") == expected


@pytest.mark.parametrize("text,expected", [
    ("DOB: 14/08/2005", (2005, 8, 14)),
    ("Date of Birth: 14-08-2005", (2005, 8, 14)),
    ("D.O.B. 14.08.2005", (2005, 8, 14)),
    ("Date of Birth: 2005-08-14", (2005, 8, 14)),
    ("Date of Birth: 14 Aug 2005", (2005, 8, 14)),
    ("DOB: August 14, 2005", (2005, 8, 14)),
])
def test_date_of_birth_formats(text, expected):
    assert ex.extract_fields(text).get("age") == age_of(*expected)


def test_year_of_birth_only():
    # Only the year is printed, so the age is worked out from mid-year
    assert ex.extract_fields("Year of Birth: 2005")["age"] == ex._age_from(date(2005, 6, 30))


def test_future_or_impossible_date_ignored():
    assert "age" not in ex.extract_fields("DOB: 14/08/2090")
    assert "age" not in ex.extract_fields("DOB: 31/02/2005")


@pytest.mark.parametrize("text,expected", [
    ("Name: Priya Sharma", "Priya Sharma"),
    ("Name of the Student: PRIYA SHARMA", "PRIYA SHARMA"),
    ("Candidate's Name - Priya S.", "Priya S"),
    ("Name:PriyaSharma", "Priya Sharma"),
    ("Father's Name: Ramesh Sharma\nName: Priya Sharma", "Priya Sharma"),
    ("Government of India\nPriya Sharma\nDOB: 14/08/2005", "Priya Sharma"),
    ("Name: 12345", None),
])
def test_name_extraction(text, expected):
    assert ex.extract_fields(text).get("name") == expected


@pytest.mark.parametrize("text,expected", [
    ("Total Marks: 600\nMarks Obtained: 492", 82.0),
    ("Total Marks Obtained: 450\nMaximum Marks: 500", 90.0),
    ("Percentage: 82.5%", 82.5),
    ("Marks: 450/500", 90.0),
    ("Marks: 78", 78.0),
    ("Total Marks: 600", None),  # only the maximum is given: not a score
])
def test_marks_edge_cases(text, expected):
    assert ex.extract_fields(text).get("marks") == expected
