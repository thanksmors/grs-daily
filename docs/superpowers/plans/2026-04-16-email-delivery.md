# Email Delivery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `send-briefing.py` script that emails the day's briefing PDF via Gmail SMTP, triggered by a new `--send-email` flag in `build.sh`.

**Architecture:** A standalone Python script reads `recipients.txt` and Gmail credentials from `.env`, builds a MIME multipart email with the PDF attached as `YYYY-MM-DD.pdf`, and sends via `smtp.gmail.com:587` (STARTTLS). `build.sh` gains a `--send-email` flag that calls the script after the Typst render step. No new pip dependencies — stdlib `smtplib` + `email.mime` only.

**Tech Stack:** Python 3.12 stdlib (`smtplib`, `email.mime.*`), `python-dotenv` (already installed), `pytest` (already installed).

---

### Task 1: Recipients file and gitignore

**Files:**
- Create: `recipients.txt`
- Modify: `.gitignore`

- [ ] **Step 1: Create `recipients.txt`**

```
grsingson@oakdriveventures.com
vcsiao@oakdriveventures.com
cgmago@oakdriveventures.com
rmmorales@oakdriveventures.com
```

Save at project root: `/home/claude-team/mors/grs-daily/recipients.txt`

- [ ] **Step 2: Add `recipients.txt` to `.gitignore`**

Open `.gitignore` and add this line (after the existing entries):

```
recipients.txt
```

- [ ] **Step 3: Commit**

```bash
cd /home/claude-team/mors/grs-daily
git add .gitignore recipients.txt
git commit -m "chore: add recipients list (gitignored)"
```

---

### Task 2: Tests for send-briefing core logic

**Files:**
- Create: `tests/test_send_briefing.py`

The tests cover `read_recipients` and `build_message`. SMTP sending is tested with a mock.

- [ ] **Step 1: Write the test file**

```python
"""Tests for send-briefing.py — email composition and recipient loading."""
import importlib.util
import sys
import tempfile
from email import message_from_bytes
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "send_briefing", ROOT / "send-briefing.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["send_briefing"] = mod
    spec.loader.exec_module(mod)
    return mod


# ── read_recipients ────────────────────────────────────────────────────────────

def test_read_recipients_returns_addresses(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("a@example.com\nb@example.com\n")
    sb = _load()
    assert sb.read_recipients(f) == ["a@example.com", "b@example.com"]


def test_read_recipients_skips_blank_lines(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("a@example.com\n\nb@example.com\n")
    sb = _load()
    assert sb.read_recipients(f) == ["a@example.com", "b@example.com"]


def test_read_recipients_skips_comments(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("# team\na@example.com\n# note\nb@example.com\n")
    sb = _load()
    assert sb.read_recipients(f) == ["a@example.com", "b@example.com"]


def test_read_recipients_raises_if_empty(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("# just a comment\n\n")
    sb = _load()
    try:
        sb.read_recipients(f)
        assert False, "Expected SystemExit"
    except SystemExit as e:
        assert e.code != 0


def test_read_recipients_raises_if_missing(tmp_path):
    sb = _load()
    try:
        sb.read_recipients(tmp_path / "nonexistent.txt")
        assert False, "Expected SystemExit"
    except SystemExit as e:
        assert e.code != 0


# ── build_message ──────────────────────────────────────────────────────────────

def test_build_message_subject(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    sb = _load()
    msg = sb.build_message(
        date="2026-04-16",
        from_addr="bot@gmail.com",
        recipients=["a@example.com"],
        pdf_path=pdf,
    )
    assert msg["Subject"] == "Morning Intelligence Briefing \u2014 April 16, 2026"


def test_build_message_from_header(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    sb = _load()
    msg = sb.build_message(
        date="2026-04-16",
        from_addr="bot@gmail.com",
        recipients=["a@example.com"],
        pdf_path=pdf,
    )
    assert "ODVI-bot" in msg["From"]
    assert "bot@gmail.com" in msg["From"]


def test_build_message_attachment_filename(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    sb = _load()
    msg = sb.build_message(
        date="2026-04-16",
        from_addr="bot@gmail.com",
        recipients=["a@example.com"],
        pdf_path=pdf,
    )
    # Walk MIME parts to find attachment
    attachment = None
    for part in msg.walk():
        if part.get_content_type() == "application/pdf":
            attachment = part
            break
    assert attachment is not None
    assert attachment.get_filename() == "2026-04-16.pdf"


def test_build_message_body_contains_date(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    sb = _load()
    msg = sb.build_message(
        date="2026-04-16",
        from_addr="bot@gmail.com",
        recipients=["a@example.com"],
        pdf_path=pdf,
    )
    body = None
    for part in msg.walk():
        if part.get_content_type() == "text/plain":
            body = part.get_payload(decode=True).decode()
            break
    assert "April 16, 2026" in body
    assert "ODVI-bot" in body


# ── send_briefing (mocked SMTP) ────────────────────────────────────────────────

def test_send_briefing_calls_smtp(tmp_path):
    pdf = tmp_path / "briefing.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    recipients_file = tmp_path / "r.txt"
    recipients_file.write_text("a@example.com\n")
    sb = _load()

    mock_smtp_instance = MagicMock()
    mock_smtp_class = MagicMock(return_value=mock_smtp_instance)
    mock_smtp_instance.__enter__ = MagicMock(return_value=mock_smtp_instance)
    mock_smtp_instance.__exit__ = MagicMock(return_value=False)

    with patch("smtplib.SMTP", mock_smtp_class):
        sb.send_briefing(
            date="2026-04-16",
            pdf_path=pdf,
            from_addr="bot@gmail.com",
            app_password="testpassword",
            recipients=["a@example.com"],
        )

    mock_smtp_class.assert_called_once_with("smtp.gmail.com", 587)
    mock_smtp_instance.starttls.assert_called_once()
    mock_smtp_instance.login.assert_called_once_with("bot@gmail.com", "testpassword")
    mock_smtp_instance.send_message.assert_called_once()
```

