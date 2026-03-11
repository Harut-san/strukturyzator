from __future__ import annotations

import re
import json
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin, urlparse

import httpx
import pandas as pd
from bs4 import BeautifulSoup
from pypdf import PdfReader

from src.schema import InputJob

TITLE_CANDIDATES = ["raw_title", "title", "job_title", "position", "name", "role"]
DESC_CANDIDATES = ["raw_description", "description", "job_description", "content", "text", "summary"]
PROTECTED_STATUS_CODES = {401, 403, 406, 429}
TABULAR_FIELD_CANONICAL: dict[str, str] = {
    "job title": "title",
    "title": "title",
    "position": "title",
    "role": "title",
    "seniority level": "seniority_level",
    "seniority": "seniority_level",
    "department": "department",
    "employment type": "employment_type",
    "experience required": "experience_required",
    "experience": "experience_required",
    "salary": "salary",
    "salary min": "salary_min",
    "salary max": "salary_max",
    "currency": "currency",
    "skills": "skills",
    "remote/on-site": "remote_mode",
    "remote mode": "remote_mode",
}
TABULAR_CONTEXT_ORDER = [
    "seniority_level",
    "department",
    "employment_type",
    "experience_required",
    "salary",
    "salary_min",
    "salary_max",
    "currency",
    "skills",
    "remote_mode",
]
ANTI_BOT_TOKENS_STRONG = [
    "verify you are human",
    "checking your browser",
    "enable javascript and cookies",
    "cf-challenge",
    "challenge-platform",
    "turnstile",
    "g-recaptcha",
    "hcaptcha",
]
ANTI_BOT_TOKENS_WEAK = [
    "cloudflare",
    "captcha",
    "security check",
    "verification successful",
    "waiting for",
]


def _pick_column(columns: list[str], candidates: Iterable[str]) -> str | None:
    lowered = {c.lower(): c for c in columns}
    for candidate in candidates:
        if candidate in lowered:
            return lowered[candidate]
    return None


def _analyze_table_columns(columns: list[str]) -> dict[str, str]:
    # Closed dictionary mapping of raw headers into a canonical schema vocabulary.
    mapping: dict[str, str] = {}
    for col in columns:
        normalized = str(col).strip().lower()
        canonical = TABULAR_FIELD_CANONICAL.get(normalized)
        if canonical:
            mapping[col] = canonical
    return mapping


