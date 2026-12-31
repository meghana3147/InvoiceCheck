# The Invoice That Almost Got Paid: InvoiceCheck

## The problem, in my words

A city council receives hundreds of supplier invoices every week. Manually entering invoice information can lead to mistakes, incorrect payments, and duplicate invoice processing.

The main problem is not just extracting information from invoices. It is ensuring that the extracted information is accurate enough for a clerk to review and make a payment decision.

I developed InvoiceCheck, a web-based invoice verification system that extracts invoice details from PDF documents, checks important financial information, identifies duplicate invoices, and highlights invoices that require human attention.

The goal is to reduce manual effort while keeping a human involved in important payment decisions.

## Questions I asked (and the answers), and questions I'd still ask

I identified the following questions that I would ask the city council before implementing the system:

1. Do suppliers follow a standard invoice format, or are different layouts accepted?
2. Should the system support scanned invoices and handwritten documents?
3. Are different GST rates applicable to different suppliers or invoice items?
4. What information should be considered when identifying duplicate invoices?
5. Should the system integrate with the council's existing payment software?
6. Should different employees have separate permissions for reviewing and approving invoices?
7. Should the system maintain an audit trail of all approval and rejection decisions?

These questions would help clarify the council's actual business requirements.

## Assumptions I made

Since the answers were not available, I made the following assumptions:

- Invoices are uploaded as PDF documents.
- The current implementation extracts text from PDFs using PyMuPDF.
- The expected GST rate is 18% for the current validation logic.
- Invoice totals should match subtotal plus tax.
- Missing or inconsistent information should be flagged for human review.
- Duplicate invoices should not be saved again.
- The system should allow a clerk to manually approve or reject invoices.
- Human review is necessary before making final payment decisions.

## What I built and how to run it

### Project: InvoiceCheck

InvoiceCheck is a web-based automated invoice verification system developed using Python and Flask.

It allows users to upload PDF invoices, extract important invoice information, validate financial details, identify duplicate invoices, and review verification results through a dashboard.

### Features

- Upload individual PDF invoices.
- Batch upload multiple PDF invoices.
- Extract vendor name, invoice number, dates, and financial details.
- Validate invoice information.
- Check GST calculations and invoice totals.
- Validate line-item amounts when extracted.
- Detect duplicate invoices.
- Display verification results.
- Highlight invoices that need human review.
- Allow manual approval and rejection.
- Maintain invoice history.
- Export invoice records as CSV.
- Generate PDF verification reports.

### Technologies used

| Technology | Purpose |
|---|---|
| Python | Backend logic |
| Flask | Web application framework |
| PyMuPDF | PDF text extraction |
| SQLite | Database |
| HTML | Webpage structure |
| CSS | User interface styling |
| JavaScript | Frontend functionality |
| ReportLab | PDF report generation |
| Gunicorn | Production server |
| Render | Application deployment |
| GitHub | Source code management |

### Project structure

```text
InvoiceCheck/
│
├── web_app.py
├── extractor.py
├── verifier.py
├── database.py
├── helpers.py
├── requirements.txt
├── render.yaml
├── README.md
│
└── static/
    └── index.html
```

### Run locally

**1. Clone the repository**

```bash
git clone https://github.com/meghana3147/InvoiceCheck.git
cd InvoiceCheck
```

**2. Create a virtual environment**

```bash
python -m venv venv
```

**3. Activate the environment (Windows PowerShell)**

```powershell
.\venv\Scripts\Activate.ps1
```

**4. Install dependencies**

```bash
pip install -r requirements.txt
```

**5. Start the application**

```bash
python web_app.py
```

Open the following URL in your browser:

```text
http://127.0.0.1:5000
```

## How I checked it works

I tested the application using multiple PDF invoices, including valid invoices, invoices with incorrect information, invoices with missing details, and duplicate invoices.

### Verification log

| Test | Invoice / Scenario | Result |
|---|---|---|
| 1 | sample_invoice.pdf | Safe to Review; all 9 checks passed |
| 2 | sample_invoice2.pdf | Safe to Review; all 9 checks passed |
| 3 | Incorrect GST Invoice.pdf | GST mismatch detected; Needs Human Review |
| 4 | Incorrect Line-Item Amount.pdf | Line-item validation failed; Needs Human Review |
| 5 | Messy Invoice Layout.pdf | Details extracted; Safe to Review |
| 6 | Missing Invoice Number.pdf | Missing invoice number detected; Needs Human Review |
| 7 | Uploading sample_invoice.pdf again | Duplicate detected |
| 8 | normal_invoice.pdf | Line-item extraction incomplete; Needs Human Review |
| 9 | normal_invoice1.pdf | Safe to Review; all 9 checks passed |
| 10 | Sunrise Furniture Works (SFW-2026-088) | Manually rejected; dashboard statistics updated |

### What the tool got wrong and how I checked it

- **Incorrect GST invoice:** The system identified a mismatch between the expected and extracted tax amounts. I checked the invoice's displayed tax amount against the validation result.
- **Incorrect line-item amount:** The system flagged the line-item calculation. I compared the extracted amounts with the values printed in the PDF.
- **Missing invoice number:** The system identified the missing invoice number and marked the invoice for human review.
- **Normal invoice with incomplete extraction:** The system could not extract sufficient line-item information. Rather than treating it as fully verified, it required human review.
- **Messy invoice layout:** The system extracted sufficient information and passed the implemented checks.
- **Duplicate invoice:** I uploaded an already processed invoice again and checked that the system detected the duplicate.
- **Manual rejection:** I selected the Sunrise Furniture Works invoice and manually rejected it. I verified that the status changed to Rejected and the dashboard statistics were updated.

These tests helped identify both successful validation cases and situations where automated extraction needs human assistance.

## How I used AI tools

I used ChatGPT as a development assistant throughout the project.

AI assistance included:

- Understanding the challenge requirements.
- Planning the project structure and implementation.
- Debugging Python and Flask code.
- Improving invoice validation logic.
- Troubleshooting PDF extraction and batch upload behaviour.
- Preparing deployment configuration.
- Reviewing and improving project documentation.

I reviewed and tested the implementation rather than relying blindly on generated suggestions. The final responsibility for the submitted code and project decisions remains mine.

## Known limitations

- Scanned PDFs and image-based invoices are not supported because OCR is not implemented.
- Complex invoice layouts may result in incomplete data extraction.
- The current GST validation logic assumes an 18% GST rate.
- Some invoices may require manual verification when information is missing or unclear.
- The current deployment uses SQLite. Data persistence across Render instance restarts or redeployments is not guaranteed on the free instance.

## What I'd do next with more time

If I had additional development time, I would:

1. Add OCR support for scanned invoices.
2. Improve extraction accuracy for different invoice layouts.
3. Support multiple GST rates and tax structures.
4. Improve duplicate detection using vendor, invoice number, date, and amount.
5. Add user authentication and role-based access.
6. Integrate a persistent cloud database.
7. Add an audit trail for invoice approval and rejection.
8. Integrate the system with existing accounting and payment software.

## Demo

**Live Application:** https://invoicecheck-qlxp.onrender.com

**GitHub Repository:** https://github.com/meghana3147/InvoiceCheck

**Demo Video:** https://drive.google.com/file/d/1HR0yCriZcJdebnIbcZYhF-qIKB_FkPuV/view?usp=sharing

---

**Project:** InvoiceCheck  
**Challenge:** The Invoice That Almost Got Paid  
**Role:** Associate Developer – Early Careers
