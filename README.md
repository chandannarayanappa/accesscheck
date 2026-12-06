# AccessCheck

**Offline HTML accessibility triage for public-interest websites.** A lightweight source scanner that flags common barriers and produces line-specific remediation reports. Designed as an early developer/CI check for small nonprofits and public-service teams, not a compliance certification or substitute for users with disabilities.

## Quick start (Python 3.11+)

```sh
python app.py
```

Open http://127.0.0.1:8766 in your browser. Paste HTML source or inspect the bundled synthetic example. The input is parsed, never executed, and stays on the local machine. Results distinguish potential errors and manual-review flags.

CLI and CI mode:

```sh
python accesscheck.py example.html
python accesscheck.py example.html --fail-on-errors
python -m unittest discover -s tests -v
```

The example intentionally has five potential errors and one review flag. The optional CI mode returns 1 if errors are found, 0 otherwise, and 2 for an invalid input or file error. The sample intentionally fails the errors gate.

## Rules

| Rule | What it flags |
| --- | --- |
| document-lang / document-title | Missing document language or title |
| image-alt | Missing image alt attribute (empty alt is permitted for decorative images; meaning needs review) |
| form-label | Controls without recognized labels or accessible names |
| control-name / image-input-name | Unnamed interactive elements |
| broken-labelledby | References to missing IDs |
| duplicate-id | Repeated element identifiers |
| iframe-title | Missing iframe name |
| heading-order | Possible skipped heading levels (manual review) |
| video-captions | Video without an explicit captions track (manual review) |

## Architecture

```mermaid
flowchart LR
  H[Local HTML source] --> P[HTMLParser tree]
  P --> I[ID and label index]
  I --> R[Rule evaluation]
  R --> J[Deterministic JSON report]
  J --> B[Browser report / CLI / CI]
```

The parser builds a lightweight tree with source line numbers, then indexes IDs and explicit form labels. Rules use that index and approximate accessible-name logic for common elements. The scanner recognizes hidden attributes and aria-hidden ancestors; HTML text is escaped in browser output. It does not render or execute input. Input limits (200,000 characters, 10,000 elements, 120 levels of nesting) constrain resource usage.

## Verification

Tests include clean and intentionally inaccessible fixtures, decorative images, wrapping labels, ARIA references, duplicate IDs, hidden elements, headings, media, line numbers, invalid input sizes and nesting. HTTP integration tests run the actual local server, exercise GET/POST, invalid routes/content and output escaping. CI is configured for Python 3.11–3.13; local tests ran using Python 3.13.5. Hosted CI has not yet executed.

## Scope and limitations

- HTMLParser is not a full HTML5 browser parser; malformed markup and implicit closing tags may differ from browser behavior.
- The accessible-name algorithm is intentionally approximate. ARIA role semantics, CSS hiding, generated content, dynamic DOM, iframe contents, shadow DOM and advanced labels are not fully modeled.
- No contrast, zoom/reflow, keyboard/focus, screen-reader behavior or complete WCAG evaluation. False positives and false negatives are possible. A zero finding count does not imply an accessible website.
- The local server binds only to 127.0.0.1. No crawling, external requests, analytics, data persistence, or personal data collection. Do not expose it as a public multi-tenant server without a separate security review.
- To measure actual social impact, evaluate remediation completion and accessibility task success with users with disabilities. There is no measured adoption or accessibility improvement yet.

Potential next milestone: integrate a rendered-browser accessibility engine, test with assistive technologies, and partner with a nonprofit to validate the workflow.

## Deploy locally

Extract the tested-source workflow artifact and run `python app.py` inside its `app` directory using Python 3.11 or later. Connect using the loopback URL printed at startup. The server is designed for local use.
