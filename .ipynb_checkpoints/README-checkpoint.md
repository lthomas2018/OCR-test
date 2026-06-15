# Alcohol Label Verification MVP

This repository contains a standalone MVP prototype for AI-assisted alcohol label verification. It uses local Tesseract OCR to extract text from label images, compares the detected fields to application data, and highlights explainable compliance findings for human review.

## What the MVP includes

- Single-label upload for `.png`, `.jpg`, and `.jpeg` files
- Batch upload with asynchronous progress polling
- Application data entry by form plus optional CSV or JSON metadata upload
- OCR extraction for the core fields in the take-home brief
- Explainable field comparison with `Match`, `Possible Match`, `Mismatch`, and `Missing Data`
- Government warning detection and validation with explicit review notes
- Review dashboard with original label preview, extracted text, detected fields, confidence signals, and per-field findings

## Local setup

1. Install the Tesseract desktop runtime.
   - Windows default path expected by the app: `C:\Program Files\Tesseract-OCR\tesseract.exe`
   - If Tesseract is installed elsewhere, set `TESSERACT_CMD` before starting the app.
2. Create a virtual environment if you want one.
3. Install Python dependencies:

```powershell
py -3 -m pip install -r requirements.txt
```

4. Start the Flask app:

```powershell
py -3 app.py
```

5. Open [http://127.0.0.1:5000](http://127.0.0.1:5000)

## Deployment

This is a Flask application with a local Tesseract OCR dependency. Deploy it to a host or container that can install both Python packages and the Tesseract system runtime.

### Runtime requirements

- Python 3.11 or newer
- Tesseract OCR installed on the application host
- Python dependencies from `requirements.txt`
- A production WSGI server such as Waitress on Windows or Gunicorn on Linux

The Flask development server used by `py -3 app.py` is for local testing only. Do not use it as the production web server.

### Environment variables

Set `TESSERACT_CMD` when Tesseract is not available on `PATH` or is installed outside the default Windows location.

Windows PowerShell:

```powershell
$env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
```

Linux/macOS shell:

```bash
export TESSERACT_CMD=/usr/bin/tesseract
```

### Deploy on a Windows server

1. Install the Tesseract desktop runtime.
2. Install Python dependencies and a production WSGI server:

```powershell
py -3 -m pip install -r requirements.txt
py -3 -m pip install waitress
```

3. Start the app with Waitress:

```powershell
py -3 -m waitress --listen=0.0.0.0:5000 app:app
```

4. Put IIS, Nginx, Apache, or another reverse proxy in front of Waitress if the app needs TLS, custom domains, authentication, or request logging.

### Deploy on a Linux server

1. Install Tesseract and Python tooling. For Debian or Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip tesseract-ocr
```

2. Create a virtual environment and install dependencies:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pip install gunicorn
```

3. Start the app with Gunicorn:

```bash
gunicorn --bind 0.0.0.0:5000 --workers 1 app:app
```

4. Use a process manager such as systemd, Supervisor, or your hosting platform's process runner to keep Gunicorn running.
5. Put Nginx, Apache, or your cloud load balancer in front of Gunicorn for TLS, custom domains, static request logging, and upload size controls.

### Cloud and container notes

- Ensure the image or build environment installs the Tesseract binary, not just the Python `pytesseract` package.
- Expose the port used by the WSGI server, usually `5000` unless your platform provides a `PORT` value and you wire your start command to use it.
- Keep `MAX_CONTENT_LENGTH` and reverse proxy upload limits aligned. The app currently allows uploads up to 32 MB.
- Run one worker process unless batch processing is moved to shared storage or an external queue. Batch job status is stored in the app process memory.
- Store uploaded labels and OCR output according to your retention and privacy requirements. This MVP processes uploads in memory and does not persist them by default.

### Production smoke test

After deployment, verify the health endpoint:

```bash
curl http://your-host.example.com/health
```

Expected response:

```json
{"status":"ok"}
```

Then upload a known-good `.png`, `.jpg`, or `.jpeg` label through the web UI and confirm that OCR text, detected fields, and match findings render on the review dashboard.

## Metadata file formats

### Single-label JSON

```json
{
  "brand_name": "Stone's Throw",
  "class_type": "Kentucky Straight Bourbon Whiskey",
  "alcohol_content": "45% Alc./Vol.",
  "net_contents": "750 mL",
  "producer_name": "Example Distilling Co.",
  "producer_address": "123 Main St, Frankfort, KY",
  "country_of_origin": "United States"
}
```

### Batch CSV

```csv
filename,brand_name,class_type,alcohol_content,net_contents,producer_name,producer_address,country_of_origin
label-1.jpg,Stone's Throw,Kentucky Straight Bourbon Whiskey,45% Alc./Vol.,750 mL,Example Distilling Co.,"123 Main St, Frankfort, KY",United States
```

## Current MVP limits

- PDF ingestion is not enabled yet, even though the upload controls reserve that path for later work.
- Image preprocessing is intentionally light and focuses on common scan quality issues rather than full document correction.
- Government warning bold detection is not machine-verified in this build, so otherwise valid warnings are surfaced as `Review Needed`.

## Verification

Run the lightweight logic tests with:

```powershell
py -3 -m unittest discover -s tests
```
