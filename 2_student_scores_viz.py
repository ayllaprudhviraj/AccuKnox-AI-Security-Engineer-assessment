"""
Student Test Scores Retrieval, Processing, and Visualization System.
Technical Assessment for AI Security Engineer at AccuKnox (Problem Statement 2).

This module:
1. Connects to a publicly accessible REST API to fetch student academic records.
2. Defensively parses JSON responses, handling network failures, timeouts, and malformed data.
3. Cleans, normalizes, and validates student names and numerical test scores (0-100).
4. Accurately calculates class descriptive metrics (average test score).
5. Generates a publication-grade bar chart using Matplotlib with baseline indicator and value labels.
"""

import logging
import sys
from typing import Any, Dict, List, Optional
import matplotlib.pyplot as plt
import pandas as pd
import requests

# Configure logging for auditability and operational monitoring
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# Live public REST API endpoint containing student records and academic grades
DEFAULT_STUDENT_API_URL = "https://raw.githubusercontent.com/stivenson/students-api/master/students.json"
DEFAULT_OUTPUT_CHART = "student_scores.png"


def fetch_student_data(api_url: str = DEFAULT_STUDENT_API_URL, timeout: int = 10) -> pd.DataFrame:
    """
    Connect to a public REST API endpoint, retrieve student score records,
    and parse them into a structured Pandas DataFrame.

    Handles connection errors, timeouts, HTTP errors, and malformed JSON.
    Safely normalizes both flat ({'student_name', 'score'}) and nested student schemas.

    Args:
        api_url: The REST API endpoint URL.
        timeout: Request timeout in seconds.

    Returns:
        pd.DataFrame: DataFrame with columns ['student_name', 'score'] (or empty DataFrame on failure).
    """
    headers = {
        "User-Agent": "AccuKnox-AISecurity-CandidateAssessment/1.0 (Student Score Visualizer)"
    }

    try:
        logging.info("Fetching student data from API: %s", api_url)
        response = requests.get(api_url, headers=headers, timeout=timeout)
        response.raise_for_status()

        try:
            payload = response.json()
        except ValueError as json_err:
            logging.error("Failed to parse response body as JSON: %s", json_err)
            return pd.DataFrame(columns=["student_name", "score"])

    except requests.exceptions.Timeout:
        logging.error("API request timed out after %d seconds.", timeout)
        return pd.DataFrame(columns=["student_name", "score"])
    except requests.exceptions.ConnectionError:
        logging.error("Network connection failure when reaching student API endpoint.")
        return pd.DataFrame(columns=["student_name", "score"])
    except requests.exceptions.HTTPError as http_err:
        logging.error("HTTP error encountered from API: %s", http_err)
        return pd.DataFrame(columns=["student_name", "score"])
    except requests.exceptions.RequestException as req_err:
        logging.error("Unexpected error during API request: %s", req_err)
        return pd.DataFrame(columns=["student_name", "score"])

    # Extract raw records from various API container formats
    raw_records: List[Dict[str, Any]] = []
    if isinstance(payload, list):
        raw_records = payload
    elif isinstance(payload, dict):
        raw_records = (
            payload.get("students")
            or payload.get("data")
            or payload.get("records")
            or payload.get("users")
            or []
        )

    if not isinstance(raw_records, list):
        logging.warning("Received invalid payload structure from API (expected list).")
        return pd.DataFrame(columns=["student_name", "score"])

    normalized_data: List[Dict[str, Any]] = []
    for item in raw_records:
        if not isinstance(item, dict):
            continue

        # Extract student name
        raw_name = (
            item.get("student_name")
            or item.get("name")
            or item.get("full_name")
            or item.get("student")
        )
        if raw_name is None:
            raw_name = "Unknown Student"
        student_name = str(raw_name).strip()
        if not student_name:
            student_name = "Unknown Student"

        # Extract test score
        # Supports direct score, or GPA/grades list (e.g. [2.3, 4.3, 5.0] on a 5-point scale -> 0-100)
        raw_score = item.get("score") if "score" in item else item.get("test_score")
        if raw_score is None and "grades" in item and isinstance(item["grades"], list) and item["grades"]:
            numeric_grades = [g for g in item["grades"] if isinstance(g, (int, float))]
            if numeric_grades:
                avg_grade = sum(numeric_grades) / len(numeric_grades)
                # If maximum possible grade is <= 5 (standard 5.0 scale), normalize to percentage out of 100
                if max(numeric_grades) <= 5.0:
                    raw_score = round(avg_grade * 20.0, 2)
                else:
                    raw_score = round(avg_grade, 2)

        normalized_data.append({
            "student_name": student_name,
            "score": raw_score
        })

    df = pd.DataFrame(normalized_data, columns=["student_name", "score"])
    logging.info("Extracted %d student records from API response.", len(df))
    return df


def clean_student_scores(df: pd.DataFrame) -> pd.DataFrame:
    """
    Validate, sanitize, and normalize student test score data:
    1. Ensures required columns ('student_name', 'score') are present.
    2. Coerces non-numeric or malformed score values into NaN.
    3. Drops null, NaN, or non-numeric scores.
    4. Filters scores to realistic test score bounds (0 <= score <= 100).
    5. Strips empty or whitespace-only student names.

    Args:
        df: Raw DataFrame from API ingestion.

    Returns:
        pd.DataFrame: Cleaned and filtered DataFrame.
    """
    if df.empty or "score" not in df.columns or "student_name" not in df.columns:
        logging.warning("DataFrame is empty or missing required columns.")
        return pd.DataFrame(columns=["student_name", "score"])

    cleaned = df.copy()

    # Normalize student_name
    cleaned["student_name"] = cleaned["student_name"].astype(str).str.strip()
    cleaned = cleaned[cleaned["student_name"] != ""]

    # Coerce score to numeric and drop invalid entries
    cleaned["score"] = pd.to_numeric(cleaned["score"], errors="coerce")
    cleaned = cleaned.dropna(subset=["score"])

    # Bound scores to valid percentage range [0, 100]
    cleaned = cleaned[(cleaned["score"] >= 0) & (cleaned["score"] <= 100)]

    logging.info("Data cleaning complete: %d valid records retained.", len(cleaned))
    return cleaned