def _split_text_to_jobs(text: str, source: str, source_url: str | None = None) -> list[InputJob]:
    cleaned = re.sub(r"\r", "", text or "")
    blocks = [b.strip() for b in re.split(r"\n\s*\n+", cleaned) if b.strip()]
    jobs: list[InputJob] = []

    for block in blocks:
        lines = [ln.strip(" -\t") for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        raw_title = lines[0][:180]
        raw_description = "\n".join(lines[1:]).strip()
        jobs.append(InputJob(raw_title=raw_title, raw_description=raw_description, source=source, source_url=source_url))

    # If text had no block separators, keep one record
    if not jobs and cleaned.strip():
        first_line = cleaned.strip().splitlines()[0][:180]
        jobs.append(InputJob(raw_title=first_line, raw_description=cleaned.strip(), source=source, source_url=source_url))

    return jobs


def _is_likely_job_detail_href(href: str) -> bool:
    h = (href or "").lower()
    if not h:
        return False

    # Strong positive patterns for detail pages.
    if "/job-offer/" in h:
        return True

    # Generic detail-like paths, but reject listing/filter/navigation pages.
    negative_tokens = [
        "all-locations",
        "all-cities",
        "location",
        "locations",
        "city",
        "cities",
        "category",
        "categories",
        "filter",
        "filters",
        "tag",
        "tags",
        "rocketjobs.pl",
        "newsletter",
        "blog",
        "faq",
        "about",
        "companies",
    ]
    if any(tok in h for tok in negative_tokens):
        return False

    return any(pat in h for pat in ["/job/", "/jobs/", "/career/", "/careers/", "/vacancy/", "/position/"])


def _normalize_host(host: str) -> str:
    h = (host or "").strip().lower()
    return h[4:] if h.startswith("www.") else h


def _same_domain(host_a: str, host_b: str) -> bool:
    a = _normalize_host(host_a)
    b = _normalize_host(host_b)
    return bool(a and b and (a == b or a.endswith(f".{b}") or b.endswith(f".{a}")))


def _extract_jobs_from_jsonld(soup: BeautifulSoup, source_url: str) -> list[InputJob]:
    jobs: list[InputJob] = []
    seen: set[str] = set()

    def visit(node: object) -> None:
        if isinstance(node, dict):
            node_type = str(node.get("@type", "")).lower()
            if node_type == "jobposting":
                title = str(node.get("title", "")).strip()
                description = str(node.get("description", "")).strip()
                key = title.lower()
                if title and key not in seen:
                    seen.add(key)
                    jobs.append(
                        InputJob(
                            raw_title=title[:180],
                            raw_description=description,
                            source="url",
                            source_url=source_url,
                        )
                    )
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for item in node:
                visit(item)

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        text = script.string or script.get_text() or ""
        if not text.strip():
            continue
        try:
            payload = json.loads(text)
        except Exception:
            continue
        visit(payload)

    return jobs


def _extract_offer_links_from_listing_html(html: str, source_url: str, max_links: int) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    source_host = urlparse(source_url).netloc.lower()
    links: list[str] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href = (anchor.get("href") or "").strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue

        absolute_url = urljoin(source_url, href)
        parsed = urlparse(absolute_url)
        if not parsed.scheme.startswith("http"):
            continue
        if source_host and not _same_domain(parsed.netloc.lower(), source_host):
            continue

        href_l = absolute_url.lower()
        text_l = " ".join(anchor.stripped_strings).lower()
        path_l = (parsed.path or "").lower()

        looks_like_job = _is_likely_job_detail_href(path_l) or _is_likely_job_detail_href(href_l)
        if not looks_like_job and "/praca/" in path_l and "/praca?" not in href_l:
            looks_like_job = True
        if not looks_like_job and "/oferta/" in path_l:
            looks_like_job = True
        if not looks_like_job and any(p in path_l for p in ["/kariera/", "/oferty-pracy/", "/jobs/", "/careers/"]):
            looks_like_job = True

        if not looks_like_job:
            continue

        noisy_text = any(
            token in text_l
            for token in [
                "filtr",
                "sortuj",
                "następna",
                "poprzednia",
                "lokalizacja",
                "strona",
                "search",
                "szukaj",
            ]
        )
        if noisy_text:
            continue

        normalized = absolute_url.rstrip("/")
        if normalized in seen:
            continue
        seen.add(normalized)
        links.append(normalized)
        if len(links) >= max_links:
            break

    return links


def _looks_like_antibot_page(text: str) -> bool:
    lowered = (text or "").strip().lower()
    if not lowered:
        return False
    if any(token in lowered for token in ANTI_BOT_TOKENS_STRONG):
        return True
    weak_hits = sum(1 for token in ANTI_BOT_TOKENS_WEAK if token in lowered)
    return weak_hits >= 2


def _extract_job_from_detail_html(html: str, source_url: str) -> InputJob | None:
    if _looks_like_antibot_page(html):
        return None

    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    jsonld_jobs = _extract_jobs_from_jsonld(soup, source_url=source_url)
    if jsonld_jobs:
        best = max(jsonld_jobs, key=lambda j: len((j.raw_description or "").strip()))
        if best.raw_title.strip():
            return best

    title = ""
    h1 = soup.find("h1")
    if h1:
        title = " ".join(h1.stripped_strings).strip()
    if not title:
        title = (soup.title.string.strip() if soup.title and soup.title.string else "").strip()

    description_selectors = [
        "[data-test*='description']",
        "[data-testid*='description']",
        ".description",
        ".job-description",
        ".offer-description",
        "article",
        "main",
    ]
    description = ""
    matched_selector = False
    for selector in description_selectors:
        node = soup.select_one(selector)
        if not node:
            continue
        text = node.get_text("\n", strip=True).strip()
        if len(text) > len(description):
            description = text
            matched_selector = True

    # Avoid treating generic listing/filter pages as detail pages.
    if not matched_selector and not h1:
        return None

    if not title and not description:
        return None

    if not title and description:
        first = description.splitlines()[0].strip()
        title = first[:180]

    # Keep prompt size under control for LLM extraction.
    description = description[:12000]
    return InputJob(
        raw_title=title[:180],
        raw_description=description,
        source="url",
        source_url=source_url,
    )


def read_from_text(text: str) -> list[InputJob]:
    return _split_text_to_jobs(text, source="text")


def read_from_text_file(path: str) -> list[InputJob]:
    content = Path(path).read_text(encoding="utf-8")
    return _split_text_to_jobs(content, source=f"text_file:{path}")


def read_from_pdf(path: str) -> list[InputJob]:
    reader = PdfReader(path)
    parts: list[str] = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return _split_text_to_jobs("\n".join(parts), source=f"pdf:{path}")


def read_from_table(path: str) -> list[InputJob]:
    p = Path(path)
    suffix = p.suffix.lower()

    if suffix == ".csv":
        df = pd.read_csv(path)
    elif suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(path)
    else:
        raise ValueError(f"Unsupported tabular format: {suffix}")

    if df.empty:
        return []

    columns = [str(c) for c in df.columns]
    title_col = _pick_column(columns, TITLE_CANDIDATES)
    desc_col = _pick_column(columns, DESC_CANDIDATES)
    canonical_map = _analyze_table_columns(columns)

    if title_col is None:
        first_obj_col = next((col for col in columns if df[col].dtype == "object"), None)
        title_col = first_obj_col or columns[0]

    jobs: list[InputJob] = []
    for _, row in df.iterrows():
        raw_title = str(row.get(title_col, "") or "").strip()
        canonical_context: dict[str, str] = {}
        extra_context: list[str] = []
        for col in columns:
            if col == title_col:
                continue
            value = row.get(col, "")
            if pd.isna(value):
                continue
            text = str(value).strip()
            if not text:
                continue
            canonical_key = canonical_map.get(col)
            if canonical_key:
                canonical_context[canonical_key] = text
            else:
                extra_context.append(f"{col}: {text}")

        raw_description = str(row.get(desc_col, "") or "").strip() if desc_col else ""
        ordered_context = [f"{k}: {canonical_context[k]}" for k in TABULAR_CONTEXT_ORDER if k in canonical_context]
        if extra_context:
            ordered_context.extend(extra_context)
        if ordered_context:
            tabular_context = "\n".join(ordered_context)
            raw_description = f"{raw_description}\n{tabular_context}".strip()
        if not raw_title and not raw_description:
            continue
        jobs.append(
            InputJob(
                raw_title=raw_title or raw_description[:180],
                raw_description=raw_description,
                source=f"file:{path}",
            )
        )
    return jobs


def read_from_file(path: str) -> list[InputJob]:
    suffix = Path(path).suffix.lower()
    if suffix in {".csv", ".xlsx", ".xls"}:
        return read_from_table(path)
    if suffix == ".txt":
        return read_from_text_file(path)
    if suffix == ".pdf":
        return read_from_pdf(path)
    raise ValueError(f"Unsupported file type: {suffix}")


def _fetch_url_httpx(url: str, timeout_seconds: int) -> str:
    with httpx.Client(timeout=timeout_seconds, follow_redirects=True) as client:
        response = client.get(url)
        response.raise_for_status()
    return response.text


def _fetch_url_playwright(
    url: str,
    timeout_seconds: int,
    browser_headless: bool = True,
    challenge_wait_seconds: int = 90,
) -> str:
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Browser fallback requires Playwright. Install with: pip install playwright && "
            "python -m playwright install chromium"
        ) from exc

    timeout_ms = max(timeout_seconds, 1) * 1000
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=browser_headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-first-run",
                "--no-default-browser-check",
            ],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="pl-PL",
        )
        page = context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            try:
                page.wait_for_load_state("networkidle", timeout=min(timeout_ms, 15000))
            except PlaywrightTimeoutError:
                # Some pages keep long polling connections open.
                pass
            html = page.content()

            if _looks_like_antibot_page(html):
                if browser_headless:
                    raise RuntimeError(
                        "Anti-bot verification page detected. Retry with headed browser mode "
                        "(--headed-browser) and solve verification manually."
                    )
                wait_ms = max(0, challenge_wait_seconds) * 1000
                if wait_ms > 0:
                    page.wait_for_timeout(wait_ms)
                    html = page.content()
                if _looks_like_antibot_page(html):
                    raise RuntimeError(
                        "Anti-bot verification still active after waiting. Complete verification in browser and retry."
                    )
            return html
        finally:
            context.close()
            browser.close()


