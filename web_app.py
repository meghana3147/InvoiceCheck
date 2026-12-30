
import io
import logging
from pathlib import Path

from flask import Flask, request, jsonify, send_file, abort
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge, HTTPException

from extractor import extract_text_from_pdf, extract_invoice_details
from verifier import verify_invoice
from database import *
from helpers import (
    find_duplicate_invoice,
    create_pdf_report,
    create_invoice_csv
)


# =====================================================
# APPLICATION CONFIGURATION
# =====================================================

app = Flask(__name__, static_folder="static")

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
app.config["JSON_SORT_KEYS"] = False

logging.basicConfig(level=logging.INFO)
app.logger.setLevel(logging.INFO)

ALLOWED_EXTENSION = ".pdf"

# Initialize database
init_db()


# =====================================================
# ERROR HANDLING
# =====================================================

@app.errorhandler(RequestEntityTooLarge)
def file_too_large(error):
    return jsonify(
        error="File size must not exceed 10 MB."
    ), 413


@app.errorhandler(400)
def bad_request(error):
    return jsonify(
        error="Invalid request."
    ), 400


@app.errorhandler(403)
def forbidden(error):
    return jsonify(
        error="Access forbidden."
    ), 403


@app.errorhandler(404)
def not_found(error):
    return jsonify(
        error="Requested resource not found."
    ), 404


@app.errorhandler(500)
def internal_error(error):
    app.logger.exception("Internal server error")

    return jsonify(
        error="An internal server error occurred."
    ), 500


# =====================================================
# INVOICE ANALYSIS
# =====================================================

def analyse(data, items, others):

    checks, _, _ = verify_invoice(
        {**data, "line_items": items},
        []
    )

    # Remove duplicate check from verifier
    checks = [
        c for c in checks
        if c.get("Check") != "Duplicate Invoice"
    ]

    # Check duplicate invoices
    dup = find_duplicate_invoice(
        data,
        others
    ) is not None

    checks.append({
        "Check": "Duplicate Invoice",
        "Status": "Needs Review" if dup else "Passed",
        "Message": (
            "A matching invoice already exists."
            if dup
            else "No matching invoice found."
        )
    })

    issues = [
        c.get("Message", "Validation issue found.")
        for c in checks
        if c.get("Status") != "Passed"
    ]

    total_checks = len(checks)

    score = (
        round(
            100 * (total_checks - len(issues)) / total_checks,
            1
        )
        if total_checks else 0
    )

    status = (
        "Needs Human Review"
        if issues
        else "Safe to Review"
    )

    return checks, issues, status, score, dup


# =====================================================
# DATABASE RECORDS
# =====================================================

def records():

    rows = get_all_invoices()

    for r in rows:

        other_records = [
            o for o in rows
            if o["id"] != r["id"]
        ]

        checks, issues, status, score, dup = analyse(
            r,
            r.get("line_items", []),
            other_records
        )

        r["checks"] = checks
        r["issues"] = issues
        r["score"] = score
        r["duplicate"] = dup

    return rows


# =====================================================
# HOME PAGE
# =====================================================

@app.get("/")
def home():

    return app.send_static_file("index.html")


# =====================================================
# GET ALL INVOICES
# =====================================================

@app.get("/api/invoices")
def invoices():

    try:

        return jsonify(records())

    except Exception:

        app.logger.exception(
            "Unable to retrieve invoices"
        )

        return jsonify(
            error="Unable to retrieve invoice records."
        ), 500


# =====================================================
# UPLOAD AND VERIFY PDF
# =====================================================