def calculate_average_score(df: pd.DataFrame) -> Optional[float]:
    """
    Calculate the accurate arithmetic mean of test scores.

    Args:
        df: Cleaned student scores DataFrame.

    Returns:
        float: Arithmetic average score, or None if dataset is empty.
    """
    if df.empty or "score" not in df.columns or df["score"].dropna().empty:
        logging.warning("No valid numeric scores available to calculate average.")
        return None

    avg_score = float(df["score"].mean())
    logging.info("Accurately calculated class average score: %.2f", avg_score)
    return avg_score


def generate_score_barchart(
    df: pd.DataFrame,
    avg_score: Optional[float] = None,
    output_path: str = DEFAULT_OUTPUT_CHART
) -> bool:
    """
    Generate a professional bar chart visualizing student performance using Matplotlib:
    - Vertical bars per student with precise score heights.
    - Prominent dashed threshold line marking class average.
    - Numerical data labels positioned on top of each bar.
    - Clean typography, styled axes, grid lines, and high resolution (300 DPI).

    Args:
        df: Cleaned student scores DataFrame.
        avg_score: Precomputed average score (calculated if omitted).
        output_path: Filepath where the PNG chart will be saved.

    Returns:
        bool: True if chart was successfully saved, False otherwise.
    """
    if df.empty:
        print("[WARNING] Cannot generate chart: No valid student records to display.")
        return False

    if avg_score is None:
        avg_score = calculate_average_score(df)

    plt.figure(figsize=(10, 6))

    # Bar chart styling
    bar_color = "#2563eb"  # Professional blue
    edge_color = "#1e40af"
    bars = plt.bar(
        df["student_name"],
        df["score"],
        color=bar_color,
        edgecolor=edge_color,
        width=0.55,
        zorder=3
    )

    # Class average threshold line
    if avg_score is not None:
        plt.axhline(
            avg_score,
            color="#dc2626",  # Red indicator
            linestyle="--",
            linewidth=1.8,
            label=f"Class Average ({avg_score:.2f})",
            zorder=4
        )

    # Numerical labels above each bar
    for bar in bars:
        height = bar.get_height()
        plt.text(
            bar.get_x() + bar.get_width() / 2.0,
            height + 1.2,
            f"{height:.1f}",
            ha="center",
            va="bottom",
            fontsize=9.5,
            weight="bold",
            color="#1e293b"
        )

    plt.title("Student Test Performance & Class Baseline Analysis", fontsize=14, weight="bold", pad=15)
    plt.xlabel("Student Name", fontsize=11, labelpad=10, weight="bold")
    plt.ylabel("Test Score (0 - 100)", fontsize=11, labelpad=10, weight="bold")
    plt.ylim(0, 110)
    plt.xticks(rotation=15, ha="right", fontsize=10)
    plt.yticks(range(0, 101, 10), fontsize=9)
    plt.grid(axis="y", linestyle=":", alpha=0.6, zorder=0)
    plt.legend(loc="upper right", frameon=True, shadow=True)
    plt.tight_layout()

    plt.savefig(output_path, dpi=300)
    plt.close()
    print(f"[SUCCESS] Student performance chart successfully generated and saved to '{output_path}'.")
    return True


def analyze_and_plot(df: pd.DataFrame, output_path: str = DEFAULT_OUTPUT_CHART) -> None:
    """
    Workflow coordinator for cleaning, computing, and plotting.
    Preserves backward compatibility with earlier script signatures.
    """
    cleaned_df = clean_student_scores(df)
    if cleaned_df.empty:
        print("[WARNING] No valid student scores to analyze or plot.")
        return

    avg = calculate_average_score(cleaned_df)
    generate_score_barchart(cleaned_df, avg_score=avg, output_path=output_path)


def main(api_url: str = DEFAULT_STUDENT_API_URL, output_path: str = DEFAULT_OUTPUT_CHART) -> None:
    """
    Main orchestration routine:
    1. Fetches student scores from external REST API.
    2. Cleans and normalizes dataset.
    3. Computes class average.
    4. Generates visual report.
    """
    print("\n===========================================================")
    print(" AccuKnox Technical Assessment - Student Scores Viz")
    print("===========================================================")

    raw_df = fetch_student_data(api_url)
    cleaned_df = clean_student_scores(raw_df)

    if cleaned_df.empty:
        print("[ERROR] Pipeline terminated: No valid student records retrieved from API.")
        return

    avg_score = calculate_average_score(cleaned_df)
    print(f"\nExtracted {len(cleaned_df)} Valid Student Records:")
    for _, row in cleaned_df.iterrows():
        print(f" - {row['student_name']:<20}: {row['score']:.1f}")

    if avg_score is not None:
        print(f"\nCalculated Class Average: {avg_score:.2f}")

    generate_score_barchart(cleaned_df, avg_score=avg_score, output_path=output_path)


if __name__ == "__main__":
    target_api = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_STUDENT_API_URL
    target_out = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUTPUT_CHART
    main(target_api, target_out)
