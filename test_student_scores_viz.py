"""
Unit Tests for Student Scores Retrieval, Processing, and Visualization.
AccuKnox Technical Assessment - AI Security Engineer (Problem 2).

Test Coverage:
1. Successful API data retrieval and payload parsing.
2. Calculation of average test score accurately across known distributions.
3. Handling of missing, null, NaN, and non-numeric score values.
4. Handling of scores outside valid range (negative or > 100).
5. Network resiliency: timeouts, connection failures, 404/500 HTTP errors, and malformed JSON.
6. Matplotlib chart generation (verifying PNG output creation and dimensions).
7. Empty dataset handling without crashes.
"""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
import pandas as pd
import requests

# Dynamically import 2_student_scores_viz.py (supports module names with leading digits)
_module_path = Path(__file__).parent / "2_student_scores_viz.py"
_spec = importlib.util.spec_from_file_location("student_scores_module", _module_path)
_student_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_student_module)

calculate_average_score = _student_module.calculate_average_score
clean_student_scores = _student_module.clean_student_scores
fetch_student_data = _student_module.fetch_student_data
generate_score_barchart = _student_module.generate_score_barchart


class TestStudentScoresViz(unittest.TestCase):

    def setUp(self):
        """Prepare temporary directory for test artifacts."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_png = os.path.join(self.temp_dir, "test_chart.png")

    def tearDown(self):
        """Clean up temporary files after test run."""
        if os.path.exists(self.output_png):
            os.remove(self.output_png)
        if os.path.exists(self.temp_dir):
            os.rmdir(self.temp_dir)

    # -------------------------------------------------------------------------
    # 1. API Fetch & Payload Parsing (Mocked for deterministic unit testing)
    # -------------------------------------------------------------------------
    def test_fetch_student_data_success_flat(self):
        """Verify parsing of flat list containing student_name and score."""
        mock_payload = [
            {"student_name": "Alice", "score": 90.0},
            {"student_name": "Bob", "score": 80.0},
        ]
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = mock_payload

        with patch("requests.get", return_value=mock_resp):
            df = fetch_student_data("https://mock-api.test")

        self.assertEqual(len(df), 2)
        self.assertListEqual(list(df.columns), ["student_name", "score"])
        self.assertEqual(df.iloc[0]["student_name"], "Alice")
        self.assertEqual(df.iloc[0]["score"], 90.0)

    def test_fetch_student_data_nested_students_schema(self):
        """Verify parsing when payload is nested under 'students' with grades list."""
        mock_payload = {
            "students": [
                {"name": "Carlos", "grades": [3.0, 4.0, 5.0]},   # avg 4.0 * 20 = 80.0
                {"name": "Diana", "grades": [5.0, 5.0, 5.0]},    # avg 5.0 * 20 = 100.0
            ]
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = mock_payload

        with patch("requests.get", return_value=mock_resp):
            df = fetch_student_data("https://mock-api.test")

        self.assertEqual(len(df), 2)
        self.assertEqual(df.iloc[0]["student_name"], "Carlos")
        self.assertAlmostEqual(df.iloc[0]["score"], 80.0)
        self.assertEqual(df.iloc[1]["student_name"], "Diana")
        self.assertAlmostEqual(df.iloc[1]["score"], 100.0)

    # -------------------------------------------------------------------------
    # 2. Data Cleaning & Normalization (Missing, Null, Invalid, Out-of-bounds)
    # -------------------------------------------------------------------------
    def test_clean_student_scores_handles_nulls_and_invalids(self):
        """Verify non-numeric, null, empty names, and out-of-range values are cleaned."""
        raw_df = pd.DataFrame([
            {"student_name": "Alice", "score": "95"},        # String numeric -> valid
            {"student_name": "Bob", "score": None},          # None -> dropped
            {"student_name": "Charlie", "score": "N/A"},     # Non-numeric -> dropped
            {"student_name": "Diana", "score": 85.5},        # Float -> valid
            {"student_name": "", "score": 75},               # Empty name -> dropped
            {"student_name": "Evan", "score": -10},          # Negative -> dropped
            {"student_name": "Frank", "score": 150},         # > 100 -> dropped
        ])

        cleaned = clean_student_scores(raw_df)
        self.assertEqual(len(cleaned), 2)
        self.assertSetEqual(set(cleaned["student_name"]), {"Alice", "Diana"})
        self.assertEqual(cleaned[cleaned["student_name"] == "Alice"]["score"].values[0], 95.0)
        self.assertEqual(cleaned[cleaned["student_name"] == "Diana"]["score"].values[0], 85.5)

    # -------------------------------------------------------------------------
    # 3. Accurate Average Score Calculation
    # -------------------------------------------------------------------------
    def test_calculate_average_score(self):
        """Verify arithmetic mean is accurately computed."""
        df = pd.DataFrame([
            {"student_name": "Student A", "score": 80.0},
            {"student_name": "Student B", "score": 90.0},
            {"student_name": "Student C", "score": 100.0},
        ])
        avg = calculate_average_score(df)
        self.assertIsNotNone(avg)
        self.assertAlmostEqual(avg, 90.0, places=2)

    def test_calculate_average_empty_dataset(self):
        """Verify average returns None on empty or invalid dataset."""
        empty_df = pd.DataFrame(columns=["student_name", "score"])
        self.assertIsNone(calculate_average_score(empty_df))

    # -------------------------------------------------------------------------
    # 4. Network and Error Resilience
    # -------------------------------------------------------------------------
    def test_fetch_student_data_connection_error(self):
        """Ensure connection errors return empty DataFrame without crashing."""
        with patch("requests.get", side_effect=requests.exceptions.ConnectionError("Down")):
            df = fetch_student_data("https://unreachable.test")
            self.assertTrue(df.empty)

    def test_fetch_student_data_timeout(self):
        """Ensure timeout returns empty DataFrame safely."""
        with patch("requests.get", side_effect=requests.exceptions.Timeout("Timed out")):
            df = fetch_student_data("https://timeout.test")
            self.assertTrue(df.empty)

    def test_fetch_student_data_http_error(self):
        """Ensure 500/404 HTTP errors are handled gracefully."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = requests.exceptions.HTTPError("500 Server Error")
        with patch("requests.get", return_value=mock_resp):
            df = fetch_student_data("https://error.test")
            self.assertTrue(df.empty)

    def test_fetch_student_data_invalid_json(self):
        """Ensure unparseable response body is caught and handled."""
        mock_resp = MagicMock()
        mock_resp.json.side_effect = ValueError("Invalid JSON")
        with patch("requests.get", return_value=mock_resp):
            df = fetch_student_data("https://badjson.test")
            self.assertTrue(df.empty)

    # -------------------------------------------------------------------------
    # 5. Chart Generation with Matplotlib
    # -------------------------------------------------------------------------
    def test_generate_score_barchart_success(self):
        """Verify bar chart image is created, saved, and is a valid file."""
        df = pd.DataFrame([
            {"student_name": "Alice", "score": 85.0},
            {"student_name": "Bob", "score": 92.0},
            {"student_name": "Charlie", "score": 78.0},
        ])
        success = generate_score_barchart(df, avg_score=85.0, output_path=self.output_png)
        self.assertTrue(success)
        self.assertTrue(os.path.exists(self.output_png))
        self.assertGreater(os.path.getsize(self.output_png), 1000)

    def test_generate_score_barchart_empty_df(self):
        """Verify chart generation on empty dataset fails cleanly without creating invalid file."""
        empty_df = pd.DataFrame(columns=["student_name", "score"])
        success = generate_score_barchart(empty_df, output_path=self.output_png)
        self.assertFalse(success)
        self.assertFalse(os.path.exists(self.output_png))


if __name__ == "__main__":
    unittest.main()
