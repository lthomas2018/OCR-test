import unittest

from app import create_app


class TabLayoutTests(unittest.TestCase):
    def test_index_renders_single_and_batch_tabs(self):
        app = create_app()
        app.testing = True
        response = app.test_client().get("/")
        body = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('data-active-tab="single"', body)
        self.assertIn('role="tablist"', body)
        self.assertIn('data-tab="single"', body)
        self.assertIn('data-tab="batch"', body)
        self.assertIn('data-tab-panel="single"', body)
        self.assertIn('data-tab-panel="batch"', body)


if __name__ == "__main__":
    unittest.main()
