# CLI Job Structurizer (v1)

## Setup

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
export OPENAI_API_KEY="your_key_here"
```

## Run

Interactive mode (no args):
```bash
python -m src.main
```
Then answer prompts:
- `Choose input type [url/file]`
- `Provide URL` or `Provide file path`
- `Max records (blank = all)`

URL mode:
```bash
python -m src.main --url "https://justjoin.it/"
```

URL mode with browser rendering (best for anti-bot / JS-heavy portals):
```bash
python -m src.main --url "https://it.pracuj.pl/praca?its=testing" --browser-only
```

URL mode with crawling offer subpages (enabled by default):
```bash
python -m src.main --url "https://it.pracuj.pl/praca?its=testing" --browser-only --max-detail-pages 50
```

When anti-bot verification appears (e.g., Cloudflare / security page), run headed mode and solve it manually:
```bash
python -m src.main --url "https://it.pracuj.pl/praca?its=testing" --browser-only --headed-browser --challenge-wait-seconds 120 --max-detail-pages 50
```

File mode:
```bash
python -m src.main --file "/Users/harut/code/hackaton-03-2026/jobs.csv"
```

Text file mode:
```bash
python -m src.main --text-file input.txt
```

Raw text mode:
```bash
python -m src.main --text "Senior Data Engineer\nPython SQL AWS"
```

Optional args:
- `--model gpt-4.1-mini`
- `--output-dir output`
- `--max-records 50`
- `--max-detail-pages 30` (max number of offer subpages crawled from listing URL)
- `--browser-only` (always use Playwright browser fetch for URL input)
- `--no-browser-fallback` (disable fallback from HTTP client to browser)
- `--headed-browser` (open real browser window; useful for anti-bot verification)
- `--challenge-wait-seconds 90` (wait time in headed mode before scraping)

## Output

Generated files are written to `./output`:
- `jobs_structured_<timestamp>.json`
- `jobs_structured_<timestamp>.csv`
- `jobs_structured_<timestamp>.html`

CSV/terminal preview columns include:
- `Title`
- `skills`
- `skill_categories`
- `seniority`
- `salary min`
- `salary max salary`
- `currency`
- `salary period`
- `city`
- `country`
- `remote_mode`
- `is_management`
- `is_research`
- `is_consulting`
- `is_operations`
- `is_contractor`
- `source`
- `source_url`
- `error`

In HTML reports, the original raw input title is available as an expandable `Original title`
section inside the `Title` cell for verification, but it is not a primary output column.

CLI prints totals, success/fallback counts, a preview table, top seniority, and top skills.
It also prints absolute path to the HTML report.
Missing money/location values are kept as null (no guessing).
