"""
parser.py

Core analysis engine for Page Pulse.

Given a URL, fetches the page over HTTP(S) and extracts a set of
lightweight "page health" signals: response status, response time,
title, meta description, heading structure, image accessibility,
and an approximate word count.

Kept deliberately dependency-light (requests + BeautifulSoup) so the
whole tool can run comfortably on a free-tier deployment.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, asdict
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup


# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

REQUEST_TIMEOUT = 10  # seconds
MAX_REDIRECTS = 5
USER_AGENT = (
    "PagePulse/1.0 (+https://github.com/AKASHZENDEKAR/page-pulse) "
    "WebAuditBot"
)


class PageAnalysisError(Exception):
    """Raised for any expected/handled failure while analyzing a page.

    Carries an HTTP-style status code so the Flask layer can translate
    it directly into a JSON error response without re-deriving intent.
    """

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class PageReport:
    """Structured result of a successful page analysis."""

    status: int
    response_time: str
    title: str
    meta_description: str
    h1_count: int
    missing_alt_images: int
    word_count: int

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------
# Validation helpers
# --------------------------------------------------------------------------

def normalize_and_validate_url(raw_url: str) -> str:
    """Validate a user-supplied URL and normalize it for fetching.

    Adds an https:// scheme if one is missing, and rejects anything
    that isn't a plausible http(s) URL with a hostname.
    """
    if not raw_url or not raw_url.strip():
        raise PageAnalysisError("Please provide a URL to analyze.", 400)

    candidate = raw_url.strip()

    if not candidate.startswith(("http://", "https://")):
        candidate = f"https://{candidate}"

    parsed = urlparse(candidate)

    if not parsed.netloc or "." not in parsed.netloc:
        raise PageAnalysisError(
            "That doesn't look like a valid URL. Try something like "
            "example.com or https://example.com.",
            400,
        )

    if parsed.scheme not in ("http", "https"):
        raise PageAnalysisError(
            "Only http:// and https:// URLs are supported.", 400
        )

    return candidate


# --------------------------------------------------------------------------
# Extraction helpers
# --------------------------------------------------------------------------

def _extract_title(soup: BeautifulSoup) -> str:
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    return "Untitled Page"


def _extract_meta_description(soup: BeautifulSoup) -> str:
    tag = soup.find("meta", attrs={"name": "description"})
    if not tag:
        tag = soup.find("meta", attrs={"property": "og:description"})
    if tag and tag.get("content"):
        return tag["content"].strip()
    return "No meta description found."


def _count_h1(soup: BeautifulSoup) -> int:
    return len(soup.find_all("h1"))


def _count_missing_alt_images(soup: BeautifulSoup) -> int:
    images = soup.find_all("img")
    missing = 0
    for img in images:
        alt = img.get("alt")
        if alt is None or not alt.strip():
            missing += 1
    return missing


def _approximate_word_count(soup: BeautifulSoup) -> int:
    # Strip elements that don't contribute to readable page content.
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    text = soup.get_text(separator=" ")
    words = [w for w in text.split() if w.strip()]
    return len(words)


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def analyze_url(raw_url: str) -> dict:
    """Fetch and analyze a webpage, returning a JSON-serializable report.

    Raises PageAnalysisError for any handled failure condition; callers
    (the Flask route) are expected to catch this and translate it into
    an appropriate JSON error response.
    """
    url = normalize_and_validate_url(raw_url)

    headers = {"User-Agent": USER_AGENT}

    start = time.perf_counter()
    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True,
        )
    except requests.exceptions.SSLError:
        raise PageAnalysisError(
            "This site's SSL certificate could not be verified.", 495
        )
    except requests.exceptions.Timeout:
        raise PageAnalysisError(
            "The site took too long to respond (timeout).", 504
        )
    except requests.exceptions.ConnectionError:
        raise PageAnalysisError(
            "Could not connect to that site. Check the URL and try again.",
            502,
        )
    except requests.exceptions.TooManyRedirects:
        raise PageAnalysisError("Too many redirects while fetching that URL.", 400)
    except requests.exceptions.RequestException as exc:
        raise PageAnalysisError(f"Network error while fetching the page: {exc}", 502)

    elapsed_ms = round((time.perf_counter() - start) * 1000)

    if response.status_code == 404:
        raise PageAnalysisError("Page not found (404).", 404)
    if response.status_code >= 500:
        raise PageAnalysisError(
            f"The target server returned an error ({response.status_code}).",
            response.status_code,
        )
    if response.status_code >= 400:
        raise PageAnalysisError(
            f"The request failed with status {response.status_code}.",
            response.status_code,
        )

    content_type = response.headers.get("Content-Type", "")
    if "text/html" not in content_type.lower():
        raise PageAnalysisError(
            f"That URL didn't return an HTML page (Content-Type: "
            f"{content_type or 'unknown'}).",
            415,
        )

    soup = BeautifulSoup(response.text, "html.parser")

    report = PageReport(
        status=response.status_code,
        response_time=f"{elapsed_ms} ms",
        title=_extract_title(soup),
        meta_description=_extract_meta_description(soup),
        h1_count=_count_h1(soup),
        missing_alt_images=_count_missing_alt_images(soup),
        word_count=_approximate_word_count(soup),
    )

    return report.to_dict()