Save to `tests/test_send_briefing.py`.

- [ ] **Step 2: Run tests — they should fail with ModuleNotFoundError or ImportError**

```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/pytest tests/test_send_briefing.py -v 2>&1 | head -20
```

Expected: FAILED — `send-briefing.py` does not exist yet.

---

### Task 3: Implement send-briefing.py

**Files:**
- Create: `send-briefing.py`

- [ ] **Step 1: Create `send-briefing.py`**

```python
#!/usr/bin/env python3
"""Send the daily briefing PDF via Gmail SMTP.

Usage:
    python send-briefing.py --date YYYY-MM-DD --pdf PATH/TO/briefing.pdf
"""
import argparse
import smtplib
import sys
from datetime import date as _date
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECIPIENTS_FILE = ROOT / "recipients.txt"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


def read_recipients(path: Path) -> list[str]:
    """Read email addresses from a file; skip blanks and # comments."""
    if not path.exists():
        print(f"ERROR: recipients file not found: {path}", file=sys.stderr)
        sys.exit(1)
    addrs = [
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not addrs:
        print(f"ERROR: no recipients found in {path}", file=sys.stderr)
        sys.exit(1)
    return addrs


def _format_long_date(iso: str) -> str:
    """'2026-04-16' → 'April 16, 2026'"""
    d = _date.fromisoformat(iso)
    return d.strftime("%B %-d, %Y")


def build_message(
    date: str,
    from_addr: str,
    recipients: list[str],
    pdf_path: Path,
) -> MIMEMultipart:
    """Build the MIME multipart email with PDF attachment."""
    long_date = _format_long_date(date)

    msg = MIMEMultipart()
    msg["From"] = f"ODVI-bot <{from_addr}>"
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = f"Morning Intelligence Briefing \u2014 {long_date}"

    body = (
        f"Good morning,\n\n"
        f"Attached is your Morning Intelligence Briefing for {long_date}.\n\n"
        f"\u2014 ODVI-bot"
    )
    msg.attach(MIMEText(body, "plain"))

    pdf_bytes = pdf_path.read_bytes()
    attachment = MIMEApplication(pdf_bytes, _subtype="pdf")
    attachment.add_header(
        "Content-Disposition", "attachment", filename=f"{date}.pdf"
    )
    msg.attach(attachment)

    return msg


def send_briefing(
    date: str,
    pdf_path: Path,
    from_addr: str,
    app_password: str,
    recipients: list[str],
) -> None:
    """Send the briefing email via Gmail SMTP (STARTTLS)."""
    msg = build_message(date, from_addr, recipients, pdf_path)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.starttls()
        smtp.login(from_addr, app_password)
        smtp.send_message(msg)
    print(f"[send-briefing] sent to {len(recipients)} recipient(s)")


def main() -> int:
    from dotenv import load_dotenv
    import os

    load_dotenv(ROOT / ".env")

    p = argparse.ArgumentParser(description="Send briefing PDF via Gmail")
    p.add_argument("--date", required=True, help="YYYY-MM-DD")
    p.add_argument("--pdf", required=True, type=Path, help="Path to briefing.pdf")
    p.add_argument(
        "--recipients",
        type=Path,
        default=RECIPIENTS_FILE,
        help="Path to recipients file (default: recipients.txt)",
    )
    args = p.parse_args()

    from_addr = os.environ.get("GMAIL_ADDRESS", "").strip()
    app_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

    if not from_addr:
        print("ERROR: GMAIL_ADDRESS not set in .env", file=sys.stderr)
        return 1
    if not app_password:
        print("ERROR: GMAIL_APP_PASSWORD not set in .env", file=sys.stderr)
        return 1
    if not args.pdf.exists():
        print(f"ERROR: PDF not found: {args.pdf}", file=sys.stderr)
        return 1

    recipients = read_recipients(args.recipients)
    send_briefing(
        date=args.date,
        pdf_path=args.pdf,
        from_addr=from_addr,
        app_password=app_password,
        recipients=recipients,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Run the tests — they should pass**

```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/pytest tests/test_send_briefing.py -v
```

Expected output:
```
tests/test_send_briefing.py::test_read_recipients_returns_addresses PASSED
tests/test_send_briefing.py::test_read_recipients_skips_blank_lines PASSED
tests/test_send_briefing.py::test_read_recipients_skips_comments PASSED
tests/test_send_briefing.py::test_read_recipients_raises_if_empty PASSED
tests/test_send_briefing.py::test_read_recipients_raises_if_missing PASSED
tests/test_send_briefing.py::test_build_message_subject PASSED
tests/test_send_briefing.py::test_build_message_from_header PASSED
tests/test_send_briefing.py::test_build_message_attachment_filename PASSED
tests/test_send_briefing.py::test_build_message_body_contains_date PASSED
tests/test_send_briefing.py::test_send_briefing_calls_smtp PASSED
10 passed
```

- [ ] **Step 3: Commit**

```bash
cd /home/claude-team/mors/grs-daily
git add send-briefing.py tests/test_send_briefing.py
git commit -m "feat: add send-briefing.py with Gmail SMTP delivery"
```

---

### Task 4: Wire --send-email flag into build.sh

**Files:**
- Modify: `build.sh`

- [ ] **Step 1: Add the flag and call**

Replace the top of `build.sh` flag-parsing section and the bottom render section. The full new `build.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Use venv python if available (so httpx/dotenv/jsonschema/google-genai are importable).
if [[ -x "./venv/bin/python3" ]]; then
  PY="./venv/bin/python3"
