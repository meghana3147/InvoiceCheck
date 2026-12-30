
import fitz
import re
from datetime import datetime


# =====================================================
# EXTRACT TEXT FROM PDF
# =====================================================

def extract_text_from_pdf(pdf_file):

    document = None

    try:
        pdf_bytes = pdf_file.read()

        if not pdf_bytes:
            return "PDF extraction failed: Empty file."

        document = fitz.open(
            stream=pdf_bytes,
            filetype="pdf"
        )

        if document.is_encrypted:
            return "PDF extraction failed: Password-protected PDF."

        text_parts = []

        for page in document:
            text_parts.append(page.get_text("text"))

        text = "\n".join(text_parts)

        if not text.strip():
            return "No text found in PDF. OCR may be required."

        return text

    except Exception as e:
        return f"PDF extraction failed: {str(e)}"

    finally:
        if document is not None:
            document.close()


# =====================================================
# CLEAN INVOICE NUMBER
# =====================================================

def clean_invoice_number(value):

    if value is None:
        return ""

    value = str(value).strip()

    invalid_values = {
        "not", "n/a", "na", "none", "null",
        "missing", "not available", "not provided",
        "not applicable", "-"
    }

    if value.lower() in invalid_values:
        return ""

    return value.strip(" :#-")


# =====================================================
# CONVERT TEXT TO NUMBER
# =====================================================

def parse_number(value):

    if value is None:
        raise ValueError("Amount is missing")

    value = str(value).strip()

    value = re.sub(
        r"[₹,\s]",
        "",
        value
    )

    if not re.fullmatch(r"-?\d+(?:\.\d{1,2})?", value):
        raise ValueError("Invalid amount")

    return float(value)


# =====================================================
# EXTRACT AMOUNT
# =====================================================

def extract_amount(pattern, text):

    if not text:
        return 0.0

    match = re.search(
        pattern,
        text,
        re.IGNORECASE | re.MULTILINE
    )

    if match:

        try:
            value = match.group(1)

            if value is None:
                return 0.0

            return parse_number(value)

        except (ValueError, TypeError, IndexError):
            return 0.0

    return 0.0


# =====================================================
# EXTRACT DATE
# =====================================================

def extract_date(text):

    if text is None:
        return ""

    text = str(text).strip()

    if not text:
        return ""

    date_patterns = [
        r"\b\d{1,2}[-/]\d{1,2}[-/]\d{4}\b",
        r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b",
        r"\b\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}\b",
        r"\b[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}\b"
    ]

    formats = [
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d %b %Y",
        "%d %B %Y",
        "%b %d %Y",
        "%B %d %Y",
        "%b %d, %Y",
        "%B %d, %Y"
    ]

    for pattern in date_patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if not match:
            continue

        value = match.group(0)

        for fmt in formats:

            try:
                date_value = datetime.strptime(
                    value,
                    fmt
                )

                return date_value.strftime("%d-%m-%Y")

            except ValueError:
                continue

    return ""


# =====================================================
# EXTRACT LABELLED DATE
# =====================================================

def extract_labelled_date(text, label):

    if not text or not label:
        return ""

    # Capture a date after the specified label.
    pattern = (
        rf"(?:{label})"
        rf"\s*[:\-]?\s*"
        rf"("
        rf"\d{{1,2}}[-/]\d{{1,2}}[-/]\d{{4}}"
        rf"|\d{{4}}[-/]\d{{1,2}}[-/]\d{{1,2}}"
        rf"|\d{{1,2}}\s+[A-Za-z]{{3,9}}\s+\d{{4}}"
        rf"|[A-Za-z]{{3,9}}\s+\d{{1,2}},?\s+\d{{4}}"
        rf")"
    )

    try:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if not match:
            return ""

        date_text = match.group(1)

        if not date_text:
            return ""

        return extract_date(date_text)

    except (TypeError, AttributeError, IndexError):
        return ""


# =====================================================
# EXTRACT LINE ITEMS
# =====================================================

