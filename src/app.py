import base64
import io
import json
import time
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, url_for

from src.services.batch import BatchManager
from src.services.matching import evaluate_label
from src.services.ocr import OCRError, OCRUnavailableError, analyze_image_bytes


FIELD_KEYS = (
    "brand_name",
    "class_type",
    "alcohol_content",
    "net_contents",
    "producer_name",
    "producer_address",
    "country_of_origin",
)

FIELD_LABELS = {
    "brand_name": "Brand Name",
    "class_type": "Class / Type",
    "alcohol_content": "Alcohol Content",
    "net_contents": "Net Contents",
    "producer_name": "Producer / Bottler Name",
    "producer_address": "Producer / Bottler Address",
    "country_of_origin": "Country of Origin",
}


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024
    app.config["BATCH_MANAGER"] = BatchManager(process_label_payload)

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            field_labels=FIELD_LABELS,
            defaults=blank_metadata(),
            active_tab="single",
        )

    @app.post("/analyze")
    def analyze_single():
        label = request.files.get("label_file")
        if not label or not label.filename:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=blank_metadata(),
                active_tab="single",
                error="Upload a label image before starting analysis.",
            ), 400

        try:
            metadata = parse_single_metadata(request)
        except ValueError as exc:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=manual_metadata_from_form(request.form),
                active_tab="single",
                error=str(exc),
            ), 400
        filename = Path(label.filename).name
        payload = {
            "filename": filename,
            "bytes": label.read(),
            "content_type": label.content_type or guess_mime_type(filename),
            "application_data": metadata,
        }

        try:
            result = process_label_payload(payload)
        except OCRUnavailableError as exc:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=metadata,
                active_tab="single",
                error=str(exc),
            ), 500
        except OCRError as exc:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=metadata,
                active_tab="single",
                error=str(exc),
            ), 400

        return render_template(
            "index.html",
            field_labels=FIELD_LABELS,
            defaults=metadata,
            active_tab="single",
            result=result,
        )

    @app.post("/batch")
    def analyze_batch():
        labels = [file for file in request.files.getlist("label_files") if file and file.filename]
        if not labels:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=blank_metadata(),
                active_tab="batch",
                error="Choose at least one label image for batch processing.",
            ), 400

        try:
            metadata_map, shared_metadata = parse_batch_metadata(request)
        except ValueError as exc:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=manual_metadata_from_form(request.form),
                active_tab="batch",
                error=str(exc),
            ), 400
        payloads = []
        for label in labels:
            filename = Path(label.filename).name
            payloads.append(
                {
                    "filename": filename,
                    "bytes": label.read(),
                    "content_type": label.content_type or guess_mime_type(filename),
                    "application_data": metadata_map.get(filename) or metadata_map.get(Path(filename).stem) or shared_metadata,
                }
            )

        batch_manager = app.config["BATCH_MANAGER"]
        job_id = batch_manager.start_job(payloads)
        return redirect(url_for("batch_status_page", job_id=job_id))

    @app.get("/batch/<job_id>")
    def batch_status_page(job_id: str):
        job = app.config["BATCH_MANAGER"].get_job(job_id)
        if not job:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=blank_metadata(),
                active_tab="batch",
                error=f"Batch job '{job_id}' was not found.",
            ), 404

        return render_template(
            "index.html",
            field_labels=FIELD_LABELS,
            defaults=blank_metadata(),
            active_tab="batch",
            batch_job_id=job_id,
            batch_job=job,
        )

    @app.get("/batch/<job_id>/results/<int:result_index>")
    def batch_result_detail(job_id: str, result_index: int):
        job = app.config["BATCH_MANAGER"].get_job(job_id)
        if not job:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=blank_metadata(),
                active_tab="batch",
                error=f"Batch job '{job_id}' was not found.",
            ), 404

        if result_index < 0:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=blank_metadata(),
                active_tab="batch",
                batch_job_id=job_id,
                batch_job=job,
                error=f"Batch result '{result_index}' was not found.",
            ), 404

        try:
            result = job["results"][result_index]
        except IndexError:
            return render_template(
                "index.html",
                field_labels=FIELD_LABELS,
                defaults=blank_metadata(),
                active_tab="batch",
                batch_job_id=job_id,
                batch_job=job,
                error=f"Batch result '{result_index}' was not found.",
            ), 404

        return render_template(
            "index.html",
            field_labels=FIELD_LABELS,
            defaults=result.get("application_data") or blank_metadata(),
            active_tab="batch",
            result=result,
            result_context="Batch Result Detail",
            batch_job_id=job_id,
            batch_job=job,
            selected_batch_result_index=result_index,
        )

    @app.get("/api/batch/<job_id>")
    def batch_status_api(job_id: str):
        job = app.config["BATCH_MANAGER"].get_job(job_id)
        if not job:
            return jsonify({"error": "Batch job not found"}), 404
        return jsonify(job)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    return app


