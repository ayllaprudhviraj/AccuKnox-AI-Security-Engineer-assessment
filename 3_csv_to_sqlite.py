"""
CSV Data Import to SQLite Database.
Technical Assessment for AI Security Engineer at AccuKnox (Problem 3).

This module:
1. Reads user records (name, email) from a local CSV file using Python's built-in `csv` module.
2. Validates records: checks for missing names, invalid email formats, and empty rows.
3. Initializes a local SQLite database (default: users.db) with an auto-incrementing primary key.
4. Uses parameterized SQL statements (`INSERT OR IGNORE`) to prevent SQL injection.
5. Enforces duplicate prevention via a UNIQUE constraint on the email column.
6. Retrieves and displays stored user records in a clean tabular terminal format.
7. Safely manages transactions and database connections with error handling.
"""

import csv
import logging
import re
import sqlite3
import sys
from pathlib import Path
from typing import List, Optional, Tuple

# Configure logging for auditability and error tracking
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

DEFAULT_DB_FILE = "users.db"
DEFAULT_CSV_FILE = "users.csv"

# RFC 5322 compliant email regex for input sanitation
EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
)


def validate_user_record(name: Optional[str], email: Optional[str]) -> Optional[Tuple[str, str]]:
    """
    Validate and sanitize user fields (name and email).

    Validation rules:
    - Name must be a non-empty string after stripping whitespace.
    - Email must be a non-empty string conforming to valid email syntax.
    - Email is normalized to lowercase for consistent uniqueness checking.

    Args:
        name: User full name.
        email: User email address.

    Returns:
        Tuple[str, str]: Sanitized (name, email) tuple, or None if validation fails.
    """
    if name is None or email is None:
        return None

    clean_name = str(name).strip()
    clean_email = str(email).strip().lower()

    if not clean_name:
        return None

    if not clean_email or not EMAIL_REGEX.match(clean_email):
        return None

    return (clean_name, clean_email)


def parse_users_csv(csv_path: str) -> List[Tuple[str, str]]:
    """
    Read and parse a CSV file containing user information using Python's built-in `csv` module.

    Handles missing files, empty files, missing columns, and malformed rows.

    Args:
        csv_path: Path to the input CSV file.

    Returns:
        List[Tuple[str, str]]: List of validated (name, email) tuples.
    """
    path = Path(csv_path)
    if not path.is_file():
        logging.error("CSV file not found: %s", csv_path)
        return []

    valid_records: List[Tuple[str, str]] = []
    skipped_count = 0

    try:
        with open(path, mode="r", encoding="utf-8-sig", newline="") as f:
            # Check for empty file
            first_char = f.read(1)
            if not first_char:
                logging.warning("CSV file '%s' is completely empty.", csv_path)
                return []
            f.seek(0)

            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                logging.warning("CSV file '%s' has no header or columns.", csv_path)
                return []

            # Normalize column names to lowercase stripped strings
            field_map = {col.strip().lower(): col for col in reader.fieldnames if col}
            if "name" not in field_map or "email" not in field_map:
                logging.error(
                    "CSV file '%s' missing required 'name' or 'email' columns. Found: %s",
                    csv_path,
                    reader.fieldnames,
                )
                return []

            name_col = field_map["name"]
            email_col = field_map["email"]

            for row_num, row in enumerate(reader, start=2):
                if not row or not any(row.values()):
                    skipped_count += 1
                    continue

                raw_name = row.get(name_col)
                raw_email = row.get(email_col)

                validated = validate_user_record(raw_name, raw_email)
                if validated:
                    valid_records.append(validated)
                else:
                    skipped_count += 1
                    logging.debug("Skipped invalid record at row %d: %s", row_num, row)

    except (csv.Error, UnicodeDecodeError, OSError) as err:
        logging.error("Failed to read or parse CSV file '%s': %s", csv_path, err)
        return []

    logging.info(
        "CSV Parsing complete for '%s': %d valid records extracted (%d invalid/empty skipped).",
        csv_path,
        len(valid_records),
        skipped_count,
    )
    return valid_records


def create_database(db_path: str = DEFAULT_DB_FILE) -> None:
    """
    Create a local SQLite database and initialize the users table with an auto-incrementing
    primary key and a UNIQUE constraint on email to prevent duplicates.

    Args:
        db_path: Path or filename of the SQLite database.
    """
    logging.info("Initializing SQLite database: %s", db_path)
    conn = None
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL CHECK(length(trim(name)) > 0),
                email TEXT NOT NULL UNIQUE,
                imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        logging.info("Table 'users' ready in %s.", db_path)
    except sqlite3.Error as e:
        logging.error("SQLite error while creating database schema: %s", e)
        raise
    finally:
        if conn:
            conn.close()


