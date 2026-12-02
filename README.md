# AccuKnox Technical Assessment: Engineering Solutions

**Candidate Assessment Submission**  
**Role:** AI Security Engineer  
**Language & Tools:** Python 3.12+, SQLite 3, Requests, Pandas, Matplotlib  

---

## Table of Contents
1. [Problem 1: Books API Data Retrieval and Storage](#problem-1-books-api-data-retrieval-and-storage)
2. [Problem 2: Student Test Scores Processing & Visualization](#problem-2-student-test-scores-processing--visualization)
3. [Problem 3: CSV Data Import to SQLite Database](#problem-3-csv-data-import-to-sqlite-database)
4. [Testing Strategy & Test Suites Summary](#testing-strategy--test-suites-summary)
5. [Complete Execution Guide](#complete-execution-guide)

---

## Problem 1: Books API Data Retrieval and Storage

### Objective
Fetch live book records from a public REST API over HTTPS, clean/normalize attributes (title, author, publication year), persist them into a local SQLite database (`books.db`), and present the stored data in a clean terminal table.

### Technologies
- Python `requests` (with timeout and header configuration)
- Python standard `sqlite3`
- Python `logging` for auditability

### API Source
- **API**: Open Library Subjects API
- **Endpoint**: `https://openlibrary.org/subjects/science_fiction.json?limit=15`

### Security Highlights
- **SQL Injection Prevention**: Uses parameterized queries (`INSERT OR IGNORE INTO books VALUES (?, ?, ?)`) with zero string formatting.
- **Idempotency**: Compound `UNIQUE(title, author)` constraint prevents duplicate rows on repeated executions.
- **Resource Management**: Safe database connection closure using `try ... finally` blocks.

---

## Problem 2: Student Test Scores Processing & Visualization

### Objective
Build an automated data pipeline that:
1. Connects to a public REST API to retrieve student academic records.
2. Defensively validates, cleans, and normalizes test score distributions.
3. Accurately calculates class descriptive metrics (arithmetic mean score).
4. Produces a publication-ready bar chart (`student_scores.png`) using Matplotlib with a baseline average threshold indicator and score value labels.

### Technologies
- **Python 3.12+**
- **Requests**: Network retrieval with status code validation and error handling.
- **Pandas**: Structured tabular data cleaning, null handling, type coercion (`to_numeric`), and outlier bounding.
- **Matplotlib**: Vector-quality data visualization (300 DPI, styled bars, baseline indicator, value annotations).

### API Source & Ingestion
- **Public API Endpoint**: `https://raw.githubusercontent.com/stivenson/students-api/master/students.json`
- **Schema Agility**: 
  - Supports flat records: `[{"student_name": "...", "score": 88}]`
  - Supports nested records with subject grades: `{"students": [{"name": "...", "grades": [3.3, 4.0, 3.8]}]}`
  - Normalizes 5.0 grade-point scales to 0–100 percentage values.

### Data Cleaning & Error Handling
- **Missing / Null / Malformed Scores**: Coerced safely via `pd.to_numeric(errors="coerce")` followed by `dropna(subset=["score"])`.
- **Score Range Validation**: Filters test scores to valid range `0 <= score <= 100`.
- **Student Name Sanitization**: Strips whitespace, removes empty names, and defaults missing identifiers to `"Unknown Student"`.
- **Resilience**: Explicit exception traps for `requests.exceptions.Timeout`, `requests.exceptions.ConnectionError`, `requests.exceptions.HTTPError`, and `ValueError` (invalid JSON bodies).
- **Empty Dataset Protection**: `calculate_average_score()` and `generate_score_barchart()` safely return warnings and exit gracefully if no valid records exist.

---

## Problem 3: CSV Data Import to SQLite Database

### Objective
Build a modular, secure, and production-grade ingestion utility that reads user information (`name`, `email`) from a CSV file, applies strict validation rules, inserts valid records into a local SQLite database (`users.db`), and prints the stored catalog in a terminal table.

### Technologies
- **Python Standard Library Only**: `csv`, `sqlite3`, `re`, `logging`, `pathlib`. Zero external dependencies needed.

### Database Schema (`users.db`)
```sql
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    email TEXT NOT NULL UNIQUE,
    imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Validation Strategy & Security Guardrails
1. **RFC 5322 Email Validation**:
   - Matches against regex: `^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$`.
   - Rejects missing `@`, missing domains, spaces, and malformed strings.
   - Normalizes emails to lowercase to guarantee case-insensitive uniqueness.
2. **Name Sanitization**:
   - Strips leading and trailing whitespace.
   - Rejects empty, whitespace-only, or `None` values.
3. **Duplicate Prevention**:
   - Uses `UNIQUE` constraint on the `email` column.
   - Executes parameterized `INSERT OR IGNORE INTO users (name, email) VALUES (?, ?)` to avoid transaction failures when duplicate rows are encountered.
4. **Resilient CSV Parsing**:
   - Uses `csv.DictReader` with lowercase stripped column matching.
   - Skips empty rows, blank lines, and corrupted entries without interrupting valid rows.
   - Detects empty CSV files or missing header columns (`name`, `email`) and exits gracefully.
5. **Safe Database Management**:
   - Parameterized SQL execution prevents SQL injection vulnerabilities.
   - Explicit `conn.commit()` and `conn.rollback()` handling inside `try ... finally` blocks.

---

## Testing Strategy & Test Suites Summary

The project provides three isolated, deterministic test suites using Python's `unittest` framework:

| Test File | Target Module | Test Count | Key Scenarios Covered |
|---|---|---|---|
| [`test_api_books_to_sqlite.py`](./test_api_books_to_sqlite.py) | `1_api_books_to_sqlite.py` | 10 | Schema creation, parameterized insert, duplicate prevention, null/date parsing, connection failure, HTTP errors, bad JSON, empty database display |
| [`test_student_scores_viz.py`](./test_student_scores_viz.py) | `2_student_scores_viz.py` | 11 | Flat & nested student JSON, score cleaning, arithmetic average, out-of-range bounds, timeouts, HTTP 500, chart generation |
| [`test_csv_to_sqlite.py`](./test_csv_to_sqlite.py) | `3_csv_to_sqlite.py` | 8 | Valid CSV parsing, schema verification, duplicate email skipping, invalid email formats, missing columns, empty CSV, non-existent files, empty DB display |

**Total Test Count:** **29 unit tests (100% passing)**.

---

## Complete Execution Guide

### 1. Environment Setup
```powershell
pip install -r requirements.txt
```

### 2. Run Problem 1 (Books API to SQLite)
```powershell
# Execute application against live API:
python 1_api_books_to_sqlite.py

# Run unit tests:
python -m unittest test_api_books_to_sqlite.py -v
```

### 3. Run Problem 2 (Student Scores Visualization)
```powershell
# Execute application against live API:
python 2_student_scores_viz.py

# Run unit tests:
python -m unittest test_student_scores_viz.py -v
```

### 4. Run Problem 3 (CSV Data Import to SQLite)
```powershell
# Execute application (creates sample users.csv if missing and inserts into users.db):
python 3_csv_to_sqlite.py

# Run unit tests:
python -m unittest test_csv_to_sqlite.py -v
```

### 5. Run Entire Test Suite (All 29 Tests)
```powershell
python -m unittest discover -p "test_*.py" -v
```
