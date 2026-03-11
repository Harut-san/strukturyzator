from pathlib import Path

import httpx
import pandas as pd
from pypdf import PdfWriter

from src.io_readers import read_from_file, read_from_url


def test_read_csv_xlsx_txt_pdf(tmp_path: Path):
    csv_path = tmp_path / "jobs.csv"
    xlsx_path = tmp_path / "jobs.xlsx"
    txt_path = tmp_path / "jobs.txt"
    pdf_path = tmp_path / "jobs.pdf"

    df = pd.DataFrame(
        [
            {"raw_title": "Senior Data Engineer", "raw_description": "Python SQL AWS"},
            {"raw_title": "Data Scientist", "raw_description": "PyTorch ML"},
        ]
    )
    df.to_csv(csv_path, index=False)
    df.to_excel(xlsx_path, index=False)

    txt_path.write_text(
        "Senior Data Engineer\nPython SQL AWS\n\nData Scientist\nPyTorch ML\n",
        encoding="utf-8",
    )

    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    with pdf_path.open("wb") as f:
        writer.write(f)

    csv_jobs = read_from_file(str(csv_path))
    xlsx_jobs = read_from_file(str(xlsx_path))
    txt_jobs = read_from_file(str(txt_path))
    pdf_jobs = read_from_file(str(pdf_path))

    assert len(csv_jobs) == 2
    assert len(xlsx_jobs) == 2
    assert len(txt_jobs) == 2
    assert isinstance(pdf_jobs, list)


def test_read_csv_includes_non_title_columns_in_description(tmp_path: Path):
    csv_path = tmp_path / "jobs_context.csv"
    csv_path.write_text(
        (
            "Job Title,Seniority Level,Department,Employment Type,Experience Required,salary,currency,skills,remote/on-site\n"
            "Frontend Developer,junior,Engineering,full time,1 year+,62000,USD,html|css|js,remote\n"
        ),
        encoding="utf-8",
    )

    jobs = read_from_file(str(csv_path))
    assert len(jobs) == 1
    assert jobs[0].raw_title == "Frontend Developer"
    desc = jobs[0].raw_description
    assert "salary: 62000" in desc
    assert "currency: USD" in desc
    assert "remote_mode: remote" in desc
    assert "skills: html|css|js" in desc


def test_url_extractor_with_fixture(monkeypatch):
    html = """
    <html><body>
      <a href='/jobs/senior-data-engineer'>Senior Data Engineer</a>
      <a href='/jobs/data-scientist'>Data Scientist</a>
      <a href='/about'>About</a>
    </body></html>
    """

    class _Resp:
        def __init__(self, text):
            self.text = text

        def raise_for_status(self):
            return None

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url):
            return _Resp(html)

    monkeypatch.setattr("src.io_readers.httpx.Client", _Client)
    jobs = read_from_url("https://example.com/jobs")
    titles = [j.raw_title for j in jobs]
    assert "Senior Data Engineer" in titles
    assert "Data Scientist" in titles


def test_url_extractor_ignores_filter_and_external_links(monkeypatch):
    html = """
    <html><body>
      <a href='/job-offers/all-locations/testing'>Jobs Warszawa</a>
      <a href='https://rocketjobs.pl/'>rocketjobs.pl</a>
      <a href='/job-offer/senior-qa-engineer-123'>Senior QA Engineer</a>
      <a href='/job-offer/test-automation-engineer-456'>Test Automation Engineer</a>
    </body></html>
    """

    class _Resp:
        def __init__(self, text):
            self.text = text

        def raise_for_status(self):
            return None

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url):
            return _Resp(html)

    monkeypatch.setattr("src.io_readers.httpx.Client", _Client)
    jobs = read_from_url("https://justjoin.it/job-offers/all-locations/testing")
    titles = [j.raw_title for j in jobs]
    assert "Senior QA Engineer" in titles
    assert "Test Automation Engineer" in titles
    assert "Jobs Warszawa" not in titles
    assert "rocketjobs.pl" not in titles


def test_url_reader_falls_back_to_browser_on_403(monkeypatch):
    request = httpx.Request("GET", "https://example.com/jobs")
    response = httpx.Response(status_code=403, request=request)
    exc = httpx.HTTPStatusError("forbidden", request=request, response=response)

    monkeypatch.setattr("src.io_readers._fetch_url_httpx", lambda *_args, **_kwargs: (_ for _ in ()).throw(exc))
    monkeypatch.setattr(
        "src.io_readers._fetch_url_playwright",
        lambda *_args, **_kwargs: "<html><body><a href='/job-offer/qa-1'>QA Engineer</a></body></html>",
    )

    jobs = read_from_url("https://example.com/jobs")
    assert [j.raw_title for j in jobs] == ["QA Engineer"]


def test_url_reader_retries_with_browser_when_httpx_has_no_jobs(monkeypatch):
    monkeypatch.setattr("src.io_readers._fetch_url_httpx", lambda *_args, **_kwargs: "<html><body></body></html>")
    monkeypatch.setattr(
        "src.io_readers._fetch_url_playwright",
        lambda *_args, **_kwargs: "<html><body><a href='/job-offer/sde-1'>Senior Data Engineer</a></body></html>",
    )

    jobs = read_from_url("https://example.com/jobs")
    assert [j.raw_title for j in jobs] == ["Senior Data Engineer"]


def test_url_reader_crawls_detail_pages_from_listing(monkeypatch):
    listing_html = """
    <html><body>
      <a href='/job-offer/senior-data-engineer-1'>Senior Data Engineer</a>
      <a href='/job-offer/data-scientist-2'>Data Scientist</a>
    </body></html>
    """
    detail_1 = """
    <html><body>
      <h1>Senior Data Engineer</h1>
      <div class="job-description">Python SQL AWS Airflow</div>
    </body></html>
    """
    detail_2 = """
    <html><body>
      <h1>Data Scientist</h1>
      <div class="job-description">PyTorch ML experimentation</div>
    </body></html>
    """

    html_by_url = {
        "https://example.com/jobs": listing_html,
        "https://example.com/job-offer/senior-data-engineer-1": detail_1,
        "https://example.com/job-offer/data-scientist-2": detail_2,
    }

    monkeypatch.setattr(
        "src.io_readers._fetch_url_httpx",
        lambda url, timeout_seconds: html_by_url[url],
    )
    monkeypatch.setattr(
        "src.io_readers._fetch_url_playwright",
        lambda *_args, **_kwargs: "<html><body></body></html>",
    )

    jobs = read_from_url("https://example.com/jobs", max_detail_pages=10)
    assert len(jobs) == 2
    assert jobs[0].source_url == "https://example.com/job-offer/senior-data-engineer-1"
    assert jobs[0].raw_description.startswith("Python SQL AWS")
    assert jobs[1].source_url == "https://example.com/job-offer/data-scientist-2"


def test_url_reader_rejects_antibot_listing(monkeypatch):
    monkeypatch.setattr(
        "src.io_readers._fetch_url_httpx",
        lambda *_args, **_kwargs: (
            "<html><body><h1>Security Verification Specialist</h1>"
            "<p>Verification successful. Waiting for it.pracuj.pl to respond</p></body></html>"
        ),
    )
    monkeypatch.setattr(
        "src.io_readers._fetch_url_playwright",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("blocked")),
    )

    try:
        read_from_url("https://it.pracuj.pl/praca?its=testing", browser_fallback=False)
        assert False, "expected RuntimeError for anti-bot listing"
    except RuntimeError as exc:
        assert "anti-bot" in str(exc).lower() or "blocked" in str(exc).lower()
