# Page Pulse

**Page Pulse** is a lightweight website audit tool. Give it a URL and it
fetches the page, reads its vitals, and returns a clean report: HTTP
status, response time, title, meta description, heading structure,
image accessibility, and an approximate word count.

Built as an SDE internship assignment for **Digital Heroes**.

---

## Table of Contents

- [Project Description](#project-description)
- [Tech Stack](#tech-stack)
- [Folder Structure](#folder-structure)
- [Installation](#installation)
- [How to Run](#how-to-run)
- [API Endpoint](#api-endpoint)
- [Testing](#testing)
- [Deployment (Render)](#deployment-render)
- [Future Improvements](#future-improvements)

---

## Project Description

Page Pulse is a small full-stack Flask application with two parts:

1. **Backend** (`app.py` + `parser.py`) — fetches a target webpage with
   `requests`, parses it with `BeautifulSoup4`, and returns a JSON
   "vitals" report. Every failure mode (bad URL, timeout, 404/500,
   SSL error, non-HTML response, network failure) is caught and
   returned as a clean JSON error instead of crashing.
2. **Frontend** (`templates/index.html`, `static/style.css`,
   `static/script.js`) — a single-page dashboard where a user pastes a
   URL, hits **Check Pulse**, and sees the report rendered as cards,
   with a loading state, dark mode, copy-to-clipboard, and PDF export.

## Tech Stack

| Layer      | Tools                                      |
|------------|---------------------------------------------|
| Backend    | Python 3.12, Flask, Requests, BeautifulSoup4 |
| Frontend   | HTML5, CSS3, Vanilla JavaScript              |
| Testing    | Pytest, pytest-mock                          |
| Deployment | Render (via Gunicorn)                        |
| VCS        | Git / GitHub                                 |

## Folder Structure

```
page-pulse/
├── app.py                 # Flask routes (/ and /analyze)
├── parser.py               # Fetch + parse logic, fully unit-testable
├── requirements.txt
├── README.md
├── templates/
│   └── index.html          # Dashboard UI
├── static/
│   ├── style.css            # Blue + white "vitals monitor" theme
│   └── script.js             # Fetch API, rendering, dark mode, export
└── tests/
    └── test_parser.py        # Pytest suite (mocked HTTP)
```

## Installation

Requires Python 3.10+ (developed on 3.12).

```bash
git clone https://github.com/AKASHZENDEKAR/page-pulse.git
cd page-pulse

python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

## How to Run

```bash
python3 app.py
```

The app starts on **http://localhost:5000**. Open it in a browser,
enter a URL (e.g. `example.com`), and click **Check Pulse**.

For a production-style run locally:

```bash
gunicorn app:app
```

## API Endpoint

### `POST /analyze`

**Request body**

```json
{ "url": "https://example.com" }
```

**Success response — `200 OK`**

```json
{
  "status": 200,
  "response_time": "145 ms",
  "title": "Example Domain",
  "meta_description": "Example website",
  "h1_count": 1,
  "missing_alt_images": 3,
  "word_count": 540
}
```

**Error response** — any handled failure (invalid URL, timeout, 404,
SSL error, non-HTML content, network failure) returns JSON with an
appropriate status code:

```json
{ "error": "The site took too long to respond (timeout)." }
```

| Failure mode          | Status code |
|------------------------|:-----------:|
| Invalid / missing URL  | 400         |
| Target page not found  | 404         |
| Non-HTML response      | 415         |
| Unverifiable SSL cert  | 495         |
| Connection failure     | 502         |
| Target server error    | 500–599     |
| Timeout                | 504         |

### `GET /`

Renders the dashboard HTML page.

## Testing

```bash
pytest tests/ -v
```

The suite covers:

- A normal webpage (title, meta description, headings, alt-text, word count)
- Invalid/blank URLs
- Request timeouts
- Non-HTML responses (e.g. a JSON API endpoint)
- 404 and 5xx responses
- Connection and SSL errors

All HTTP calls are mocked, so tests run fully offline and deterministically.

## Deployment (Render)

1. Push this repo to GitHub.
2. On [Render](https://render.com), create a **New Web Service** and
   connect the repository.
3. Configure:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
   - **Environment:** Python 3
4. Deploy. Render will build the service and expose a public URL.

No environment variables or database are required — Page Pulse is
stateless.

## Future Improvements

- Cache recent reports (Redis) to avoid re-fetching the same URL repeatedly
- Add a Lighthouse-style performance/SEO score summary
- Historical trend tracking for a URL checked over time
- Batch mode: analyze a list of URLs from a CSV
- Rate limiting on `/analyze` to prevent abuse

---

Built for **Digital Heroes Training Task** — [digitalheroesco.com](https://digitalheroesco.com)