def _extract_jobs_from_html(html: str, source_url: str) -> list[InputJob]:
    if _looks_like_antibot_page(html):
        return []

    soup = BeautifulSoup(html, "lxml")

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    # Prefer structured offer list data when available.
    jobs: list[InputJob] = _extract_jobs_from_jsonld(soup, source_url=source_url)

    # If JSON-LD did not provide offers, fallback to anchor heuristics.
    if not jobs:
        # Heuristic #1: links that look like job URLs
        source_host = urlparse(source_url).netloc.lower()
        for anchor in soup.find_all("a", href=True):
            href = anchor.get("href", "")
            text = " ".join(anchor.stripped_strings)
            if not text:
                continue

            href_l = href.lower()
            text_l = text.lower()
            looks_like_job = _is_likely_job_detail_href(href_l)
            looks_like_title = 8 < len(text) < 180 and any(ch.isalpha() for ch in text)
            # Ignore obvious navigation/filter/external anchor text.
            noisy_text = any(
                token in text_l
                for token in [
                    "jobs warszawa",
                    "all locations",
                    "all cities",
                    "browse jobs",
                    "filter",
                    "filters",
                    "rocketjobs",
                    "city",
                    "miasto",
                ]
            )
            external_domain = "://" in href and source_host and source_host not in href_l

            if looks_like_job and looks_like_title and not noisy_text and not external_domain:
                jobs.append(
                    InputJob(
                        raw_title=text.strip(),
                        raw_description="",
                        source="url",
                        source_url=source_url,
                    )
                )

    # Heuristic #2: fallback to headings if no links matched.
    if not jobs:
        for heading in soup.find_all(["h1", "h2", "h3"]):
            text = " ".join(heading.stripped_strings)
            if len(text) >= 8 and len(text) <= 180:
                jobs.append(
                    InputJob(
                        raw_title=text,
                        raw_description="",
                        source="url",
                        source_url=source_url,
                    )
                )

    # Heuristic #3: fallback to text blocks
    if not jobs:
        page_text = soup.get_text("\n", strip=True)
        jobs = _split_text_to_jobs(page_text, source="url", source_url=source_url)

    # Dedupe by title
    deduped: list[InputJob] = []
    seen: set[str] = set()
    for item in jobs:
        key = item.raw_title.lower().strip()
        if key and key not in seen:
            seen.add(key)
            deduped.append(item)

    return deduped


