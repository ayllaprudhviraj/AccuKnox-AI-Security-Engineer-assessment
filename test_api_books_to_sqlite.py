"""
Comprehensive Unit Tests for Books API Retrieval and SQLite Storage.
Technical Assessment for AI Security Engineer at AccuKnox.

Coverage:
1. Database creation and schema integrity.
2. Successful API data retrieval and JSON parsing.
3. Record insertion and retrieval via parameterized queries.
4. Handling of missing / null / malformed fields.
5. API connection failure and error resilience (HTTP error, timeout, connection error).
6. Duplicate record prevention (INSERT OR IGNORE on title+author).
7. Empty database display handling.
"""

import os
import sqlite3
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import requests

import importlib.util
from pathlib import Path
from unittest.mock import MagicMock, patch
import requests

# Dynamically import 1_api_books_to_sqlite.py to support module names starting with a digit
_module_path = Path(__file__).parent / "1_api_books_to_sqlite.py"
_spec = importlib.util.spec_from_file_location("api_books_module", _module_path)
_books_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_books_module)

create_database = _books_module.create_database
display_books = _books_module.display_books
fetch_books = _books_module.fetch_books
store_books = _books_module.store_books


class TestBooksAPIToSQLite(unittest.TestCase):

    def setUp(self):
        """Create a temporary database file for isolated testing."""
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_db_fd)

    def tearDown(self):
        """Clean up the temporary database file after each test."""
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)

    # -------------------------------------------------------------------------
    # 1. Database Creation & Schema Verification
    # -------------------------------------------------------------------------
    def test_database_creation(self):
        """Verify that create_database creates the table with required schema."""
        create_database(self.temp_db_path)
        self.assertTrue(os.path.exists(self.temp_db_path))

        conn = sqlite3.connect(self.temp_db_path)
        cursor = conn.cursor()

        # Check table existence
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='books'")
        table = cursor.fetchone()
        self.assertIsNotNone(table)
        self.assertEqual(table[0], "books")

        # Verify table columns
        cursor.execute("PRAGMA table_info(books)")
        columns = {col[1]: col[2] for col in cursor.fetchall()}
        self.assertIn("id", columns)
        self.assertIn("title", columns)
        self.assertIn("author", columns)
        self.assertIn("publication_year", columns)
        conn.close()

    # -------------------------------------------------------------------------
    # 2. Record Insertion and Retrieval
    # -------------------------------------------------------------------------
    def test_record_insertion_and_retrieval(self):
        """Verify inserting records and retrieving them accurately."""
        create_database(self.temp_db_path)

        sample_books = [
            {"title": "Dune", "author": "Frank Herbert", "publication_year": 1965},
            {"title": "Neuromancer", "author": "William Gibson", "publication_year": 1984},
        ]

        inserted = store_books(sample_books, self.temp_db_path)
        self.assertEqual(inserted, 2)

        records = display_books(self.temp_db_path)
        self.assertEqual(len(records), 2)

        # Record format: (id, title, author, publication_year)
        self.assertEqual(records[0][1], "Dune")
        self.assertEqual(records[0][2], "Frank Herbert")
        self.assertEqual(records[0][3], 1965)

        self.assertEqual(records[1][1], "Neuromancer")
        self.assertEqual(records[1][2], "William Gibson")
        self.assertEqual(records[1][3], 1984)

    # -------------------------------------------------------------------------
    # 3. Duplicate Record Handling
    # -------------------------------------------------------------------------
    def test_duplicate_prevention(self):
        """Verify duplicate books (same title and author) are not inserted."""
        create_database(self.temp_db_path)

        sample_books = [
            {"title": "Foundation", "author": "Isaac Asimov", "publication_year": 1951},
        ]

        # First insert
        first_insert = store_books(sample_books, self.temp_db_path)
        self.assertEqual(first_insert, 1)

        # Attempt duplicate insert
        second_insert = store_books(sample_books, self.temp_db_path)
        self.assertEqual(second_insert, 0)

        # Verify total count remains 1
        records = display_books(self.temp_db_path)
        self.assertEqual(len(records), 1)

    # -------------------------------------------------------------------------
    # 4. Safe Handling of Missing / Null / Malformed Fields
    # -------------------------------------------------------------------------
    def test_missing_and_null_fields_normalization(self):
        """Verify handling of records with missing author, title, or malformed year."""
        raw_api_payload = {
            "works": [
                {
                    # Complete record
                    "title": "Solaris",
                    "authors": [{"name": "Stanislaw Lem"}],
                    "first_publish_year": 1961,
                },
                {
                    # Missing author list, missing year
                    "title": "Nameless Work",
                },
                {
                    # None title, string author, date-formatted year
                    "title": None,
                    "author": "Anonymous Scribe",
                    "first_publish_year": "1999-12-01",
                },
                {
                    # Non-numeric year
                    "title": "Future History",
                    "authors": [{"name": "Robert Heinlein"}],
                    "first_publish_year": "Unknown Era",
                },
            ]
        }

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = raw_api_payload

        with patch("requests.get", return_value=mock_resp):
            books = fetch_books("https://mock-api.test")

        self.assertEqual(len(books), 4)

        # Check normalization
        self.assertEqual(books[0]["title"], "Solaris")
        self.assertEqual(books[0]["author"], "Stanislaw Lem")
        self.assertEqual(books[0]["publication_year"], 1961)

        self.assertEqual(books[1]["title"], "Nameless Work")
        self.assertEqual(books[1]["author"], "Unknown Author")
        self.assertIsNone(books[1]["publication_year"])

        self.assertEqual(books[2]["title"], "Unknown Title")
        self.assertEqual(books[2]["author"], "Anonymous Scribe")
        self.assertEqual(books[2]["publication_year"], 1999)

        self.assertEqual(books[3]["title"], "Future History")
        self.assertEqual(books[3]["author"], "Robert Heinlein")
        self.assertIsNone(books[3]["publication_year"])

        # Verify inserting these safely into SQLite
        create_database(self.temp_db_path)
        inserted = store_books(books, self.temp_db_path)
        self.assertEqual(inserted, 4)

    # -------------------------------------------------------------------------
    # 5. Successful API Retrieval Mock Test
    # -------------------------------------------------------------------------
    def test_fetch_books_success(self):
        """Verify fetch_books parses a successful API response."""
        mock_payload = {
            "works": [
                {
                    "title": "Snow Crash",
                    "authors": [{"name": "Neal Stephenson"}],
                    "first_publish_year": 1992,
                }
            ]
        }

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = mock_payload

        with patch("requests.get", return_value=mock_resp):
            books = fetch_books("https://mock-api.test")

        self.assertEqual(len(books), 1)
        self.assertEqual(books[0]["title"], "Snow Crash")
        self.assertEqual(books[0]["author"], "Neal Stephenson")
        self.assertEqual(books[0]["publication_year"], 1992)

    # -------------------------------------------------------------------------
    # 6. API Connection Failures and HTTP Errors
    # -------------------------------------------------------------------------
    def test_fetch_books_connection_error(self):
        """Verify graceful recovery when connection fails."""
        with patch("requests.get", side_effect=requests.exceptions.ConnectionError("Network down")):
            books = fetch_books("https://unreachable.test")
            self.assertEqual(books, [])

    def test_fetch_books_timeout(self):
        """Verify graceful recovery when request times out."""
        with patch("requests.get", side_effect=requests.exceptions.Timeout("Request timed out")):
            books = fetch_books("https://timeout.test")
            self.assertEqual(books, [])

    def test_fetch_books_http_error(self):
        """Verify graceful recovery when server returns 500 / 404 HTTP error."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = requests.exceptions.HTTPError("500 Server Error")
        with patch("requests.get", return_value=mock_resp):
            books = fetch_books("https://error.test")
            self.assertEqual(books, [])

    def test_fetch_books_invalid_json(self):
        """Verify graceful recovery when response body is not valid JSON."""
        mock_resp = MagicMock()
        mock_resp.json.side_effect = ValueError("Invalid JSON string")
        with patch("requests.get", return_value=mock_resp):
            books = fetch_books("https://badjson.test")
            self.assertEqual(books, [])

    # -------------------------------------------------------------------------
    # 7. Empty Database Display
    # -------------------------------------------------------------------------
    def test_display_books_empty(self):
        """Verify display_books returns empty list and prints info when no rows exist."""
        create_database(self.temp_db_path)
        records = display_books(self.temp_db_path)
        self.assertEqual(records, [])


if __name__ == "__main__":
    unittest.main()