else
  PY="python3"
fi

NO_FETCH=0
FORCE_FETCH=0
NO_REWRITE=0
SEND_EMAIL=0
DATE_OVERRIDE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-fetch) NO_FETCH=1; shift ;;
    --force-fetch) FORCE_FETCH=1; shift ;;
    --no-rewrite) NO_REWRITE=1; shift ;;
    --send-email) SEND_EMAIL=1; shift ;;
    --date) DATE_OVERRIDE="$2"; shift 2 ;;
    -h|--help)
      cat <<EOF
Usage: $0 [--no-fetch] [--force-fetch] [--no-rewrite] [--send-email] [--date YYYY-MM-DD]

  (default)       Fetch today from Perplexity (if raw/ not complete), filter, rewrite, render.
  --no-fetch      Skip the API call. Re-render today from cached raw/.
  --force-fetch   Overwrite today's raw/ before filter/rewrite/render.
  --no-rewrite    Skip Gemini rewrite; staged/ uses original summaries.
  --send-email    Send the rendered briefing PDF to recipients.txt via Gmail.
  --date DATE     Re-run a past day from its cached raw/. Implies --no-fetch.
EOF
      exit 0 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [[ -n "$DATE_OVERRIDE" ]]; then
  NO_FETCH=1
  TODAY="$DATE_OVERRIDE"