def insert_users(records: List[Tuple[str, str]], db_path: str = DEFAULT_DB_FILE) -> int:
    """
    Insert validated user records into the SQLite database using parameterized queries.
    Prevents SQL injection vulnerabilities and avoids duplicates using INSERT OR IGNORE.

    Args:
        records: List of validated (name, email) tuples.
        db_path: Path or filename of the SQLite database.

    Returns:
        int: Number of new records successfully inserted.
    """
    if not records:
        logging.warning("No records provided for database insertion.")
        return 0

    insert_sql = """
        INSERT OR IGNORE INTO users (name, email)
        VALUES (?, ?)
    """

    conn = None
    inserted_count = 0
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM users")
        count_before = cursor.fetchone()[0]

        # Parameterized execution guarantees SQL injection prevention
        cursor.executemany(insert_sql, records)
        conn.commit()

        cursor.execute("SELECT COUNT(*) FROM users")
        count_after = cursor.fetchone()[0]
        inserted_count = count_after - count_before

        logging.info(
            "Batch insertion finished: %d processed, %d newly inserted, %d duplicates skipped.",
            len(records),
            inserted_count,
            len(records) - inserted_count,
        )
        return inserted_count

    except sqlite3.Error as e:
        logging.error("Database error during record insertion: %s", e)
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()


def display_users(db_path: str = DEFAULT_DB_FILE) -> List[Tuple]:
    """
    Retrieve stored user records from the SQLite database using SQL SELECT
    and display them in a clean tabular terminal format.

    Args:
        db_path: Path or filename of the SQLite database.

    Returns:
        List of retrieved user row tuples.
    """
    conn = None
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, email, imported_at FROM users ORDER BY id ASC")
        rows = cursor.fetchall()

        if not rows:
            print(f"\n[INFO] No records found in '{db_path}'.")
            return []

        col_id_w = 6
        col_name_w = 28
        col_email_w = 34
        col_date_w = 20

        total_width = col_id_w + col_name_w + col_email_w + col_date_w + 9
        separator = "=" * total_width
        divider = "-" * total_width

        print("\n" + separator)
        print(f" {'STORED USERS CATALOG (' + db_path + ')':^{total_width - 2}} ")
        print(separator)
        print(
            f"| {'ID':<{col_id_w}} | "
            f"{'Name':<{col_name_w}} | "
            f"{'Email':<{col_email_w}} | "
            f"{'Imported At':<{col_date_w}} |"
        )
        print(divider)

        for row in rows:
            u_id, name, email, imported_at = row
            disp_name = (name[: col_name_w - 3] + "...") if len(name) > col_name_w else name
            disp_email = (email[: col_email_w - 3] + "...") if len(email) > col_email_w else email
            disp_date = str(imported_at)[:col_date_w]

            print(
                f"| {u_id:<{col_id_w}} | "
                f"{disp_name:<{col_name_w}} | "
                f"{disp_email:<{col_email_w}} | "
                f"{disp_date:<{col_date_w}} |"
            )

        print(separator)
        print(f"Total Stored Users: {len(rows)}\n")
        return rows

    except sqlite3.Error as e:
        logging.error("Failed to retrieve user records from database: %s", e)
        return []
    finally:
        if conn:
            conn.close()


def ensure_sample_csv(csv_path: str = DEFAULT_CSV_FILE) -> None:
    """
    Ensure an input CSV exists for local execution testing if none is provided.
    """
    path = Path(csv_path)
    if not path.exists():
        with open(path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["name", "email"])
            writer.writerow(["Jane Doe", "jane.doe@example.com"])
            writer.writerow(["John Smith", "john.smith@example.org"])
            writer.writerow(["Security Lead", "sec_team@accuknox.com"])
            writer.writerow(["Duplicate Lead", "sec_team@accuknox.com"])  # duplicate email to test
            writer.writerow(["Invalid User", "invalid-email-format"])       # invalid email to test
            writer.writerow(["", "empty_name@example.com"])                # missing name to test
        logging.info("Created initial sample CSV at: %s", csv_path)


def main(csv_path: str = DEFAULT_CSV_FILE, db_path: str = DEFAULT_DB_FILE) -> None:
    """
    Main orchestration routine:
    1. Ensures CSV input file exists.
    2. Initializes SQLite database and users schema.
    3. Parses and validates CSV entries.
    4. Inserts valid records with duplicate email prevention.
    5. Displays stored records in terminal table.
    """
    print("\n===========================================================")
    print(" AccuKnox Technical Assessment - CSV Data Import to SQLite")
    print("===========================================================")

    ensure_sample_csv(csv_path)
    create_database(db_path)

    records = parse_users_csv(csv_path)
    if records:
        insert_users(records, db_path)
    else:
        logging.warning("No valid records to insert into database.")

    display_users(db_path)


if __name__ == "__main__":
    target_csv = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CSV_FILE
    target_db = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_DB_FILE
    main(target_csv, target_db)
