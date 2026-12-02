"""
API Data Retrieval and Storage System using Python and SQLite.
Technical Assessment for AI Security Engineer at AccuKnox.

This module fetches book records from a public REST API (Open Library API),
cleans and normalizes the attributes, stores them in a local SQLite database (books.db)
using parameterized queries to prevent SQL injection, and displays the results.
"""

import logging
import sqlite3
import sys
from typing import Any, Dict, List, Optional
import requests

# Configure logging for auditability and operational monitoring
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

DEFAULT_DB_NAME = "books.db"
DEFAULT_API_URL = "https://openlibrary.org/subjects/science_fiction.json?limit=15"


def fetch_books(api_url: str = DEFAULT_API_URL, timeout: int = 10) -> List[Dict[str, Any]]:
    """
    Connect to a publicly accessible books REST API, retrieve book data in JSON format,
    and extract sanitized book dictionaries (title, author, publication_year).

    Safely handles network errors, timeouts, invalid JSON, and missing fields.

    Args:
        api_url: The target REST API endpoint URL.
        timeout: HTTP request timeout in seconds.

    Returns:
        List of dictionaries containing sanitized book records:
        [{"title": str, "author": str, "publication_year": Optional[int]}]
    """
    extracted_books: List[Dict[str, Any]] = []

    try:
        logging.info("Connecting to books API: %s", api_url)
        headers = {
            "User-Agent": "AccuKnox-AISecurity-CandidateAssessment/1.0 (Candidate Technical Assessment)"
        }
        response = requests.get(api_url, headers=headers, timeout=timeout)
        response.raise_for_status()

        try:
            payload = response.json()
        except ValueError as json_err:
            logging.error("Failed to parse response as JSON: %s", json_err)
            return []

    except requests.exceptions.Timeout:
        logging.error("API request timed out after %d seconds.", timeout)
        return []
    except requests.exceptions.ConnectionError:
        logging.error("Network connection failure when reaching API endpoint.")
        return []
    except requests.exceptions.HTTPError as http_err:
        logging.error("HTTP error encountered: %s", http_err)
        return []
    except requests.exceptions.RequestException as req_err:
        logging.error("Unexpected error during API request: %s", req_err)
        return []

    # Open Library subjects endpoint returns a list of books under the 'works' key.
    # We also defensively check if the payload is directly a list or has 'data'.
    works: List[Dict[str, Any]] = []
    if isinstance(payload, dict):
        works = payload.get("works") or payload.get("data") or payload.get("books") or []
    elif isinstance(payload, list):
        works = payload

    if not isinstance(works, list):
        logging.warning("Unexpected payload structure received from API.")
        return []

    for item in works:
        if not isinstance(item, dict):
            continue

        # Extract Title safely
        raw_title = item.get("title")
        title = str(raw_title).strip() if raw_title is not None else "Unknown Title"
        if not title:
            title = "Unknown Title"

        # Extract Author safely (Open Library returns authors as a list of dicts with 'name')
        raw_authors = item.get("authors")
        author_name = "Unknown Author"
        if isinstance(raw_authors, list) and raw_authors:
            first_author = raw_authors[0]
            if isinstance(first_author, dict):
                author_name = first_author.get("name", "Unknown Author")
            elif isinstance(first_author, str):
                author_name = first_author
        elif isinstance(item.get("author"), str):
            author_name = item.get("author", "Unknown Author")
        elif isinstance(item.get("author_name"), list) and item["author_name"]:
            author_name = item["author_name"][0]

        author = str(author_name).strip() if author_name else "Unknown Author"

        # Extract Publication Year safely
        raw_year = (
            item.get("first_publish_year")
            or item.get("publication_year")
            or item.get("publish_year")
            or item.get("year")
        )

        publication_year: Optional[int] = None
        if raw_year is not None:
            try:
                # Handle cases like "1984" or 1984 or "1984-05-01"
                if isinstance(raw_year, str) and "-" in raw_year:
                    publication_year = int(raw_year.split("-")[0].strip())
                elif isinstance(raw_year, list) and raw_year:
                    publication_year = int(raw_year[0])
                else:
                    publication_year = int(raw_year)
            except (ValueError, TypeError):
                publication_year = None

        extracted_books.append({
            "title": title,
            "author": author,
            "publication_year": publication_year
        })

    logging.info("Successfully fetched and extracted %d books from API.", len(extracted_books))
    return extracted_books


