"""Document reading and detail extraction.

Two layers:

1. read_document()  - turns an uploaded file (PDF, image, text) into text and says
   *how* it got that text, or exactly why it could not (empty / damaged /
   password-protected / scanned with no OCR available ...). It never raises.
2. extract_fields() - pulls name, age, income and marks out of that text.

extract_text() is kept for the existing app code: it returns the text, or raises
ValueError(<friendly message>) when the document cannot be read, which the app
already catches and shows as a warning.

OCR (for scanned PDFs and photos) is optional. It tries, in order:
  * pytesseract           (fast; needs the Tesseract program installed separately)
  * rapidocr-onnxruntime  (pip only, works on Windows with no extra install, slower)
If neither is available, scanned documents are reported as "needs_ocr" instead of
silently returning nothing.
"""
import io
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

from pypdf import PdfReader

# Which details we trust from which document
DOC_FIELDS = {
    "aadhaar": ["name", "age"],
    "income_certificate": ["income"],
    "marksheet": ["marks"],

    "ration_card": [
        "ration_card_number", "head_of_family", "family_members",
        "ration_category", "address", "district", "state", "pincode"
    ],

    "address_proof": [
        "name", "house_number", "street", "area",
        "district", "state", "pincode"
    ],

    "bank_passbook": [
        "bank_name", "bank_branch", "account_holder", "account_type"
    ],

    "self_declaration": [
        "name", "declared_age", "address", "district",
        "declared_income", "declaration_date"
    ],
}

MAX_BYTES = 10 * 1024 * 1024  # refuse files above 10 MB
MIN_TEXT_CHARS = 30  # fewer characters than this in a PDF => treat it as a scan
MAX_PDF_PAGES = 20  # pages of text read
MAX_OCR_PAGES = 3  # pages sent to OCR (it is slow)
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff")

# Result statuses
OK = "ok"  # text read normally
OCR = "ocr"  # text read from a scan with OCR (double-check it)
EMPTY = "empty"  # file readable but contains no text
UNREADABLE = "unreadable"  # damaged / not really that file type
ENCRYPTED = "encrypted"  # password-protected PDF
NEEDS_OCR = "needs_ocr"  # scanned document and no OCR engine installed
UNSUPPORTED = "unsupported"  # file type we do not handle
TOO_LARGE = "too_large"


@dataclass
class ReadResult:
    text: str = ""
    status: str = OK
    method: str = ""  # pypdf | pypdf-layout | text | ocr-rapidocr | ocr-tesseract
    message: str = ""  # friendly explanation for the person using the app
    pages: int = 0

    @property
    def has_text(self) -> bool:
        return bool(self.text.strip())