else
  TODAY=$(TZ=Asia/Manila date +%F)
fi

MONTH="${TODAY:0:7}"
DAY_DIR="briefings/${MONTH}/${TODAY}"

# Ensure fonts are downloaded (no-op if already present)
if [ ! -d fonts ] || [ -z "$(ls -A fonts 2>/dev/null | grep -v .gitkeep)" ]; then
  ./scripts/fetch-fonts.sh
fi

# Fetch step
if [[ "$NO_FETCH" -eq 1 ]]; then
  if [[ ! -d "${DAY_DIR}/raw" ]] || [[ -z "$(ls -A "${DAY_DIR}/raw" 2>/dev/null)" ]]; then
    echo "ERROR: --no-fetch but ${DAY_DIR}/raw is empty. Run without --no-fetch first." >&2
    exit 3
  fi
  echo "[build] skipping fetch (--no-fetch)"
else
  FETCH_ARGS=(--date "$TODAY")
  if [[ "$FORCE_FETCH" -eq 1 ]]; then FETCH_ARGS+=(--force-fetch); fi
  "$PY" fetch-briefings.py "${FETCH_ARGS[@]}"
fi

# Filter step — always runs (idempotent; overwrites filtered/)
"$PY" filter-briefings.py --date "$TODAY"

# Parse + (optional) rewrite — always runs
PARSE_ARGS=(--date "$TODAY")
if [[ "$NO_REWRITE" -eq 1 ]]; then PARSE_ARGS+=(--no-rewrite); fi
"$PY" parse-briefing.py "${PARSE_ARGS[@]}"

# Typst reads `assets/` by convention; symlink to today's staged dir.
rm -f assets
ln -s "${DAY_DIR}/staged" assets

# Render main PDF
typst compile typst-template.typ "${DAY_DIR}/briefing.pdf" --font-path fonts
PAGES=$(pdfinfo "${DAY_DIR}/briefing.pdf" 2>/dev/null | awk '/^Pages:/{print $2}')
echo "Done: ${DAY_DIR}/briefing.pdf (${PAGES:-?} pages)"

# Render spillover PDF (only if overflow)
if typst compile typst-spillover.typ "${DAY_DIR}/briefing-spillover.pdf" --font-path fonts 2>/dev/null; then
  SPILL_PAGES=$(pdfinfo "${DAY_DIR}/briefing-spillover.pdf" 2>/dev/null | awk '/^Pages:/{print $2}')
  echo "Done: ${DAY_DIR}/briefing-spillover.pdf (${SPILL_PAGES:-?} pages)"
else
  rm -f "${DAY_DIR}/briefing-spillover.pdf"
  echo "No spillover today (all items fit)"
fi

# Email step (opt-in)
if [[ "$SEND_EMAIL" -eq 1 ]]; then
  "$PY" send-briefing.py --date "$TODAY" --pdf "${DAY_DIR}/briefing.pdf"
