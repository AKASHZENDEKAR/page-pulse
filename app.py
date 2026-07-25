"""
app.py

Flask application entry point for Page Pulse.

Exposes:
    GET  /          -> renders the dashboard UI
    POST /analyze    -> accepts {"url": "..."} and returns a JSON audit report

The route layer is intentionally thin: all analysis logic lives in
parser.py so it can be unit-tested independently of Flask.
"""

from __future__ import annotations

import logging

from flask import Flask, jsonify, render_template, request

from parser import PageAnalysisError, analyze_url

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("page_pulse")

app = Flask(__name__)


@app.route("/")
def index():
    """Render the main dashboard page."""
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    """Analyze a submitted URL and return a JSON report.

    Expects a JSON body: {"url": "https://example.com"}
    Always responds with JSON, even on error, and never raises a
    raw 500 for expected failure modes (bad URL, timeout, non-HTML
    response, etc.) — those are caught and reported cleanly.
    """
    payload = request.get_json(silent=True) or {}
    url = payload.get("url", "")

    try:
        report = analyze_url(url)
        return jsonify(report), 200
    except PageAnalysisError as exc:
        logger.info("Handled analysis error for %r: %s", url, exc.message)
        return jsonify({"error": exc.message}), exc.status_code
    except Exception:  # noqa: BLE001 - last-resort safety net, never crash
        logger.exception("Unexpected error analyzing %r", url)
        return jsonify({"error": "Something went wrong analyzing that page."}), 500


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"error": "Not found."}), 404


@app.errorhandler(500)
def server_error(_error):
    return jsonify({"error": "Internal server error."}), 500


if __name__ == "__main__":
    # debug=True is fine for local development; Render runs this via
    # gunicorn in production (see README "Deployment" section).
    app.run(debug=True, host="0.0.0.0", port=5000)
