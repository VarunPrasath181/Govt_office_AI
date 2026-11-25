import io
import re
from datetime import date

from pypdf import PdfReader

# Which details we trust from which document
DOC_FIELDS = {
    "aadhaar": ["name", "age"],
    "income_certificate": ["income"],
    "marksheet": ["marks"],
}


def extract_text(uploaded_file) -> str:
    """Read text from an uploaded PDF or .txt file."""
    data = uploaded_file.getvalue()
    if uploaded_file.name.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    return data.decode("utf-8", errors="ignore")


def _to_int(value: str) -> int:
    return int(value.replace(",", ""))


def _find(pattern, text, cast=str):
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    if not match:
        return None
    try:
        return cast(match.group(1).strip())
    except ValueError:
        return None


def extract_fields(text: str) -> dict:
    """Pull name, age, income and marks out of document text."""
    fields = {
        "name": _find(r"^\s*name\s*[:\-]\s*(.+)$", text),
        "income": _find(r"income[^0-9]{0,25}(\d[\d,]*)", text, _to_int),
        "marks": _find(r"(?:marks|percentage)[^0-9]{0,25}(\d{1,3}(?:\.\d+)?)", text, float),
    }

    dob = _find(r"(?:date of birth|dob)[^0-9]{0,10}(\d{2}[-/]\d{2}[-/]\d{4})", text)
    if dob:
        try:
            day, month, year = (int(x) for x in re.split(r"[-/]", dob))
            born = date(year, month, day)
            today = date.today()
            fields["age"] = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        except ValueError:
            pass

    return {k: v for k, v in fields.items() if v is not None}