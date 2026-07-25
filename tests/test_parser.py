"""
tests/test_parser.py

Unit tests for parser.py's analyze_url() and its helpers.

All HTTP calls are mocked with unittest.mock — tests never hit the
real network, so they're fast and deterministic in CI.
"""

import sys
import os
from unittest.mock import patch, MagicMock

import pytest
import requests

# Allow `import parser` when running pytest from the project root.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parser import analyze_url, normalize_and_validate_url, PageAnalysisError


SAMPLE_HTML = """
<html>
  <head>
    <title>  Example Domain  </title>
    <meta name="description" content="This domain is for illustrative examples.">
  </head>
  <body>
    <h1>Welcome</h1>
    <img src="a.png" alt="a decorative image">
    <img src="b.png">
    <img src="c.png" alt="">
    <p>Lorem ipsum dolor sit amet consectetur adipiscing elit.</p>
  </body>
</html>
"""


def _mock_response(status_code=200, text=SAMPLE_HTML, content_type="text/html; charset=utf-8"):
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.text = text
    mock_resp.headers = {"Content-Type": content_type}
    return mock_resp


# --------------------------------------------------------------------------
# URL validation
# --------------------------------------------------------------------------

def test_normalize_adds_https_scheme():
    assert normalize_and_validate_url("example.com") == "https://example.com"


def test_normalize_keeps_existing_scheme():
    assert normalize_and_validate_url("http://example.com") == "http://example.com"


def test_normalize_rejects_empty_url():
    with pytest.raises(PageAnalysisError):
        normalize_and_validate_url("   ")


def test_normalize_rejects_garbage_url():
    with pytest.raises(PageAnalysisError):
        normalize_and_validate_url("not a url")


# --------------------------------------------------------------------------
# Normal webpage
# --------------------------------------------------------------------------

@patch("parser.requests.get")
def test_analyze_normal_webpage(mock_get):
    mock_get.return_value = _mock_response()

    report = analyze_url("example.com")

    assert report["status"] == 200
    assert report["title"] == "Example Domain"
    assert "illustrative" in report["meta_description"]
    assert report["h1_count"] == 1
    assert report["missing_alt_images"] == 2  # one missing, one empty alt=""
    assert report["word_count"] > 0
    assert report["response_time"].endswith("ms")


# --------------------------------------------------------------------------
# Invalid URL
# --------------------------------------------------------------------------

def test_analyze_invalid_url_raises():
    with pytest.raises(PageAnalysisError) as exc_info:
        analyze_url("://not-a-valid-url")
    assert exc_info.value.status_code == 400


def test_analyze_blank_url_raises():
    with pytest.raises(PageAnalysisError):
        analyze_url("")


# --------------------------------------------------------------------------
# Timeout
# --------------------------------------------------------------------------

@patch("parser.requests.get")
def test_analyze_timeout(mock_get):
    mock_get.side_effect = requests.exceptions.Timeout()

    with pytest.raises(PageAnalysisError) as exc_info:
        analyze_url("example.com")

    assert exc_info.value.status_code == 504
    assert "too long" in exc_info.value.message.lower()


# --------------------------------------------------------------------------
# Non-HTML response
# --------------------------------------------------------------------------

@patch("parser.requests.get")
def test_analyze_non_html_response(mock_get):
    mock_get.return_value = _mock_response(
        text="{}", content_type="application/json"
    )

    with pytest.raises(PageAnalysisError) as exc_info:
        analyze_url("example.com/api")

    assert exc_info.value.status_code == 415


# --------------------------------------------------------------------------
# 404 / 500
# --------------------------------------------------------------------------

@patch("parser.requests.get")
def test_analyze_404(mock_get):
    mock_get.return_value = _mock_response(status_code=404, text="Not Found")

    with pytest.raises(PageAnalysisError) as exc_info:
        analyze_url("example.com/missing")

    assert exc_info.value.status_code == 404


@patch("parser.requests.get")
def test_analyze_server_error(mock_get):
    mock_get.return_value = _mock_response(status_code=503, text="Down")

    with pytest.raises(PageAnalysisError) as exc_info:
        analyze_url("example.com")

    assert exc_info.value.status_code == 503


# --------------------------------------------------------------------------
# Connection / SSL errors
# --------------------------------------------------------------------------

@patch("parser.requests.get")
def test_analyze_connection_error(mock_get):
    mock_get.side_effect = requests.exceptions.ConnectionError()

    with pytest.raises(PageAnalysisError) as exc_info:
        analyze_url("example.com")

    assert exc_info.value.status_code == 502


@patch("parser.requests.get")
def test_analyze_ssl_error(mock_get):
    mock_get.side_effect = requests.exceptions.SSLError()

    with pytest.raises(PageAnalysisError) as exc_info:
        analyze_url("example.com")

    assert exc_info.value.status_code == 495
