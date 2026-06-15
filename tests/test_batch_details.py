import unittest

from app import create_app


def fake_result(filename="sample-label.png"):
    return {
        "filename": filename,
        "summary_status": "Match",
        "application_data": {
            "brand_name": "Sample Brand",
            "class_type": "American Whiskey",
            "alcohol_content": "45% Alc./Vol.",
            "net_contents": "750 mL",
            "producer_name": "Produced By Sample Distilling",
            "producer_address": "123 Main St, Frankfort, KY",
            "country_of_origin": "United States",
        },
        "ocr_text": "Sample OCR text",
        "ocr_confidence": 97.5,
        "image_quality_warning": None,
        "image_data_url": None,
        "processing_seconds": 1.2,
        "government_warning_result": {
            "status": "Pass",
            "reason": "Warning text matches the required statement.",
        },
        "extracted_fields": {
            "brand_name": {"value": "Sample Brand", "confidence": 0.98},
            "class_type": {"value": "American Whiskey", "confidence": 0.98},
            "alcohol_content": {"value": "45% Alc./Vol.", "confidence": 0.98},
            "net_contents": {"value": "750 mL", "confidence": 0.98},
            "producer_name": {"value": "Produced By Sample Distilling", "confidence": 0.98},
            "producer_address": {"value": "123 Main St, Frankfort, KY", "confidence": 0.98},
            "country_of_origin": {"value": "United States", "confidence": 0.98},
        },
        "comparisons": {
            "brand_name": {
                "field": "Brand Name",
                "status": "Match",
                "expected": "Sample Brand",
                "actual": "Sample Brand",
                "reason": "Brand Name matches the application data.",
            },
        },
    }


class BatchDetailTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.testing = True
        self.client = self.app.test_client()
        self.job_id = "abc123"
        self.app.config["BATCH_MANAGER"]._jobs[self.job_id] = {
            "job_id": self.job_id,
            "status": "complete",
            "total": 1,
            "processed": 1,
            "passed": 1,
            "review_needed": 0,
            "failed": 0,
            "results": [fake_result()],
            "errors": [],
        }

    def test_batch_dashboard_links_to_result_detail(self):
        response = self.client.get(f"/batch/{self.job_id}")
        body = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('data-active-tab="batch"', body)
        self.assertIn(f'/batch/{self.job_id}/results/0', body)

    def test_batch_result_detail_reuses_result_panel(self):
        response = self.client.get(f"/batch/{self.job_id}/results/0")
        body = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('data-active-tab="batch"', body)
        self.assertIn("Batch Result Detail", body)
        self.assertIn("sample-label.png", body)
        self.assertIn("Back to batch dashboard", body)
        self.assertLess(body.index("Batch Review Dashboard"), body.index("Batch Result Detail"))

    def test_unknown_batch_result_returns_not_found(self):
        response = self.client.get(f"/batch/{self.job_id}/results/99")

        self.assertEqual(response.status_code, 404)
        self.assertIn("Batch result &#39;99&#39; was not found.", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
