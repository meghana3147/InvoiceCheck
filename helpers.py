
import csv
import io
import re
import os
import unicodedata

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle
)
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.enums import TA_CENTER
from xml.sax.saxutils import escape


# ----------------------------------------
# REGISTER PDF FONT
# ----------------------------------------

def register_pdf_fonts():

    font_candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]

    registered = pdfmetrics.getRegisteredFontNames()

    for font_path in font_candidates:

        try:

            if os.path.exists(font_path):

                if "InvoiceFont" not in registered:

                    pdfmetrics.registerFont(
                        TTFont("InvoiceFont", font_path)
                    )

                return "InvoiceFont"

        except Exception:
            continue

    return "Helvetica"


# ----------------------------------------
# NUMBER CONVERSION
# ----------------------------------------

def to_number(value):

    try:

        if value is None:
            return 0.0

        cleaned = (
            str(value)
            .replace(",", "")
            .replace("₹", "")
            .strip()
        )

        return float(cleaned)

    except (ValueError, TypeError):
        return 0.0


# ----------------------------------------
# CURRENCY FORMAT
# ----------------------------------------

def format_currency(value):

    amount = to_number(value)

    return f"Rs. {amount:,.2f}"


# ----------------------------------------
# NORMALIZE TEXT
# ----------------------------------------

def normalize_text(value):

    value = unicodedata.normalize(
        "NFKC",
        str(value or "")
    )

    value = re.sub(r"\s+", " ", value)

    return value.strip().casefold()


# ----------------------------------------
# CSV FORMULA PROTECTION
# ----------------------------------------

def safe_csv_value(value):

    value = str(value if value is not None else "")

    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value

    return value


# ----------------------------------------
# CREATE CSV REPORT
# ----------------------------------------

def create_invoice_csv(invoices):

    output = io.StringIO()

    fields = [
        "Invoice Number",
        "Vendor",
        "Invoice Date",
        "Due Date",
        "Subtotal",
        "Tax",
        "Total",
        "Status",
        "Rejection Reason",
        "Reviewed At",
        "Saved At"
    ]

    writer = csv.DictWriter(
        output,
        fieldnames=fields
    )

    writer.writeheader()

    for invoice in invoices:

        writer.writerow({

            "Invoice Number": safe_csv_value(
                invoice.get("invoice_number", "")
            ),

            "Vendor": safe_csv_value(
                invoice.get("vendor", "")
            ),

            "Invoice Date": safe_csv_value(
                invoice.get("invoice_date", "")
            ),

            "Due Date": safe_csv_value(
                invoice.get("due_date", "")
            ),

            "Subtotal": to_number(
                invoice.get("subtotal")
            ),

            "Tax": to_number(
                invoice.get("tax")
            ),

            "Total": to_number(
                invoice.get("total")
            ),

            "Status": safe_csv_value(
                invoice.get("status", "")
            ),

            "Rejection Reason": safe_csv_value(
                invoice.get("rejection_reason", "")
            ),

            "Reviewed At": safe_csv_value(
                invoice.get("reviewed_at", "")
            ),

            "Saved At": safe_csv_value(
                invoice.get("created_at", "")
            )
        })

    return output.getvalue().encode("utf-8-sig")


# ----------------------------------------
# FIND DUPLICATE INVOICE
# ----------------------------------------

def find_duplicate_invoice(
    invoice_data,
    previous_invoices
):

    vendor = normalize_text(
        invoice_data.get("vendor")
    )

    invoice_number = normalize_text(
        invoice_data.get("invoice_number")
    )

    invoice_date = normalize_text(
        invoice_data.get("invoice_date")
    )

    total = to_number(
        invoice_data.get("total")
    )

    subtotal = to_number(
        invoice_data.get("subtotal")
    )

    if not vendor:
        return None

    for old in previous_invoices:

        old_vendor = normalize_text(
            old.get("vendor")
        )

        old_number = normalize_text(
            old.get("invoice_number")
        )

        old_date = normalize_text(
            old.get("invoice_date")
        )

        old_total = to_number(
            old.get("total")
        )

        old_subtotal = to_number(
            old.get("subtotal")
        )

        # Match using vendor and invoice number
        if invoice_number and old_number:

            if (
                vendor == old_vendor
                and invoice_number == old_number
            ):
                return old

        # Fallback when invoice number is missing
        elif (
            not invoice_number
            and not old_number
            and invoice_date
            and vendor == old_vendor
            and invoice_date == old_date
            and abs(total - old_total) <= 0.01
            and abs(subtotal - old_subtotal) <= 0.01
        ):

            return old

    return None


# ----------------------------------------
# CREATE PDF REPORT
# ----------------------------------------

