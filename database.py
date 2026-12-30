
import sqlite3
import json
import os
from datetime import datetime


# ========================================
# DATABASE CONFIGURATION
# ========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATABASE_NAME = os.path.join(
    BASE_DIR,
    "invoices.db"
)

VALID_STATUSES = {
    "Safe to Review",
    "Needs Human Review",
    "Approved",
    "Rejected"
}


# ========================================
# DATABASE CONNECTION
# ========================================

def get_connection():

    connection = sqlite3.connect(
        DATABASE_NAME,
        timeout=30
    )

    connection.row_factory = sqlite3.Row

    return connection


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

    return value


# ========================================
# INITIALIZE DATABASE
# ========================================

def init_db():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS invoices (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                vendor TEXT NOT NULL,

                invoice_number TEXT NOT NULL DEFAULT '',

                invoice_date TEXT,

                due_date TEXT,

                subtotal REAL,

                tax REAL,

                total REAL,

                status TEXT,

                line_items TEXT,

                created_at TEXT,

                rejection_reason TEXT DEFAULT '',

                reviewed_at TEXT DEFAULT ''
            )
        """)

        # Check existing columns.

        cursor.execute("""
            PRAGMA table_info(invoices)
        """)

        existing_columns = [
            column["name"]
            for column in cursor.fetchall()
        ]

        # Add missing columns.

        if "rejection_reason" not in existing_columns:

            cursor.execute("""
                ALTER TABLE invoices
                ADD COLUMN rejection_reason TEXT DEFAULT ''
            """)

        if "reviewed_at" not in existing_columns:

            cursor.execute("""
                ALTER TABLE invoices
                ADD COLUMN reviewed_at TEXT DEFAULT ''
            """)

        # Correct invalid invoice numbers.

        cursor.execute("""
            UPDATE invoices

            SET invoice_number = '',
                status = 'Needs Human Review'

            WHERE LOWER(TRIM(invoice_number)) IN (
                'not',
                'n/a',
                'na',
                'none',
                'null',
                'missing',
                'not available',
                'not provided',
                'not applicable',
                '-'
            )

            AND status NOT IN ('Approved', 'Rejected')
        """)

        # Remove old unique indexes.

        cursor.execute("""
            DROP INDEX IF EXISTS unique_vendor_invoice
        """)

        cursor.execute("""
            DROP INDEX IF EXISTS idx_unique_vendor_invoice
        """)

        # Prevent duplicate valid invoice numbers
        # for the same vendor.

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_unique_vendor_invoice

            ON invoices (
                LOWER(TRIM(vendor)),
                LOWER(TRIM(invoice_number))
            )

            WHERE TRIM(invoice_number) <> ''
        """)

        connection.commit()

    except sqlite3.Error:
        connection.rollback()
        raise

    finally:

        connection.close()


# ========================================
# SAVE INVOICE
# ========================================

def save_invoice(invoice_data, line_items):

    vendor = str(
        invoice_data.get("vendor") or ""
    ).strip()

    invoice_number = clean_invoice_number(
        invoice_data.get("invoice_number")
    )

    if not vendor:

        return False, "Vendor name is required."

    # Missing invoice number always requires review.

    if not invoice_number:

        invoice_status = "Needs Human Review"

    else:

        invoice_status = str(
            invoice_data.get("status") or "Needs Human Review"
        ).strip()

        if invoice_status not in VALID_STATUSES:

            invoice_status = "Needs Human Review"

    connection = get_connection()

    try:

        cursor = connection.cursor()

        # Additional duplicate protection.

        if invoice_number:

            cursor.execute("""
                SELECT id
                FROM invoices

                WHERE LOWER(TRIM(vendor)) = LOWER(TRIM(?))

                AND LOWER(TRIM(invoice_number)) = LOWER(TRIM(?))

                LIMIT 1

            """, (
                vendor,
                invoice_number
            ))

            if cursor.fetchone():

                return False, (
                    "This invoice already exists for this vendor."
                )

        cursor.execute("""
            INSERT INTO invoices (

                vendor,
                invoice_number,
                invoice_date,
                due_date,
                subtotal,
                tax,
                total,
                status,
                line_items,
                created_at,
                rejection_reason,
                reviewed_at

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        """, (

            vendor,

            invoice_number,

            invoice_data.get("invoice_date", ""),

            invoice_data.get("due_date", ""),

            invoice_data.get("subtotal", 0),

            invoice_data.get("tax", 0),

            invoice_data.get("total", 0),

            invoice_status,

            json.dumps(line_items or []),

            datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            ),

            "",

            ""

        ))

        connection.commit()

        return True, (
            f"Invoice saved successfully! Status: {invoice_status}"
        )

    except sqlite3.IntegrityError:

        return False, (
            "This invoice already exists for this vendor."
        )

    except sqlite3.Error as error:

        return False, f"Database error: {error}"

    finally:

        connection.close()


# ========================================
# UPDATE INVOICE STATUS
# ========================================