@app.post("/api/upload")
def upload():

    try:

        # Check uploaded file
        if "file" not in request.files:

            return jsonify(
                error="Please select an invoice PDF."
            ), 400

        f = request.files["file"]

        if not f.filename:

            return jsonify(
                error="No file selected."
            ), 400

        filename = secure_filename(f.filename)

        if not filename:

            return jsonify(
                error="Invalid filename."
            ), 400

        if Path(filename).suffix.lower() != ".pdf":

            return jsonify(
                error="Only PDF files are allowed."
            ), 400

        app.logger.info(
            "Processing invoice: %s",
            filename
        )

        # Extract PDF text
        text = extract_text_from_pdf(f)

        if not text or text.startswith(
            ("PDF extraction failed", "No text found")
        ):

            return jsonify(
                error=text or "Unable to extract text from PDF."
            ), 400

        # Extract invoice details
        data, items = extract_invoice_details(text)

        if not isinstance(data, dict):

            return jsonify(
                error="Unable to extract invoice details."
            ), 422

        if not isinstance(items, list):
            items = []

        # Get existing invoices
        existing_invoices = get_all_invoices()

        # Validate invoice
        checks, issues, status, score, dup = analyse(
            data,
            items,
            existing_invoices
        )

        # Save invoice if not duplicate
        saved = False

        message = (
            "Duplicate invoice detected. "
            "Not saved again."
        )

        if not dup:

            saved, message = save_invoice(
                {
                    **data,
                    "status": status
                },
                items
            )

        app.logger.info(
            "Invoice processed. Status: %s, Saved: %s",
            status,
            saved
        )

        return jsonify(
            data=data,
            items=items,
            checks=checks,
            issues=issues,
            status=status,
            score=score,
            text=text,
            saved=saved,
            message=message
        )

    except Exception as e:

        app.logger.exception(
            "Invoice upload failed: %s",
            e
        )

        # Return actual error to help with debugging
        return jsonify(
            error=str(e)
        ), 500


# =====================================================
# HUMAN REVIEW DECISION
# =====================================================

@app.post("/api/decision/<int:i>")
def decision(i):

    try:

        body = request.get_json(silent=True)

        if not isinstance(body, dict):

            return jsonify(
                ok=False,
                message="Invalid request data."
            ), 400

        decision_value = body.get("decision")

        allowed_decisions = {
            "Approved",
            "Rejected",
            "Needs Human Review"
        }

        if decision_value not in allowed_decisions:

            return jsonify(
                ok=False,
                message="Invalid decision."
            ), 400

        reason = body.get("reason", "")

        if not isinstance(reason, str):

            return jsonify(
                ok=False,
                message="Invalid decision reason."
            ), 400

        ok, message = update_invoice_decision(
            i,
            decision_value,
            reason
        )

        return jsonify(
            ok=ok,
            message=message
        )

    except Exception:

        app.logger.exception(
            "Decision update failed"
        )

        return jsonify(
            ok=False,
            message="Unable to update invoice decision."
        ), 500


# =====================================================
# CLEAR INVOICE HISTORY
# =====================================================

@app.post("/api/clear")
def clear():

    try:

        ok, message = clear_all_invoices()

        return jsonify(
            ok=ok,
            message=message
        )

    except Exception:

        app.logger.exception(
            "Unable to clear invoices"
        )

        return jsonify(
            ok=False,
            message="Unable to clear invoice history."
        ), 500


# =====================================================
# EXPORT CSV
# =====================================================

@app.get("/api/export.csv")
def export():

    try:

        csv_data = create_invoice_csv(
            get_all_invoices()
        )

        return send_file(
            io.BytesIO(csv_data),
            mimetype="text/csv",
            as_attachment=True,
            download_name="invoice_history.csv"
        )

    except Exception:

        app.logger.exception(
            "CSV export failed"
        )

        return jsonify(
            error="Unable to export invoice history."
        ), 500


# =====================================================
# GENERATE PDF REPORT
# =====================================================

@app.get("/api/report/<int:i>.pdf")
def report(i):

    try:

        invoice = next(
            (
                r for r in records()
                if r["id"] == i
            ),
            None
        )

        if invoice is None:
            abort(404)

        issues = [
            c["Message"]
            for c in invoice["checks"]
            if c["Status"] != "Passed"
        ]

        pdf = create_pdf_report(
            invoice,
            invoice.get("line_items", []),
            invoice["checks"],
            issues,
            invoice["status"]
        )

        return send_file(
            io.BytesIO(pdf),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"invoice_{i}_report.pdf"
        )

    except HTTPException:
        raise

    except Exception:

        app.logger.exception(
            "PDF report generation failed"
        )

        return jsonify(
            error="Unable to generate invoice report."
        ), 500


# =====================================================
# RUN APPLICATION
# =====================================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
