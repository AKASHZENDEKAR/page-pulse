/**
 * script.js
 *
 * Frontend logic for Page Pulse:
 *  - submits the URL form to POST /analyze via fetch
 *  - renders the JSON report as "vital" cards
 *  - handles loading / error states
 *  - dark mode toggle, copy-report, and PDF export bonus features
 */

(() => {
  "use strict";

  const form = document.getElementById("analyzeForm");
  const urlInput = document.getElementById("urlInput");
  const analyzeBtn = document.getElementById("analyzeBtn");
  const formError = document.getElementById("formError");

  const resultsSection = document.getElementById("results");
  const resultUrl = document.getElementById("resultUrl");
  const vitalsGrid = document.getElementById("vitalsGrid");

  const errorPanel = document.getElementById("errorPanel");
  const errorMessage = document.getElementById("errorMessage");

  const copyBtn = document.getElementById("copyBtn");
  const exportBtn = document.getElementById("exportBtn");

  const themeToggle = document.getElementById("themeToggle");
  const iconSun = document.getElementById("iconSun");
  const iconMoon = document.getElementById("iconMoon");

  let lastReport = null;
  let lastUrl = "";

  // ------------------------------------------------------------------
  // Theme (dark mode) — persisted only in-memory + localStorage,
  // falls back gracefully if localStorage is unavailable.
  // ------------------------------------------------------------------

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    iconSun.style.display = theme === "dark" ? "none" : "block";
    iconMoon.style.display = theme === "dark" ? "block" : "none";
    try {
      localStorage.setItem("page-pulse-theme", theme);
    } catch (_) {
      /* ignore — storage may be unavailable (private mode, etc.) */
    }
  }

  function initTheme() {
    let saved = null;
    try {
      saved = localStorage.getItem("page-pulse-theme");
    } catch (_) {
      saved = null;
    }
    if (saved) {
      applyTheme(saved);
      return;
    }
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(prefersDark ? "dark" : "light");
  }

  themeToggle.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme");
    applyTheme(current === "dark" ? "light" : "dark");
  });

  initTheme();

  // ------------------------------------------------------------------
  // Helpers
  // ------------------------------------------------------------------

  function setLoading(isLoading) {
    analyzeBtn.disabled = isLoading;
    urlInput.disabled = isLoading;
    analyzeBtn.classList.toggle("is-loading", isLoading);
  }

  function hideAllPanels() {
    resultsSection.hidden = true;
    errorPanel.hidden = true;
  }

  function showFormError(message) {
    formError.textContent = message;
    formError.hidden = false;
  }

  function clearFormError() {
    formError.hidden = true;
    formError.textContent = "";
  }

  function statusPillClass(status) {
    if (status >= 200 && status < 300) return "good";
    if (status >= 300 && status < 400) return "warn";
    return "bad";
  }

  function icon(name) {
    const icons = {
      status: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>',
      clock: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>',
      title: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7V4h16v3M9 20h6M12 4v16"/></svg>',
      description: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 12h16M4 18h10"/></svg>',
      heading: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 4v16M18 4v16M6 12h12"/></svg>',
      image: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/></svg>',
      words: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 12h10M4 18h13"/></svg>',
    };
    return icons[name] || "";
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  // ------------------------------------------------------------------
  // Rendering
  // ------------------------------------------------------------------

  function buildCard({ label, value, sub, iconName, extraClass = "", full = false }) {
    return `
      <div class="vital-card ${full ? "vital-card--full" : ""} ${extraClass}">
        <div class="vital-card__top">
          <span class="vital-card__label">${label}</span>
          <span class="vital-card__icon">${icon(iconName)}</span>
        </div>
        <div class="vital-card__value">${value}</div>
        ${sub ? `<div class="vital-card__sub">${sub}</div>` : ""}
      </div>
    `;
  }

  function renderReport(report, url) {
    lastReport = report;
    lastUrl = url;

    resultUrl.textContent = url;

    const pillClass = statusPillClass(report.status);
    const pillText = pillClass === "good" ? "Healthy" : pillClass === "warn" ? "Redirected" : "Attention";

    const cardsHtml = [
      buildCard({
        label: "HTTP Status",
        value: `<span class="status-pill ${pillClass}">${report.status} · ${pillText}</span>`,
        sub: "Response code returned by the server.",
        iconName: "status",
      }),
      buildCard({
        label: "Response Time",
        value: report.response_time,
        sub: "Time to first byte from request to response.",
        iconName: "clock",
      }),
      buildCard({
        label: "Page Title",
        value: escapeHtml(report.title),
        sub: "Content of the &lt;title&gt; tag.",
        iconName: "title",
        full: true,
      }),
      buildCard({
        label: "Meta Description",
        value: `<span style="font-size:1rem; font-weight:500; font-family: var(--font-body);">${escapeHtml(report.meta_description)}</span>`,
        sub: "Used by search engines and social previews.",
        iconName: "description",
        full: true,
      }),
      buildCard({
        label: "H1 Count",
        value: report.h1_count,
        sub: report.h1_count === 1 ? "Ideal — exactly one main heading." : "Best practice is exactly one H1 per page.",
        iconName: "heading",
      }),
      buildCard({
        label: "Images Missing Alt Text",
        value: report.missing_alt_images,
        sub: report.missing_alt_images === 0 ? "All images are accessible." : "Add alt text for accessibility & SEO.",
        iconName: "image",
      }),
      buildCard({
        label: "Approx. Word Count",
        value: report.word_count.toLocaleString(),
        sub: "Estimated visible text on the page.",
        iconName: "words",
      }),
    ].join("");

    vitalsGrid.innerHTML = cardsHtml;

    // Stagger the card entrance animation.
    [...vitalsGrid.children].forEach((card, i) => {
      card.style.animationDelay = `${i * 45}ms`;
    });

    hideAllPanels();
    resultsSection.hidden = false;
    resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function renderError(message) {
    errorMessage.textContent = message;
    hideAllPanels();
    errorPanel.hidden = false;
    errorPanel.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ------------------------------------------------------------------
  // Form submit
  // ------------------------------------------------------------------

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearFormError();

    const rawUrl = urlInput.value.trim();
    if (!rawUrl) {
      showFormError("Please enter a URL to analyze.");
      return;
    }

    setLoading(true);
    hideAllPanels();

    try {
      const response = await fetch("/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: rawUrl }),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        renderError(data.error || `Request failed with status ${response.status}.`);
        return;
      }

      renderReport(data, rawUrl);
    } catch (err) {
      renderError("Couldn't reach the server. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
  });

  // ------------------------------------------------------------------
  // Bonus: copy report as text
  // ------------------------------------------------------------------

  function reportAsText() {
    if (!lastReport) return "";
    const r = lastReport;
    return [
      `Page Pulse report — ${lastUrl}`,
      `HTTP Status: ${r.status}`,
      `Response Time: ${r.response_time}`,
      `Page Title: ${r.title}`,
      `Meta Description: ${r.meta_description}`,
      `H1 Count: ${r.h1_count}`,
      `Images Missing Alt Text: ${r.missing_alt_images}`,
      `Approximate Word Count: ${r.word_count}`,
    ].join("\n");
  }

  copyBtn.addEventListener("click", async () => {
    const text = reportAsText();
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      const original = copyBtn.innerHTML;
      copyBtn.classList.add("is-confirmed");
      copyBtn.textContent = "Copied!";
      setTimeout(() => {
        copyBtn.classList.remove("is-confirmed");
        copyBtn.innerHTML = original;
      }, 1600);
    } catch (_) {
      showFormError("Couldn't copy to clipboard — your browser may be blocking it.");
    }
  });

  // ------------------------------------------------------------------
  // Bonus: export report as PDF (print-to-PDF, no external dependency)
  // ------------------------------------------------------------------

  exportBtn.addEventListener("click", () => {
    if (!lastReport) return;
    const r = lastReport;
    const win = window.open("", "_blank");
    if (!win) {
      showFormError("Please allow pop-ups to export the PDF.");
      return;
    }
    win.document.write(`
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="UTF-8">
        <title>Page Pulse Report — ${escapeHtml(lastUrl)}</title>
        <style>
          body { font-family: 'Inter', Arial, sans-serif; padding: 40px; color: #0f172a; }
          h1 { font-size: 20px; margin-bottom: 4px; }
          .url { color: #1d4ed8; margin-bottom: 24px; word-break: break-all; }
          table { width: 100%; border-collapse: collapse; }
          td { padding: 10px 0; border-bottom: 1px solid #e2e8f0; vertical-align: top; }
          td:first-child { width: 220px; color: #52627a; font-weight: 600; }
          footer { margin-top: 32px; font-size: 12px; color: #8394ab; }
        </style>
      </head>
      <body>
        <h1>Page Pulse — Website Vitals Report</h1>
        <div class="url">${escapeHtml(lastUrl)}</div>
        <table>
          <tr><td>HTTP Status</td><td>${r.status}</td></tr>
          <tr><td>Response Time</td><td>${r.response_time}</td></tr>
          <tr><td>Page Title</td><td>${escapeHtml(r.title)}</td></tr>
          <tr><td>Meta Description</td><td>${escapeHtml(r.meta_description)}</td></tr>
          <tr><td>H1 Count</td><td>${r.h1_count}</td></tr>
          <tr><td>Images Missing Alt Text</td><td>${r.missing_alt_images}</td></tr>
          <tr><td>Approximate Word Count</td><td>${r.word_count}</td></tr>
        </table>
        <footer>Generated by Page Pulse · Built for Digital Heroes Training Task</footer>
      </body>
      </html>
    `);
    win.document.close();
    win.focus();
    setTimeout(() => win.print(), 300);
  });
})();