def update_invoice_status(
    vendor,
    invoice_number,
    status
):

    vendor = str(vendor or "").strip()

    invoice_number = clean_invoice_number(
        invoice_number
    )

    if not vendor or not invoice_number:

        return False

    if status not in VALID_STATUSES:

        return False

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            UPDATE invoices

            SET status = ?

            WHERE LOWER(TRIM(vendor)) = LOWER(TRIM(?))

            AND LOWER(TRIM(invoice_number)) = LOWER(TRIM(?))

            AND status NOT IN ('Approved', 'Rejected')

        """, (
            status,
            vendor,
            invoice_number
        ))

        connection.commit()

        return cursor.rowcount > 0

    except sqlite3.Error as error:

        print(f"Database update error: {error}")

        return False

    finally:

        connection.close()


# ========================================
# APPROVE OR REJECT INVOICE
# ========================================

def update_invoice_decision(
    invoice_id,
    decision,
    rejection_reason=""
):

    if decision not in ["Approved", "Rejected"]:

        return False, "Invalid decision."

    rejection_reason = str(
        rejection_reason or ""
    ).strip()

    if decision == "Rejected" and not rejection_reason:

        return False, "Please provide a rejection reason."

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            UPDATE invoices

            SET status = ?,
                rejection_reason = ?,
                reviewed_at = ?

            WHERE id = ?

            AND status IN (
                'Safe to Review',
                'Needs Human Review'
            )

        """, (

            decision,

            rejection_reason if decision == "Rejected" else "",

            datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            ),

            invoice_id

        ))

        connection.commit()

        if cursor.rowcount == 1:

            return True, (
                f"Invoice {decision.lower()} successfully!"
            )

        return False, (
            "Invoice was not updated. "
            "It may already have a final decision."
        )

    except sqlite3.Error as error:

        return False, f"Database error: {error}"

    finally:

        connection.close()


# ========================================
# GET ALL INVOICES
# ========================================

def get_all_invoices():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM invoices
            ORDER BY id DESC
        """)

        invoices = []

        for row in cursor.fetchall():

            invoice = dict(row)

            try:

                invoice["line_items"] = json.loads(
                    invoice.get("line_items") or "[]"
                )

                if not isinstance(
                    invoice["line_items"],
                    list
                ):

                    invoice["line_items"] = []

            except (ValueError, TypeError):

                invoice["line_items"] = []

            invoices.append(invoice)

        return invoices

    finally:

        connection.close()


# ========================================
# DASHBOARD SUMMARY
# ========================================

def get_invoice_summary():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT

                COUNT(*) AS total,

                SUM(
                    CASE
                        WHEN status = 'Safe to Review'
                        THEN 1 ELSE 0
                    END
                ) AS safe_count,

                SUM(
                    CASE
                        WHEN status = 'Needs Human Review'
                        THEN 1 ELSE 0
                    END
                ) AS review_count,

                SUM(
                    CASE
                        WHEN status = 'Approved'
                        THEN 1 ELSE 0
                    END
                ) AS approved_count,

                SUM(
                    CASE
                        WHEN status = 'Rejected'
                        THEN 1 ELSE 0
                    END
                ) AS rejected_count

            FROM invoices
        """)

        result = cursor.fetchone()

        return {

            "total": result["total"] or 0,

            "safe": result["safe_count"] or 0,

            "review": result["review_count"] or 0,

            "approved": result["approved_count"] or 0,

            "rejected": result["rejected_count"] or 0

        }

    finally:

        connection.close()


# ========================================
# VENDOR-WISE SUMMARY
# ========================================

def get_vendor_summary():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT

                vendor,

                COUNT(*) AS invoice_count,

                SUM(total) AS total_amount,

                SUM(
                    CASE
                        WHEN status = 'Safe to Review'
                        THEN 1 ELSE 0
                    END
                ) AS safe_count,

                SUM(
                    CASE
                        WHEN status = 'Needs Human Review'
                        THEN 1 ELSE 0
                    END
                ) AS review_count,

                SUM(
                    CASE
                        WHEN status = 'Approved'
                        THEN 1 ELSE 0
                    END
                ) AS approved_count,

                SUM(
                    CASE
                        WHEN status = 'Rejected'
                        THEN 1 ELSE 0
                    END
                ) AS rejected_count

            FROM invoices

            GROUP BY LOWER(TRIM(vendor))

            ORDER BY total_amount DESC

        """)

        return [
            dict(row)
            for row in cursor.fetchall()
        ]

    finally:

        connection.close()


# ========================================
# CLEAR ALL INVOICE RECORDS
# ========================================

def clear_all_invoices():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM invoices
        """)

        deleted_count = cursor.rowcount

        cursor.execute("""
            DELETE FROM sqlite_sequence
            WHERE name = 'invoices'
        """)

        connection.commit()

        return True, (
            f"Successfully deleted {deleted_count} invoice records. "
            f"Database: {DATABASE_NAME}"
        )

    except sqlite3.Error as error:

        connection.rollback()

        return False, f"Database error: {error}"

    finally:

        connection.close()