def blank_metadata() -> dict[str, str]:
    return {key: "" for key in FIELD_KEYS}


def parse_single_metadata(req) -> dict[str, str]:
    manual = manual_metadata_from_form(req.form)

    application_json = (req.form.get("application_json") or "").strip()
    metadata_file = req.files.get("application_data_file")

    if application_json:
        return merge_metadata_dicts(manual, normalize_metadata_record(json.loads(application_json)))

    if metadata_file and metadata_file.filename:
        records = parse_metadata_upload(metadata_file.read(), metadata_file.filename)
        if isinstance(records, list) and records:
            return merge_metadata_dicts(manual, normalize_metadata_record(records[0]))
        if isinstance(records, dict):
            return merge_metadata_dicts(manual, normalize_metadata_record(records))

    return manual


def parse_batch_metadata(req) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    shared_metadata = manual_metadata_from_form(req.form)
    metadata_file = req.files.get("batch_application_data_file")
    if not metadata_file or not metadata_file.filename:
        return {}, shared_metadata

    records = parse_metadata_upload(metadata_file.read(), metadata_file.filename)
    if isinstance(records, dict):
        normalized = normalize_metadata_record(records)
        return {}, merge_metadata_dicts(shared_metadata, normalized)

    indexed = {}
    for record in records:
        normalized = normalize_metadata_record(record)
        filename = (
            record.get("filename")
            or record.get("file_name")
            or record.get("label_filename")
            or record.get("label")
            or ""
        ).strip()
        if filename:
            indexed[filename] = merge_metadata_dicts(shared_metadata, normalized)

    return indexed, shared_metadata


def manual_metadata_from_form(form) -> dict[str, str]:
    return {key: (form.get(key) or "").strip() for key in FIELD_KEYS}


def normalize_metadata_record(record: dict) -> dict[str, str]:
    aliases = {
        "brand_name": "brand_name",
        "brand": "brand_name",
        "class_type": "class_type",
        "class": "class_type",
        "type": "class_type",
        "alcohol_content": "alcohol_content",
        "abv": "alcohol_content",
        "net_contents": "net_contents",
        "net_content": "net_contents",
        "producer_name": "producer_name",
        "bottler_name": "producer_name",
        "producer_address": "producer_address",
        "bottler_address": "producer_address",
        "country_of_origin": "country_of_origin",
        "country": "country_of_origin",
    }
    normalized = blank_metadata()
    for key, value in record.items():
        if value is None:
            continue
        mapped = aliases.get(str(key).strip().lower())
        if mapped:
            normalized[mapped] = str(value).strip()
    return normalized


def merge_metadata_dicts(primary: dict[str, str], secondary: dict[str, str]) -> dict[str, str]:
    merged = dict(primary)
    for key, value in secondary.items():
        if value:
            merged[key] = value
    return merged


def parse_metadata_upload(raw_bytes: bytes, filename: str):
    suffix = Path(filename).suffix.lower()
    if suffix == ".json":
        return json.loads(raw_bytes.decode("utf-8-sig"))
    if suffix == ".csv":
        import csv

        text = raw_bytes.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return list(reader)
    raise ValueError("Metadata files must be provided as CSV or JSON.")


def guess_mime_type(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if suffix == ".png":
        return "image/png"
    if suffix == ".pdf":
        return "application/pdf"
    return "application/octet-stream"


def process_label_payload(payload: dict) -> dict:
    started_at = time.perf_counter()
    filename = payload["filename"]
    analysis = analyze_image_bytes(payload["bytes"], payload["content_type"], filename)
    result = evaluate_label(payload["application_data"], analysis)
    result["filename"] = filename
    result["image_data_url"] = build_data_url(payload["bytes"], payload["content_type"])
    result["processing_seconds"] = round(time.perf_counter() - started_at, 2)
    return result


def build_data_url(raw_bytes: bytes, content_type: str) -> str | None:
    if content_type == "application/pdf":
        return None
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    return f"data:{content_type};base64,{encoded}"
