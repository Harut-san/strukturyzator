from __future__ import annotations

import argparse
import sys

import pandas as pd

from src.io_readers import read_from_file, read_from_text, read_from_text_file, read_from_url
from src.pipeline import save_batch, structure_jobs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CLI Job Structurizer")
    src_group = parser.add_mutually_exclusive_group(required=False)
    src_group.add_argument("--url", type=str, help="Source URL with job postings")
    src_group.add_argument("--file", type=str, help="Local file path (.csv/.xlsx/.txt/.pdf)")
    src_group.add_argument("--text", type=str, help="Raw pasted text containing job postings")
    src_group.add_argument("--text-file", type=str, help="Path to local text file with pasted jobs")

    parser.add_argument("--model", type=str, default="gpt-4.1-mini", help="OpenAI model name")
    parser.add_argument("--output-dir", type=str, default="output", help="Output directory")
    parser.add_argument("--max-records", type=int, default=0, help="Optional cap for number of records")
    parser.add_argument(
        "--max-detail-pages",
        type=int,
        default=30,
        help="Max number of job offer subpages to crawl when URL input is a listing page",
    )
    parser.add_argument(
        "--no-browser-fallback",
        action="store_true",
        help="Disable Playwright fallback for protected/dynamic pages",
    )
    parser.add_argument(
        "--browser-only",
        action="store_true",
        help="Use Playwright browser fetch directly instead of HTTP client",
    )
    parser.add_argument(
        "--headed-browser",
        action="store_true",
        help="Run Playwright in headed mode (useful for manual anti-bot verification)",
    )
    parser.add_argument(
        "--challenge-wait-seconds",
        type=int,
        default=90,
        help="How long to wait in headed mode for manual anti-bot verification",
    )
    return parser


def load_records(args: argparse.Namespace):
    if args.url:
        return read_from_url(
            args.url,
            browser_fallback=not args.no_browser_fallback,
            force_browser=args.browser_only,
            max_detail_pages=max(0, args.max_detail_pages),
            browser_headless=not args.headed_browser,
            challenge_wait_seconds=max(0, args.challenge_wait_seconds),
        )
    if args.file:
        return read_from_file(args.file)
    if args.text:
        return read_from_text(args.text)
    if args.text_file:
        return read_from_text_file(args.text_file)
    return []


def _interactive_fill_args(args: argparse.Namespace) -> argparse.Namespace:
    if args.url or args.file or args.text or args.text_file:
        return args

    print("No source arguments provided. Starting interactive mode.\n")
    while True:
        choice = input("Choose input type [url/file]: ").strip().lower()
        if choice in {"url", "file"}:
            break
        print("Please type 'url' or 'file'.")

    if choice == "url":
        args.url = input("Provide URL: ").strip()
    else:
        args.file = input("Provide file path: ").strip()

    max_records_raw = input("Max records (blank = all): ").strip()
    if max_records_raw:
        try:
            args.max_records = max(0, int(max_records_raw))
        except ValueError:
            print("Invalid max records value, using all.")
            args.max_records = 0
    return args


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    args = _interactive_fill_args(args)

    try:
        records = load_records(args)
    except Exception as exc:  # noqa: BLE001
        print(f"Failed to read input: {exc}", file=sys.stderr)
        return 2

    if args.max_records and args.max_records > 0:
        records = records[: args.max_records]

    if not records:
        print("No records found in the provided input.", file=sys.stderr)
        return 1

    batch = structure_jobs(records=records, model=args.model, show_progress=True)
    summary = save_batch(batch, output_dir=args.output_dir)

    print("Job Structurizer completed.")
    print(f"Total records: {summary.total}")
    print(f"Success: {summary.success_count}")
    print(f"Fallback: {summary.fallback_count}")
    print(f"JSON: {summary.output_json}")
    print(f"CSV:  {summary.output_csv}")
    print(f"HTML: {summary.output_html.resolve()}")

    try:
        preview_df = pd.read_csv(summary.output_csv)
        preview_cols = [
            "Title",
            "skills",
            "skill_categories",
            "seniority",
            "salary min",
            "salary max salary",
            "currency",
            "salary period",
            "city",
            "country",
            "remote_mode",
            "is_management",
            "is_research",
            "is_consulting",
            "is_operations",
            "is_contractor",
        ]
        preview_df = preview_df[[c for c in preview_cols if c in preview_df.columns]]
        print("\nPreview (first 12 rows):")
        print(preview_df.head(12).to_string(index=False))
    except Exception as exc:  # noqa: BLE001
        print(f"\nPreview unavailable: {exc}")

    print("\nTop seniority:")
    for key, value in summary.top_seniority:
        print(f"- {key}: {value}")

    print("\nTop skills:")
    for key, value in summary.top_skills:
        print(f"- {key}: {value}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
