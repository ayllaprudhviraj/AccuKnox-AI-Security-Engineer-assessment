"""
Comprehensive Unit Tests for CSV Data Import to SQLite.
Technical Assessment for AI Security Engineer at AccuKnox (Problem 3).

Test Coverage:
1. Successful CSV import and parsing of valid user records.
2. Handling of empty CSV files.
3. Handling of missing CSV columns (missing 'name' or 'email').
4. Validation and filtering of invalid records (blank names, malformed emails, nulls).
5. Duplicate email address prevention (UNIQUE constraint + INSERT OR IGNORE).
6. SQLite database creation, table schema verification, and record retrieval.
7. Handling of corrupted or non-existent CSV file paths.
8. Safe empty database display without runtime exceptions.
"""

import importlib.util
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

# Dynamically import 3_csv_to_sqlite.py (supports module names with leading digits)
_module_path = Path(__file__).parent / "3_csv_to_sqlite.py"
_spec = importlib.util.spec_from_file_location("csv_to_sqlite_module", _module_path)
_csv_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_csv_module)

create_database = _csv_module.create_database
display_users = _csv_module.display_users
insert_users = _csv_module.insert_users
parse_users_csv = _csv_module.parse_users_csv
validate_user_record = _csv_module.validate_user_record


class TestCSVToSQLite(unittest.TestCase):

    def setUp(self):
        """Prepare temporary directory for isolated test database and CSV files."""
        self.temp_dir = tempfile.mkdtemp()
        self.temp_db = os.path.join(self.temp_dir, "test_users.db")
        self.temp_csv = os.path.join(self.temp_dir, "test_users.csv")

    def tearDown(self):
        """Clean up all temporary files and directory."""
        for fname in (self.temp_db, self.temp_csv):
            if os.path.exists(fname):
                try:
                    os.remove(fname)
                except OSError:
                    pass
        if os.path.exists(self.temp_dir):
            try:
                os.rmdir(self.temp_dir)
            except OSError:
                pass

    def _write_csv(self, content: str) -> None:
        """Helper to write raw CSV text to temporary CSV file."""
        with open(self.temp_csv, "w", encoding="utf-8", newline="") as f:
            f.write(content)

    # -------------------------------------------------------------------------
    # 1. Successful CSV Import & Field Parsing
    # -------------------------------------------------------------------------
    def test_successful_csv_import(self):
        """Verify reading and parsing standard, valid CSV user records."""
        csv_content = (
            "name,email\n"
            "Alice Smith,alice@example.com\n"
            "Bob Jones,bob.jones@sub.domain.org\n"
            "Charlie,charlie+filter@test.co\n"
        )
        self._write_csv(csv_content)

        records = parse_users_csv(self.temp_csv)
        self.assertEqual(len(records), 3)
        self.assertEqual(records[0], ("Alice Smith", "alice@example.com"))
        self.assertEqual(records[1], ("Bob Jones", "bob.jones@sub.domain.org"))
        self.assertEqual(records[2], ("Charlie", "charlie+filter@test.co"))

    # -------------------------------------------------------------------------
    # 2. Database Creation, Schema, and Retrieval
    # -------------------------------------------------------------------------
    def test_database_creation_and_retrieval(self):
        """Verify database and users table creation with proper schema constraints."""
        create_database(self.temp_db)
        self.assertTrue(os.path.exists(self.temp_db))

        conn = sqlite3.connect(self.temp_db)
        cursor = conn.cursor()

        # Check table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        table = cursor.fetchone()
        self.assertIsNotNone(table)
        self.assertEqual(table[0], "users")

        # Verify columns
        cursor.execute("PRAGMA table_info(users)")
        columns = {col[1]: col[2] for col in cursor.fetchall()}
        self.assertIn("id", columns)
        self.assertIn("name", columns)
        self.assertIn("email", columns)
        self.assertIn("imported_at", columns)
        conn.close()

        # Test insert and display retrieval
        sample_records = [("Jane Doe", "jane@example.com")]
        inserted = insert_users(sample_records, self.temp_db)
        self.assertEqual(inserted, 1)

        retrieved = display_users(self.temp_db)
        self.assertEqual(len(retrieved), 1)
        self.assertEqual(retrieved[0][1], "Jane Doe")
        self.assertEqual(retrieved[0][2], "jane@example.com")

    # -------------------------------------------------------------------------
    # 3. Duplicate Email Prevention
    # -------------------------------------------------------------------------
    def test_duplicate_email_prevention(self):
        """Verify duplicate email addresses are skipped without crashing transactions."""
        create_database(self.temp_db)

        records = [
            ("Admin One", "admin@accuknox.com"),
            ("Admin Two", "admin@accuknox.com"),  # duplicate email
            ("Admin Three", "ADMIN@accuknox.com"), # case-insensitive duplicate test
        ]
        # Ingestion sanitization lowercases emails
        normalized = [validate_user_record(n, e) for n, e in records if validate_user_record(n, e)]
        self.assertEqual(len(normalized), 3)

        first_count = insert_users([normalized[0]], self.temp_db)
        self.assertEqual(first_count, 1)

        # Attempt inserting duplicates
        dup_count = insert_users([normalized[1], normalized[2]], self.temp_db)
        self.assertEqual(dup_count, 0)

        # Total stored rows must remain 1
        stored = display_users(self.temp_db)
        self.assertEqual(len(stored), 1)

    # -------------------------------------------------------------------------
    # 4. Validation: Invalid Records, Empty Names, Bad Emails
    # -------------------------------------------------------------------------
    def test_invalid_records_handling(self):
        """Verify invalid emails and missing names are detected and filtered."""
        self.assertIsNone(validate_user_record("", "valid@example.com"))
        self.assertIsNone(validate_user_record("   ", "valid@example.com"))
        self.assertIsNone(validate_user_record(None, "valid@example.com"))
        self.assertIsNone(validate_user_record("Valid Name", "not-an-email"))
        self.assertIsNone(validate_user_record("Valid Name", "missing_domain@"))
        self.assertIsNone(validate_user_record("Valid Name", "@missing_user.com"))
        self.assertIsNone(validate_user_record("Valid Name", None))

        valid = validate_user_record("  Grace Hopper  ", "  GRACE@Naval.Mil  ")
        self.assertEqual(valid, ("Grace Hopper", "grace@naval.mil"))

    # -------------------------------------------------------------------------
    # 5. Empty CSV Files
    # -------------------------------------------------------------------------
    def test_empty_csv_file(self):
        """Verify completely empty CSV files return empty list gracefully."""
        self._write_csv("")
        records = parse_users_csv(self.temp_csv)
        self.assertEqual(records, [])

    # -------------------------------------------------------------------------
    # 6. Missing Columns in CSV
    # -------------------------------------------------------------------------
    def test_missing_csv_columns(self):
        """Verify CSV missing required 'name' or 'email' header columns returns empty."""
        # Missing 'email'
        self._write_csv("name,age\nAlice,30\n")
        self.assertEqual(parse_users_csv(self.temp_csv), [])

        # Missing 'name'
        self._write_csv("email,role\nalice@example.com,admin\n")
        self.assertEqual(parse_users_csv(self.temp_csv), [])

    # -------------------------------------------------------------------------
    # 7. Malformed CSV and Non-Existent Path
    # -------------------------------------------------------------------------
    def test_nonexistent_and_malformed_csv(self):
        """Verify non-existent files and malformed lines are handled without unhandled crash."""
        # Non-existent file
        records = parse_users_csv("non_existent_file_12345.csv")
        self.assertEqual(records, [])

        # CSV with mixed good and malformed records
        mixed_csv = (
            "name,email\n"
            "Good User,good@test.com\n"
            ",bad_no_name@test.com\n"
            "Bad Email,invalid-email-string\n"
            "\n"
            "Another Good,another@test.com\n"
        )
        self._write_csv(mixed_csv)
        parsed = parse_users_csv(self.temp_csv)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0], ("Good User", "good@test.com"))
        self.assertEqual(parsed[1], ("Another Good", "another@test.com"))

    # -------------------------------------------------------------------------
    # 8. Empty Database Display Handling
    # -------------------------------------------------------------------------
    def test_display_users_empty_database(self):
        """Verify display_users returns empty list and prints info on empty database."""
        create_database(self.temp_db)
        rows = display_users(self.temp_db)
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