def create_database(db_name: str = DEFAULT_DB_NAME) -> None:
    """
    Create a local SQLite database and initialize the books table with an auto-incrementing
    primary key and a UNIQUE constraint on (title, author) to prevent duplicate records.

    Ensures proper resource management using SQLite context managers.

    Args:
        db_name: Path or filename of the SQLite database file.
    """
    logging.info("Initializing database: %s", db_name)
    conn = None
    try:
        conn = sqlite3.connect(db_name)
        cursor = conn.cursor()
        # Create books table with auto-increment primary key and unique constraint
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                publication_year INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(title, author)
            )
        """)
        conn.commit()
        logging.info("Database and 'books' table ready.")
    except sqlite3.Error as e:
        logging.error("SQLite error while creating database schema: %s", e)
        raise
    finally:
        if conn:
            conn.close()


def store_books(books: List[Dict[str, Any]], db_name: str = DEFAULT_DB_NAME) -> int:
    """
    Insert book records into the SQLite database using parameterized queries to prevent
    SQL injection vulnerabilities. Avoids duplicate entries using INSERT OR IGNORE.

    Args:
        books: List of book dictionaries with keys 'title', 'author', 'publication_year'.
        db_name: Path or filename of the SQLite database.

    Returns:
        The number of newly inserted records.
    """
    if not books:
        logging.warning("No books provided for storage.")
        return 0

    insert_query = """
        INSERT OR IGNORE INTO books (title, author, publication_year)
        VALUES (?, ?, ?)
    """

    conn = None
    inserted_count = 0
    try:
        conn = sqlite3.connect(db_name)
        cursor = conn.cursor()

        # Count records before insertion to calculate newly added rows
        cursor.execute("SELECT COUNT(*) FROM books")
        count_before = cursor.fetchone()[0]

        # Prepare parameterized tuples: (title, author, publication_year)
        records_to_insert = [
            (b["title"], b["author"], b["publication_year"])
            for b in books
        ]

        # Parameterized execution guarantees protection against SQL Injection
        cursor.executemany(insert_query, records_to_insert)
        conn.commit()

        cursor.execute("SELECT COUNT(*) FROM books")
        count_after = cursor.fetchone()[0]
        inserted_count = count_after - count_before

        logging.info(
            "Processed %d records. Inserted %d new records (%d duplicates skipped).",
            len(records_to_insert),
            inserted_count,
            len(records_to_insert) - inserted_count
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


def display_books(db_name: str = DEFAULT_DB_NAME) -> List[tuple]:
    """
    Retrieve stored book records from SQLite using SQL SELECT and display them
    in a clean tabular format in the terminal.

    Args:
        db_name: Path or filename of the SQLite database.

    Returns:
        List of retrieved database rows as tuples.
    """
    conn = None
    try:
        conn = sqlite3.connect(db_name)
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, author, publication_year FROM books ORDER BY id ASC")
        records = cursor.fetchall()

        if not records:
            print("\n[INFO] No records found in the database.")
            return []

        # Terminal Tabular Display
        col_id_w = 6
        col_title_w = 42
        col_author_w = 26
        col_year_w = 8

        total_width = col_id_w + col_title_w + col_author_w + col_year_w + 9
        separator = "=" * total_width
        divider = "-" * total_width

        print("\n" + separator)
        print(f" {'STORED BOOKS IN SQLITE CATALOG (' + db_name + ')':^{total_width - 2}} ")
        print(separator)
        print(
            f"| {'ID':<{col_id_w}} | "
            f"{'Title':<{col_title_w}} | "
            f"{'Author':<{col_author_w}} | "
            f"{'Year':<{col_year_w}} |"
        )
        print(divider)

        for row in records:
            rec_id, title, author, year = row
            # Truncate strings neatly if they exceed column width
            disp_title = (title[: col_title_w - 3] + "...") if len(title) > col_title_w else title
            disp_author = (author[: col_author_w - 3] + "...") if len(author) > col_author_w else author
            disp_year = str(year) if year is not None else "N/A"

            print(
                f"| {rec_id:<{col_id_w}} | "
                f"{disp_title:<{col_title_w}} | "
                f"{disp_author:<{col_author_w}} | "
                f"{disp_year:<{col_year_w}} |"
            )

        print(separator)
        print(f"Total Stored Records: {len(records)}\n")
        return records

    except sqlite3.Error as e:
        logging.error("Failed to retrieve records from database: %s", e)
        return []
    finally:
        if conn:
            conn.close()


def main(api_url: str = DEFAULT_API_URL, db_name: str = DEFAULT_DB_NAME) -> None:
    """
    Main orchestration function:
    1. Initializes SQLite schema.
    2. Fetches book data from REST API.
    3. Persists records to SQLite with duplicate prevention.
    4. Displays stored catalog in a formatted terminal table.
    """
    print("\n===========================================================")
    print(" AccuKnox Technical Assessment - Books API to SQLite")
    print("===========================================================")
    
    # 1. Initialize Database
    create_database(db_name)

    # 2. Fetch Books from external REST API
    books = fetch_books(api_url)

    # 3. Store Books in SQLite
    if books:
        store_books(books, db_name)
    else:
        logging.warning("No book data retrieved from API. Skipping storage.")

    # 4. Retrieve and Display Records
    display_books(db_name)


if __name__ == "__main__":
    target_api = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_API_URL
    target_db = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_DB_NAME
    main(target_api, target_db)