def create_pdf_report(
    invoice_data,
    line_items,
    checks,
    issues,
    final_status
):

    buffer = io.BytesIO()

    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm
    )

    font_name = register_pdf_fonts()

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            fontName=font_name,
            alignment=TA_CENTER,
            fontSize=19,
            textColor=colors.HexColor("#243B55"),
            spaceAfter=15
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportBody",
            parent=styles["BodyText"],
            fontName=font_name,
            fontSize=9,
            leading=14,
            wordWrap="CJK"
        )
    )

    elements = []

    # ------------------------------------
    # TITLE
    # ------------------------------------

    elements.append(
        Paragraph(
            "Invoice Verification Report",
            styles["ReportTitle"]
        )
    )

    elements.append(
        Paragraph(
            "Automated Invoice Analysis and Verification",
            styles["ReportBody"]
        )
    )

    elements.append(Spacer(1, 15))

    # ------------------------------------
    # INVOICE INFORMATION
    # ------------------------------------

    elements.append(
        Paragraph(
            "Invoice Information",
            styles["Heading2"]
        )
    )

    invoice_rows = [
        ["Field", "Value"],

        [
            "Vendor",
            escape(str(invoice_data.get("vendor") or "N/A"))
        ],

        [
            "Invoice Number",
            escape(str(invoice_data.get("invoice_number") or "Missing"))
        ],

        [
            "Invoice Date",
            escape(str(invoice_data.get("invoice_date") or "N/A"))
        ],

        [
            "Due Date",
            escape(str(invoice_data.get("due_date") or "N/A"))
        ],

        [
            "Subtotal",
            format_currency(invoice_data.get("subtotal"))
        ],

        [
            "Tax / GST",
            format_currency(invoice_data.get("tax"))
        ],

        [
            "Grand Total",
            format_currency(invoice_data.get("total"))
        ]
    ]

    invoice_table = Table(
        invoice_rows,
        colWidths=[55 * mm, 105 * mm]
    )

    invoice_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0),
             colors.HexColor("#243B55")),

            ("TEXTCOLOR", (0, 0), (-1, 0),
             colors.white),

            ("GRID", (0, 0), (-1, -1),
             0.5, colors.grey),

            ("PADDING", (0, 0), (-1, -1), 8),

            ("FONTNAME", (0, 0), (-1, -1), font_name),

            ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
        ])
    )

    elements.append(invoice_table)

    elements.append(Spacer(1, 20))

    # ------------------------------------
    # LINE ITEMS
    # ------------------------------------

    elements.append(
        Paragraph(
            "Invoice Line Items",
            styles["Heading2"]
        )
    )

    item_rows = [
        ["Item", "Quantity", "Price", "Amount"]
    ]

    for item in line_items or []:

        item_rows.append([

            Paragraph(
                escape(str(item.get("Item") or "N/A")),
                styles["ReportBody"]
            ),

            escape(str(item.get("Quantity", 0))),

            format_currency(item.get("Price")),

            format_currency(item.get("Amount"))
        ])

    if not line_items:

        item_rows.append([
            "No line items found",
            "",
            "",
            ""
        ])

    item_table = Table(
        item_rows,
        colWidths=[
            55 * mm,
            25 * mm,
            40 * mm,
            40 * mm
        ],
        repeatRows=1
    )

    item_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0),
             colors.HexColor("#243B55")),

            ("TEXTCOLOR", (0, 0), (-1, 0),
             colors.white),

            ("GRID", (0, 0), (-1, -1),
             0.5, colors.grey),

            ("PADDING", (0, 0), (-1, -1), 7),

            ("FONTNAME", (0, 0), (-1, -1), font_name),

            ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
        ])
    )

    elements.append(item_table)

    elements.append(Spacer(1, 20))

    # ------------------------------------
    # VERIFICATION RESULTS
    # ------------------------------------

    elements.append(
        Paragraph(
            "Verification Results",
            styles["Heading2"]
        )
    )

    for check in checks or []:

        result = (
            f"<b>{escape(str(check.get('Check', 'Check')))}</b>: "
            f"{escape(str(check.get('Status', 'N/A')))} - "
            f"{escape(str(check.get('Message', '')))}"
        )

        elements.append(
            Paragraph(
                result,
                styles["ReportBody"]
            )
        )

        elements.append(Spacer(1, 6))

    # ------------------------------------
    # DETECTED ISSUES
    # ------------------------------------

    elements.append(
        Paragraph(
            "Detected Issues",
            styles["Heading2"]
        )
    )

    if issues:

        for issue in issues:

            elements.append(
                Paragraph(
                    "• " + escape(str(issue)),
                    styles["ReportBody"]
                )
            )

    else:

        elements.append(
            Paragraph(
                "No issues detected.",
                styles["ReportBody"]
            )
        )

    elements.append(Spacer(1, 15))

    # ------------------------------------
    # HUMAN REVIEW DETAILS
    # ------------------------------------

    rejection_reason = invoice_data.get(
        "rejection_reason", ""
    )

    reviewed_at = invoice_data.get(
        "reviewed_at", ""
    )

    if rejection_reason or reviewed_at:

        elements.append(
            Paragraph(
                "Human Review",
                styles["Heading2"]
            )
        )

        if reviewed_at:

            elements.append(
                Paragraph(
                    "<b>Reviewed At:</b> "
                    + escape(str(reviewed_at)),
                    styles["ReportBody"]
                )
            )

        if rejection_reason:

            elements.append(
                Paragraph(
                    "<b>Rejection Reason:</b> "
                    + escape(str(rejection_reason)),
                    styles["ReportBody"]
                )
            )

        elements.append(Spacer(1, 15))

    # ------------------------------------
    # FINAL STATUS
    # ------------------------------------

    elements.append(
        Paragraph(
            "Final Verification Status",
            styles["Heading2"]
        )
    )

    elements.append(
        Paragraph(
            f"<b>{escape(str(final_status))}</b>",
            styles["Heading3"]
        )
    )

    elements.append(Spacer(1, 15))

    # ------------------------------------
    # DISCLAIMER
    # ------------------------------------

    elements.append(
        Paragraph(
            "Note: Automated verification does not authorize payment. "
            "Final approval requires human review.",
            styles["ReportBody"]
        )
    )

    # ------------------------------------
    # GENERATE PDF
    # ------------------------------------

    pdf.build(elements)

    buffer.seek(0)

    return buffer.getvalue()
