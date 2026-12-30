
import re


# ========================================
# CONFIGURATION
# ========================================

EXPECTED_GST_RATE = 18.0
TOLERANCE = 0.01


# ========================================
# CLEAN INVOICE NUMBER
# ========================================

def clean_invoice_number(value):

    if not value:
        return ""

    value = str(value).strip()

    invalid_values = {
        "not",
        "n/a",
        "na",
        "none",
        "null",
        "missing",
        "not available",
        "not provided",
        "not applicable",
        "-"
    }

    if value.casefold() in invalid_values:
        return ""

    return value.strip(" :#-")


# ========================================
# SAFE NUMBER CONVERSION
# ========================================

def to_number(value):

    try:

        if value is None or value == "":
            return None

        cleaned = (
            str(value)
            .replace(",", "")
            .replace("₹", "")
            .strip()
        )

        number = float(cleaned)

        if not is_valid_number(number):
            return None

        return number

    except (ValueError, TypeError):
        return None


def is_valid_number(value):

    import math

    return math.isfinite(value)


# ========================================
# ADD VERIFICATION CHECK
# ========================================

def add_check(checks, issues, name, passed, success_message,
              failure_message):

    status = "Passed" if passed else "Needs Review"

    message = success_message if passed else failure_message

    checks.append({
        "Check": name,
        "Status": status,
        "Message": message
    })

    if not passed:
        issues.append(failure_message)


# ========================================
# VERIFY INVOICE
# ========================================

def verify_invoice(details, previous_invoices):

    checks = []
    issues = []

    if not isinstance(details, dict):
        details = {}

    if not isinstance(previous_invoices, list):
        previous_invoices = []

    # ====================================
    # EXTRACT INVOICE DETAILS
    # ====================================

    vendor = str(
        details.get("vendor") or ""
    ).strip()

    invoice_number = clean_invoice_number(
        details.get("invoice_number")
    )

    invoice_date = str(
        details.get("invoice_date") or ""
    ).strip()

    subtotal = to_number(
        details.get("subtotal")
    )

    tax = to_number(
        details.get("tax")
    )

    total = to_number(
        details.get("total")
    )

    # ====================================
    # REQUIRED FIELD VALIDATION
    # ====================================

    required_fields = {
        "Vendor": bool(vendor),
        "Invoice Number": bool(invoice_number),
        "Invoice Date": bool(invoice_date),
        "Total": total is not None and total > 0
    }

    for field, valid in required_fields.items():

        add_check(
            checks,
            issues,
            field,
            valid,
            f"{field} is available.",
            f"{field} is missing or invalid."
        )

    # ====================================
    # INVOICE NUMBER FORMAT
    # ====================================

    if not invoice_number:

        add_check(
            checks,
            issues,
            "Invoice Number Format",
            False,
            "",
            "Cannot validate format because invoice number is missing."
        )

    else:

        valid_format = bool(
            re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9/_-]*",
                invoice_number
            )
        )

        add_check(
            checks,
            issues,
            "Invoice Number Format",
            valid_format,
            "Invoice number format looks valid.",
            "Invoice number contains unusual characters."
        )

    # ====================================
    # AMOUNT VALIDATION
    # ====================================

    amounts_valid = (
        subtotal is not None
        and tax is not None
        and total is not None
        and subtotal >= 0
        and tax >= 0
        and total > 0
    )

    # ====================================
    # TOTAL CALCULATION
    # ====================================

    if amounts_valid:

        calculated_total = subtotal + tax

        difference = abs(
            calculated_total - total
        )

        total_valid = difference <= TOLERANCE

        add_check(
            checks,
            issues,
            "Total Calculation",
            total_valid,
            "Subtotal + tax matches the invoice total.",
            (
                f"Expected total: ₹{calculated_total:,.2f}. "
                f"Invoice total: ₹{total:,.2f}. "
                f"Difference: ₹{difference:,.2f}."
            )
        )

    else:

        add_check(
            checks,
            issues,
            "Total Calculation",
            False,
            "",
            "Subtotal, tax, or total is missing or invalid."
        )

    # ====================================
    # GST VALIDATION
    # ====================================

    if (
        subtotal is not None
        and tax is not None
        and subtotal > 0
        and tax >= 0
    ):

        expected_gst = (
            subtotal * EXPECTED_GST_RATE / 100
        )

        gst_difference = abs(
            expected_gst - tax
        )

        gst_valid = (
            gst_difference <= TOLERANCE
        )

        add_check(
            checks,
            issues,
            "GST Validation",
            gst_valid,
            (
                f"GST amount matches the expected "
                f"{EXPECTED_GST_RATE:.0f}% rate."
            ),
            (
                f"Expected GST ({EXPECTED_GST_RATE:.0f}%): "
                f"₹{expected_gst:,.2f}. "
                f"Actual GST: ₹{tax:,.2f}. "
                f"Difference: ₹{gst_difference:,.2f}."
            )
        )

    else:

        add_check(
            checks,
            issues,
            "GST Validation",
            False,
            "",
            "Unable to verify GST amount."
        )

    # ====================================
    # LINE ITEM VALIDATION
    # ====================================

    line_items = details.get("line_items", [])

    if not isinstance(line_items, list):
        line_items = []

    if not line_items:

        add_check(
            checks,
            issues,
            "Line Item Validation",
            False,
            "",
            "No invoice line items were extracted."
        )

    else:

        line_item_issues = []

        calculated_items_total = 0.0

        for index, item in enumerate(line_items, start=1):

            if not isinstance(item, dict):

                line_item_issues.append(
                    f"Line item {index} has invalid data."
                )

                continue

            quantity = to_number(
                item.get("Quantity")
            )

            price = to_number(
                item.get("Price")
            )

            amount = to_number(
                item.get("Amount")
            )

            item_name = str(
                item.get("Item") or f"Item {index}"
            )

            if (
                quantity is None
                or price is None
                or amount is None
                or quantity <= 0
                or price < 0
                or amount < 0
            ):

                line_item_issues.append(
                    f"{item_name}: invalid quantity, price, or amount."
                )

                continue

            expected_amount = quantity * price

            if abs(expected_amount - amount) > TOLERANCE:

                line_item_issues.append(
                    f"{item_name}: amount calculation mismatch."
                )

            calculated_items_total += amount

        if subtotal is None:

            line_item_issues.append(
                "Unable to compare line items because subtotal is missing."
            )

        elif abs(
            calculated_items_total - subtotal
        ) > TOLERANCE:

            line_item_issues.append(
                "Line items total does not match invoice subtotal."
            )

        line_items_valid = len(line_item_issues) == 0

        add_check(
            checks,
            issues,
            "Line Item Validation",
            line_items_valid,
            "All item calculations and subtotal match.",
            "Line item calculations or subtotal require attention."
        )

        if not line_items_valid:
            issues.extend(line_item_issues)

    # ====================================
    # DUPLICATE INVOICE VALIDATION
    # ====================================

    # Duplicate detection is handled centrally by helpers.py
    # and web_app.py to avoid inconsistent duplicate results.

    checks.append({
        "Check": "Duplicate Invoice",
        "Status": "Passed",
        "Message": "Duplicate verification is handled separately."
    })

    # ====================================
    # FINAL VERIFICATION STATUS
    # ====================================

    status = (
        "Needs Human Review"
        if issues
        else "Safe to Review"
    )

    return checks, issues, status
