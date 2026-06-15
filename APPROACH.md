# Application Approach, Tools, and Assumptions

## Approach

This application was built as a standalone Flask MVP for reviewing alcohol label images against submitted application metadata. The workflow is intentionally simple:

1. Upload a single label or a batch of labels.
2. Extract label text locally with Tesseract OCR.
3. Parse likely compliance fields from the OCR text.
4. Compare detected values against supplied form, JSON, or CSV metadata.
5. Present explainable results for human review, including field-level matches, mismatches, missing data, OCR confidence, image quality warnings, and government warning validation.

The interface keeps single-label review and batch review as separate tabs. Batch jobs expose a dashboard, and each batch result can be opened to inspect the same detailed result view used for single-label analysis.

## Tools Used

- Python and Flask for the web application and routes.
- Tesseract OCR for local text extraction from label images.
- `pytesseract` as the Python wrapper around the Tesseract executable.
- Pillow for loading and preprocessing uploaded images.
- Standard Python libraries for CSV/JSON parsing, threading, and batch job management.
- HTML, CSS, and lightweight JavaScript for the browser UI.
- Python `unittest` for logic and route regression tests.
- ChatGPT and CodexAI for requirements documentation and code generation

## Assumptions

- The application runs in a trusted local or internal review environment.
- Tesseract is installed on the application host and is either available on `PATH`, configured with `TESSERACT_CMD`, or installed at the default Windows path.
- Uploaded labels are image files (`.png`, `.jpg`, or `.jpeg`). PDF upload is reserved in the UI but not enabled in this MVP.
- Batch job state can live in application process memory. A production multi-worker deployment would need shared storage or an external queue.
- OCR and field extraction are assistive, not authoritative. Compliance staff should review mismatches, low-confidence results, and warning-format findings.
- Government warning bold formatting is not machine-verified in this build, so otherwise valid warning text may still require visual review.