# --------------------------------------------------------------------------
# Reading files
# --------------------------------------------------------------------------
def _clean_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00a0", " ").replace("\u200b", "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def _decode_text(data: bytes) -> str:
    """Decode a text file, including UTF-16 files saved by Windows Notepad."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="ignore")
    if data[:3] == b"\xef\xbb\xbf":
        return data[3:].decode("utf-8", errors="ignore")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="ignore")


@lru_cache(maxsize=1)
def _rapidocr_engine():
    try:
        from rapidocr_onnxruntime import RapidOCR

        return RapidOCR()
    except Exception:
        return None


@lru_cache(maxsize=1)
def _tesseract_available() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


PREFERRED_OCR = None  # set to "tesseract" or "rapidocr" to force one engine (used by tests)


def _available_engines():
    engines = []
    if _tesseract_available():
        engines.append("tesseract")
    if _rapidocr_engine() is not None:
        engines.append("rapidocr")
    if PREFERRED_OCR in engines:
        engines.remove(PREFERRED_OCR)
        engines.insert(0, PREFERRED_OCR)
    return engines


def ocr_engine_name():
    """Name of the OCR engine that will be used, or None if OCR is not set up."""
    engines = _available_engines()
    return engines[0] if engines else None


def _prepare_for_ocr(img):
    from PIL import ImageOps

    img = ImageOps.exif_transpose(img).convert("RGB")
    longest = max(img.size)
    if longest < 1400:  # small images OCR badly: scale them up
        factor = 1400 / longest
        img = img.resize((int(img.width * factor), int(img.height * factor)))
    elif longest > 3200:
        factor = 3200 / longest
        img = img.resize((int(img.width * factor), int(img.height * factor)))
    return img


def _rapidocr_lines(result) -> str:
    """Rebuild reading-order lines from rapidocr's list of (box, text, score)."""
    items = []
    for box, text, _score in result or []:
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        items.append({"y": sum(ys) / 4, "x": min(xs), "h": max(ys) - min(ys), "t": text})
    if not items:
        return ""
    items.sort(key=lambda i: i["y"])
    tolerance = 0.6 * sorted(i["h"] for i in items)[len(items) // 2]
    lines, current, current_y = [], [], None
    for it in items:
        if current_y is None or abs(it["y"] - current_y) <= tolerance:
            current.append(it)
            current_y = it["y"] if current_y is None else (current_y + it["y"]) / 2
        else:
            lines.append(current)
            current, current_y = [it], it["y"]
    lines.append(current)
    return "\n".join(" ".join(i["t"] for i in sorted(ln, key=lambda i: i["x"])) for ln in lines)


def _ocr_images(images):
    """Return (text, engine_name) for a list of PIL images, or ("", None) without OCR."""
    engine = ocr_engine_name()
    if engine == "tesseract":
        import pytesseract

        return "\n".join(pytesseract.image_to_string(_prepare_for_ocr(i), config="--psm 6") for i in images), "tesseract"
    if engine == "rapidocr":
        import numpy as np

        parts = []
        for img in images:
            result, _ = _rapidocr_engine()(np.array(_prepare_for_ocr(img)))
            parts.append(_rapidocr_lines(result))
        return "\n".join(parts), "rapidocr"
    return "", None


def _result_from_ocr(images, pages) -> ReadResult:
    try:
        text, engine = _ocr_images(images)
    except Exception:
        return ReadResult(status=UNREADABLE, pages=pages,
                          message="The scan could not be processed. Please upload a clearer copy or enter the details manually.")
    if engine is None:
        return ReadResult(status=NEEDS_OCR, pages=pages,
                          message="This looks like a scanned document and OCR is not set up on this computer, "
                                  "so details cannot be read automatically. Enter them manually or upload a text-based PDF.")
    text = _clean_text(text)
    if not text:
        return ReadResult(status=EMPTY, method=f"ocr-{engine}", pages=pages,
                          message="No readable text was found in the scan. Please upload a clearer copy or enter the details manually.")
    return ReadResult(text=text, status=OCR, method=f"ocr-{engine}", pages=pages,
                      message="Read from a scan using OCR. Please double-check the details below.")


def _read_pdf(data: bytes, use_ocr: bool) -> ReadResult:
    if b"%PDF" not in data[:1024]:
        return ReadResult(status=UNREADABLE, message="This file is not a valid PDF. Please upload it again or enter the details manually.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                unlocked = reader.decrypt("")
            except Exception:
                unlocked = 0
            if not unlocked:
                return ReadResult(status=ENCRYPTED, message="This PDF is password-protected. Remove the password and upload it again.")
        pages = list(reader.pages)
    except Exception:
        return ReadResult(status=UNREADABLE, message="This PDF looks damaged and could not be opened. Please upload it again or enter the details manually.")

    def pull(**kw):
        out = []
        for page in pages[:MAX_PDF_PAGES]:
            try:
                out.append(page.extract_text(**kw) or "")
            except Exception:
                out.append("")
        return _clean_text("\n".join(out))

    text, method = pull(), "pypdf"
    if len(text) < MIN_TEXT_CHARS:  # second attempt: layout mode copes with some odd PDFs
        layout = pull(extraction_mode="layout")
        if len(layout) > len(text):
            text, method = layout, "pypdf-layout"
    if len(text) >= MIN_TEXT_CHARS:
        return ReadResult(text=text, status=OK, method=method, pages=len(pages))

    # Little or no text layer: probably a scan.
    if use_ocr:
        try:
            import pypdfium2 as pdfium

            doc = pdfium.PdfDocument(data)
            images = [doc[i].render(scale=2.5).to_pil() for i in range(min(len(doc), MAX_OCR_PAGES))]
        except Exception:
            images = None
        if images:
            res = _result_from_ocr(images, len(pages))
            if res.status in (OCR, NEEDS_OCR, UNREADABLE) or not text:
                return res
        elif not text:
            return ReadResult(status=NEEDS_OCR, pages=len(pages),
                              message="This looks like a scanned document and could not be prepared for OCR. Enter the details manually.")
    if text:
        return ReadResult(text=text, status=OK, method=method, pages=len(pages))
    return ReadResult(status=NEEDS_OCR if not use_ocr else EMPTY, pages=len(pages),
                      message="No readable text was found in this PDF. Enter the details manually or upload a clearer copy.")


def _read_image(data: bytes, use_ocr: bool) -> ReadResult:
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:
        return ReadResult(status=UNREADABLE, message="This image could not be opened. Please upload it again or enter the details manually.")
    if not use_ocr:
        return ReadResult(status=NEEDS_OCR, message="Image documents need OCR, which is switched off.")
    return _result_from_ocr([img], 1)


def read_bytes(name: str, data: bytes, use_ocr: bool = True) -> ReadResult:
    """Read a document from its file name and raw bytes. Never raises."""
    name = (name or "").lower()
    try:
        if not data:
            return ReadResult(status=EMPTY, message="The uploaded file is empty.")
        if len(data) > MAX_BYTES:
            return ReadResult(status=TOO_LARGE, message="This file is larger than 10 MB. Please upload a smaller copy.")
        if name.endswith(".pdf"):
            return _read_pdf(data, use_ocr)
        if name.endswith(IMAGE_EXTS):
            return _read_image(data, use_ocr)
        if name.endswith(".txt"):
            text = _clean_text(_decode_text(data))
            if not text:
                return ReadResult(status=EMPTY, message="The text file has no content.")
            return ReadResult(text=text, status=OK, method="text", pages=1)
        return ReadResult(status=UNSUPPORTED, message="This file type is not supported. Upload a PDF, image (PNG/JPG) or text file.")
    except Exception:  # last line of defence: reading a document must never crash the app
        return ReadResult(status=UNREADABLE, message="This document could not be read. Please enter the details manually.")


def read_document(uploaded_file, use_ocr: bool = True) -> ReadResult:
    """Read a Streamlit UploadedFile (anything with .name and .getvalue())."""
    try:
        data = uploaded_file.getvalue()
    except Exception:
        return ReadResult(status=UNREADABLE, message="The uploaded file could not be accessed. Please upload it again.")
    return read_bytes(getattr(uploaded_file, "name", ""), data, use_ocr)


def extract_text(uploaded_file) -> str:
    """Text of an uploaded document. Raises ValueError(friendly message) if it cannot be read.

    Kept for existing callers; use read_document() to see how the text was obtained.
    """
    result = read_document(uploaded_file)
    if not result.has_text:
        raise ValueError(result.message or "No readable text found.")
    return result.text


# --------------------------------------------------------------------------
# Pulling details out of text
# --------------------------------------------------------------------------
_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

_NAME_STOPWORDS = ("government", "india", "authority", "aadhaar", "aadhar", "male", "female", "address",
                   "certificate", "unique", "identification", "download", "enrol", "vid", "date", "birth",
                   "year", "income", "marks", "statement", "department", "revenue", "examination")


def _fix_ocr_digits(s: str) -> str:
    """OCR often reads 0 as O inside numbers (1,2O,OOO). Repair that."""
    for _ in range(3):
        s = re.sub(r"(?<=[\d,])[Oo](?=[\dOo,/\-.]|\b)", "0", s)
        s = re.sub(r"(?<=[\d,])[Il](?=[\d,]\d)", "1", s)
    return s


def _clean_name(raw):
    name = re.sub(r"[^A-Za-z .'\-]", " ", raw or "")
    name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)  # "PriyaSharma" -> "Priya Sharma"
    name = re.sub(r"\s+", " ", name).strip(" .-'")
    words = name.split()
    if not (1 <= len(words) <= 5) or len(name) < 3 or len(name) > 60:
        return None
    if any(w in name.lower() for w in _NAME_STOPWORDS):
        return None
    return name


_NAME_LABEL = (r"(?:full\s+name|name\s+of\s+(?:the\s+)?(?:applicant|student|candidate|beneficiary|holder|person)"
               r"|(?:applicant|candidate|student|beneficiary)(?:'s)?\s+name|name)")


def _parse_dob(text):
    """Return a date of birth found in the text, or None."""
    label = r"(?:date\s+of\s+birth|d\.?o\.?b\.?|birth\s+date)"
    m = re.search(label + r"[^0-9A-Za-z]{0,12}(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4})", text, re.I)
    candidates = []
    if m:
        candidates.append((int(m.group(3)), int(m.group(2)), int(m.group(1))))
    m = re.search(label + r"[^0-9A-Za-z]{0,12}(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text, re.I)
    if m:
        candidates.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    m = re.search(label + r"[^0-9A-Za-z]{0,12}(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})", text, re.I)
    if m and m.group(2)[:3].lower() in _MONTHS:
        candidates.append((int(m.group(3)), _MONTHS[m.group(2)[:3].lower()], int(m.group(1))))
    m = re.search(label + r"[^0-9A-Za-z]{0,12}([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})", text, re.I)
    if m and m.group(1)[:3].lower() in _MONTHS:
        candidates.append((int(m.group(3)), _MONTHS[m.group(1)[:3].lower()], int(m.group(2))))
    for y, mo, d in candidates:
        try:
            born = date(y, mo, d)
        except ValueError:
            continue
        if born <= date.today() and date.today().year - born.year <= 120:
            return born
    m = re.search(r"(?:year\s+of\s+birth|yob)[^0-9]{0,12}(\d{4})", text, re.I)
    if m and 1900 <= int(m.group(1)) <= date.today().year:
        return date(int(m.group(1)), 6, 30)  # only the year is known: use mid-year
    return None


def _age_from(born: date) -> int:
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def _find_name(text):
    for line in text.split("\n"):
        m = re.match(r"^\s*" + _NAME_LABEL + r"\s*[:\-\u2013.]\s*(.+)$", line, re.I)
        if m:
            name = _clean_name(m.group(1))
            if name:
                return name
    # Aadhaar-style cards print the name with no label, just above the date of birth.
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if re.search(r"date\s+of\s+birth|\bdob\b|d\.o\.b|year\s+of\s+birth", line, re.I):
            for prev in reversed(lines[max(0, i - 3):i]):
                if re.fullmatch(r"[A-Za-z][A-Za-z .'\-]{2,50}", prev.strip()):
                    name = _clean_name(prev)
                    if name:
                        return name
            break
    return None



_MONEY = re.compile(
    r"(\u20b9|rs\.?|inr)?\s*"
    r"((?:\d{1,3}(?:,\d{2})*,\d{3}|\d+)(?:\.\d+)?)"
    r"\s*(?:/-)?\s*(lakhs?|lacs?)?",
    re.I,
)



def _money_in(segment: str):
    """First plausible money amount in a piece of text, as a number of rupees."""
    for m in _MONEY.finditer(_fix_ocr_digits(segment)):
        currency, digits, lakh = m.group(1), m.group(2), m.group(3)
        try:
            value = float(digits.replace(",", ""))
        except ValueError:
            continue
        if lakh:
            value *= 100000
        year_like = 1900 <= value <= 2100 and not (currency or lakh or "," in digits)
        small = value < 1000 and not (currency or lakh)
        if year_like or small or value <= 0 or value > 1e9:
            continue
        return int(round(value))
    return None


def _find_income(text):
    lines = text.split("\n")
    candidates = []
    for i, line in enumerate(lines):
        if not re.search(r"income|earning", line, re.I):
            continue
        cleaned = re.sub(r"income\s+certificate", " ", line, flags=re.I)
        cleaned = re.sub(r"(?:certificate|cert\.?|serial|sl\.?|ref\.?)\s*(?:no|number)\.?\s*[:\-.]?\s*[\w/\-]+", " ", cleaned, flags=re.I)
        m = re.search(r"income|earning", cleaned, re.I)
        if not m:
            continue
        value = _money_in(cleaned[m.end():])
        if value is None and i + 1 < len(lines):
            value = _money_in(lines[i + 1])  # amount printed on the next line
        if value is not None:
            strong = bool(re.search(r"annual|yearly|per\s+annum|family|total", line, re.I))
            candidates.append((not strong, i, value))
    return min(candidates)[2] if candidates else None


def _find_marks(text):
    num = r"(\d{1,3}(?:\.\d+)?)"
    m = re.search(r"(?:percentage|percent|aggregate\s*(?:percentage|%))[^0-9\n]{0,25}" + num, text, re.I)
    if m and float(m.group(1)) <= 100:
        return float(m.group(1))
    obtained = re.search(r"(?:marks\s+obtained|obtained\s+marks|total\s+obtained|total\s+marks\s+obtained|aggregate\s+marks)[^0-9\n]{0,25}(\d{1,4}(?:\.\d+)?)", text, re.I)
    total = re.search(r"(?:maximum\s+marks|max\.?\s*marks|full\s+marks|total\s+marks(?!\s*obtained)|out\s+of)[^0-9\n]{0,25}(\d{1,4}(?:\.\d+)?)", text, re.I)
    if obtained and total and float(total.group(1)) > 0:
        pct = float(obtained.group(1)) / float(total.group(1)) * 100
        if 0 <= pct <= 100:
            return round(pct, 2)
    m = re.search(r"marks[^0-9\n]{0,25}(\d{1,4}(?:\.\d+)?)\s*/\s*(\d{1,4}(?:\.\d+)?)", text, re.I)
    if m and float(m.group(2)) > 0:
        pct = float(m.group(1)) / float(m.group(2)) * 100
        if 0 <= pct <= 100:
            return round(pct, 2)
    m = re.search(r"(?:marks|score)[^0-9\n]{0,25}" + num + r"(?!\d)", text, re.I)  # last resort: a bare mark out of 100
    if m and float(m.group(1)) <= 100:
        return float(m.group(1))
    return None

def _label_value(text, label):
    # OCR sometimes removes spaces between words in labels.
    label_pattern = r"\s*".join(re.escape(part) for part in label.split())
    pattern = r"^\s*" + label_pattern + r"\s*[:\-–]\s*(.*?)\s*$"

    for line in text.split("\n"):
        match = re.match(pattern, line, re.I)
        if match:
            value = match.group(1).strip()
            if value:
                # Restore spaces where OCR joins capitalized words.
                value = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", value)
                value = re.sub(r"\s*,\s*", ", ", value)
                return value

    return None



def _label_integer(text, label):
    value = _label_value(text, label)
    if value:
        match = re.search(r"\b\d+\b", value)
        if match:
            return int(match.group())

    return None


def _label_income(text, label):
    value = _label_value(text, label)
    return _money_in(value) if value else None


def _label_date(text, label):
    return _label_value(text, label)

def extract_fields(text: str, document_type=None) -> dict:
    """Extract supported fields from document text."""

    text = _clean_text(text or "")

    fields = {
        "name": _find_name(text),
        "income": _find_income(text),
        "marks": _find_marks(text),
    }

    born = _parse_dob(text)
    if born:
        fields["age"] = _age_from(born)

    # RATION CARD
    fields.update({
        "ration_card_number": _label_value(text, "Card Number"),
        "head_of_family": _label_value(text, "Head of Family"),
        "family_members": _label_integer(text, "Family Members"),
        "ration_category": _label_value(text, "Card Category"),
    })

    # ADDRESS
    fields.update({
        "address": _label_value(text, "Address"),
        "house_number": _label_value(text, "House No"),
        "street": _label_value(text, "Street"),
        "area": _label_value(text, "Area"),
        "district": _label_value(text, "District"),
        "state": _label_value(text, "State"),
        "pincode": _label_value(text, "PIN Code"),
    })

    # BANK PASSBOOK — intentionally excludes account number
    fields.update({
        "bank_name": _label_value(text, "Bank Name"),
        "bank_branch": _label_value(text, "Branch"),
        "account_holder": _label_value(text, "Account Holder"),
        "account_type": _label_value(text, "Account Type"),
    })

    # SELF-DECLARATION — declarations are not independently verified
    fields.update({
        "declared_age": _label_integer(text, "Age"),
        "declared_income": _label_income(text, "Annual Family Income"),
        "declaration_date": _label_date(text, "Declaration Date"),
    })

    # Applicant Name is explicitly labelled in the new samples
    applicant_name = _label_value(text, "Applicant Name")
    if applicant_name:
        fields["name"] = applicant_name

    fields = {
        key: value
        for key, value in fields.items()
        if value is not None
    }

    # Restrict results to the fields belonging to this document type.
    if document_type and document_type in DOC_FIELDS:
        allowed = DOC_FIELDS[document_type]
        fields = {
            key: value
            for key, value in fields.items()
            if key in allowed
        }

    return fields