def extract_line_items(text):

    line_items = []

    if not text:
        return line_items

    # Locate item table
    item_section = re.search(
        r"\bItem\s+(?:Qty|Quantity)\s+Price\s+Amount\b"
        r"(.*?)(?=\b(?:Subtotal|Grand Total|Total)\b)",
        text,
        re.IGNORECASE | re.DOTALL
    )

    if not item_section:
        return line_items

    item_lines = [
        line.strip()
        for line in item_section.group(1).splitlines()
        if line.strip()
    ]

    i = 0

    while i < len(item_lines):

        # Format 1: Values on separate lines
        if i + 3 < len(item_lines):

            try:

                item_name = item_lines[i]

                quantity = parse_number(
                    item_lines[i + 1]
                )

                price = parse_number(
                    item_lines[i + 2]
                )

                amount = parse_number(
                    item_lines[i + 3]
                )

                if quantity > 0:

                    line_items.append({
                        "Item": item_name,
                        "Quantity": quantity,
                        "Price": price,
                        "Amount": amount
                    })

                    i += 4
                    continue

            except (ValueError, TypeError):
                pass

        # Format 2: Values on one line
        match = re.match(
            r"^(.+?)\s+"
            r"(\d+(?:\.\d+)?)\s+"
            r"([\d,]+(?:\.\d{1,2})?)\s+"
            r"([\d,]+(?:\.\d{1,2})?)$",
            item_lines[i]
        )

        if match:

            try:

                line_items.append({
                    "Item": match.group(1).strip(),
                    "Quantity": float(match.group(2)),
                    "Price": parse_number(match.group(3)),
                    "Amount": parse_number(match.group(4))
                })

                i += 1
                continue

            except (ValueError, TypeError):
                pass

        i += 1

    return line_items


# =====================================================
# EXTRACT INVOICE DETAILS
# =====================================================

def extract_invoice_details(text):

    if not isinstance(text, str):
        text = ""

    details = {
        "vendor": "",
        "invoice_number": "",
        "invoice_date": "",
        "due_date": "",
        "subtotal": 0.0,
        "tax": 0.0,
        "total": 0.0
    }

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    # -----------------------------------------
    # VENDOR
    # -----------------------------------------

    for line in lines[:10]:

        if not re.search(
            r"invoice|tax invoice|bill to|ship to|gstin|date|phone|email",
            line,
            re.IGNORECASE
        ):

            details["vendor"] = line
            break

    # -----------------------------------------
    # INVOICE NUMBER
    # -----------------------------------------

    patterns = [
        r"\bInvoice\s*(?:No\.?|Number|#)\s*[:#\-]?\s*([A-Za-z0-9][A-Za-z0-9/_\-]*)",
        r"\bBill\s*(?:No\.?|Number|#)\s*[:#\-]?\s*([A-Za-z0-9][A-Za-z0-9/_\-]*)"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:

            details["invoice_number"] = clean_invoice_number(
                match.group(1)
            )

            if details["invoice_number"]:
                break

    # -----------------------------------------
    # INVOICE DATE
    # -----------------------------------------

    details["invoice_date"] = extract_labelled_date(
        text,
        r"\bInvoice\s*Date\b|\bBill\s*Date\b"
    )

    # Fallback: search near invoice heading
    if not details["invoice_date"]:

        heading = re.search(
            r"\b(?:Tax\s+)?Invoice\b",
            text,
            re.IGNORECASE
        )

        if heading:

            nearby_text = text[
                heading.end():heading.end() + 250
            ]

            details["invoice_date"] = extract_date(
                nearby_text
            )

    # -----------------------------------------
    # DUE DATE
    # -----------------------------------------

    details["due_date"] = extract_labelled_date(
        text,
        r"\bDue\s*Date\b|\bPayment\s*Due\b"
    )

    # -----------------------------------------
    # SUBTOTAL
    # -----------------------------------------

    details["subtotal"] = extract_amount(
        r"\bSubtotal\b\s*[:₹\s]*"
        r"([\d,]+(?:\.\d{1,2})?)",
        text
    )

    # -----------------------------------------
    # GST / TAX
    # -----------------------------------------

    details["tax"] = extract_amount(
        r"\b(?:GST|Tax)\b\s*"
        r"(?:\([^)]*\))?\s*[:₹\s]*"
        r"([\d,]+(?:\.\d{1,2})?)",
        text
    )

    # -----------------------------------------
    # GRAND TOTAL
    # -----------------------------------------

    details["total"] = extract_amount(
        r"\b(?:Grand\s+Total|Invoice\s+Total|Amount\s+Payable)\b"
        r"\s*[:₹\s]*([\d,]+(?:\.\d{1,2})?)",
        text
    )

    # Fallback for simple Total label
    if details["total"] == 0:

        details["total"] = extract_amount(
            r"^[ \t]*Total\b\s*[:₹\s]*"
            r"([\d,]+(?:\.\d{1,2})?)",
            text
        )

    # -----------------------------------------
    # LINE ITEMS
    # -----------------------------------------

    line_items = extract_line_items(text)

    return details, line_items