def read_from_url(
    url: str,
    timeout_seconds: int = 20,
    browser_fallback: bool = True,
    force_browser: bool = False,
    max_detail_pages: int = 30,
    browser_headless: bool = True,
    challenge_wait_seconds: int = 90,
) -> list[InputJob]:
    used_browser = force_browser

    def _fetch_html(target_url: str, force_browser_for_call: bool) -> tuple[str, bool]:
        if force_browser_for_call:
            return (
                _fetch_url_playwright(
                    url=target_url,
                    timeout_seconds=timeout_seconds,
                    browser_headless=browser_headless,
                    challenge_wait_seconds=challenge_wait_seconds,
                ),
                True,
            )
        try:
            return _fetch_url_httpx(url=target_url, timeout_seconds=timeout_seconds), False
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code if exc.response is not None else None
            if browser_fallback and status_code in PROTECTED_STATUS_CODES:
                return (
                    _fetch_url_playwright(
                        url=target_url,
                        timeout_seconds=timeout_seconds,
                        browser_headless=browser_headless,
                        challenge_wait_seconds=challenge_wait_seconds,
                    ),
                    True,
                )
            raise

    html, listing_used_browser = _fetch_html(url, force_browser_for_call=force_browser)
    used_browser = used_browser or listing_used_browser
    if _looks_like_antibot_page(html):
        raise RuntimeError(
            "Listing page is blocked by anti-bot verification. Use --headed-browser and complete verification."
        )

    jobs = _extract_jobs_from_html(html=html, source_url=url)

    if max_detail_pages > 0:
        detail_urls = _extract_offer_links_from_listing_html(html=html, source_url=url, max_links=max_detail_pages)
        if detail_urls:
            detailed_jobs: list[InputJob] = []
            for detail_url in detail_urls:
                try:
                    detail_html, _detail_used_browser = _fetch_html(
                        detail_url, force_browser_for_call=(force_browser or used_browser)
                    )
                    job = _extract_job_from_detail_html(html=detail_html, source_url=detail_url)
                    if job and job.raw_title.strip():
                        detailed_jobs.append(job)
                except Exception:
                    continue

            deduped_details: list[InputJob] = []
            seen_urls: set[str] = set()
            seen_titles: set[str] = set()
            for item in detailed_jobs:
                key_url = (item.source_url or "").strip().lower().rstrip("/")
                key_title = (item.raw_title or "").strip().lower()
                if key_url and key_url in seen_urls:
                    continue
                if key_title and key_title in seen_titles:
                    continue
                if key_url:
                    seen_urls.add(key_url)
                if key_title:
                    seen_titles.add(key_title)
                deduped_details.append(item)
            if deduped_details:
                return deduped_details

    if jobs:
        return jobs

    if browser_fallback and not used_browser:
        browser_html, _browser_used = _fetch_html(url, force_browser_for_call=True)
        return _extract_jobs_from_html(html=browser_html, source_url=url)

    return []