fi
```

- [ ] **Step 2: Verify the flag appears in help output**

```bash
cd /home/claude-team/mors/grs-daily
./build.sh --help | grep send-email
```

Expected: `  --send-email    Send the rendered briefing PDF to recipients.txt via Gmail.`

- [ ] **Step 3: Run existing tests to make sure nothing broke**

```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/pytest tests/ -v --ignore=tests/test_fetch_briefings.py --ignore=tests/test_youtube.py -q
```

Expected: all tests pass (the fetch/youtube tests require network; skip them).

- [ ] **Step 4: Commit**

```bash
cd /home/claude-team/mors/grs-daily
git add build.sh
git commit -m "feat(build): add --send-email flag to trigger Gmail delivery"
```

---

### Task 5: Strip "Philippine " prefix from p2 category display names

**Files:**
- Modify: `parse-briefing.py`
- Test: `tests/test_parse_briefing.py`

The p2 prompt uses `"Philippine Economy"`, `"Philippine Policy & Politics"`, etc. so Perplexity targets the right content. Rendering these inside a section already titled *"Philippine Core Operations & Finance"* is redundant. Strip the prefix at stage time so subcards render as `ECONOMY`, `POLICY & POLITICS`, etc.

- [ ] **Step 1: Write the failing test**

Open `tests/test_parse_briefing.py` and add at the bottom:

```python
def test_strip_category_prefix_removes_prefix():
    pb = _load_parser()
    items = [
        {"category": "Philippine Economy", "summary": "a"},
        {"category": "Philippine Policy & Politics", "summary": "b"},
        {"category": "Advertising", "summary": "c"},
    ]
    result = pb._strip_category_prefix(items, "Philippine ")
    assert result[0]["category"] == "Economy"
    assert result[1]["category"] == "Policy & Politics"
    assert result[2]["category"] == "Advertising"  # unchanged — no prefix


def test_strip_category_prefix_does_not_mutate_input():
    pb = _load_parser()
    items = [{"category": "Philippine Economy", "summary": "a"}]
    pb._strip_category_prefix(items, "Philippine ")
    assert items[0]["category"] == "Philippine Economy"
```

- [ ] **Step 2: Run — verify fails**

```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/pytest tests/test_parse_briefing.py::test_strip_category_prefix_removes_prefix -v
```

Expected: FAILED — `AttributeError: module 'parse_briefing' has no attribute '_strip_category_prefix'`

- [ ] **Step 3: Add `_strip_category_prefix` to `parse-briefing.py`**

Add this function after `_apply_per_category_cap` (around line 98):

```python
def _strip_category_prefix(items: list[dict], prefix: str) -> list[dict]:
    """Return copies of items with `prefix` stripped from the start of category."""
    return [
        {**it, "category": it["category"].removeprefix(prefix)}
        if "category" in it else dict(it)
        for it in items
    ]
```

Then in `run_pipeline()`, after `p2 = load_news_section(inputs["p2"])` (around line 173), add:

```python
    p2["news_items"] = _strip_category_prefix(p2["news_items"], "Philippine ")
```

The full updated block in `run_pipeline()` looks like:

```python
    p1 = load_news_section(inputs["p1"])
    p2 = load_news_section(inputs["p2"])
    p2["news_items"] = _strip_category_prefix(p2["news_items"], "Philippine ")
    p3 = load_news_section(inputs["p3"])
    p4 = load_events_section(inputs["p4"], brief_date=brief_date)
```

- [ ] **Step 4: Run — verify passes**

```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/pytest tests/test_parse_briefing.py -v -q
```

Expected: all tests pass including the two new ones.

- [ ] **Step 5: Run full test suite**

```bash
cd /home/claude-team/mors/grs-daily
./venv/bin/pytest tests/ --ignore=tests/test_fetch_briefings.py --ignore=tests/test_youtube.py -q
```

Expected: all tests pass.

- [ ] **Step 6: Commit**

```bash
cd /home/claude-team/mors/grs-daily
git add parse-briefing.py tests/test_parse_briefing.py
git commit -m "feat(parse): strip Philippine prefix from p2 category display names"
```
