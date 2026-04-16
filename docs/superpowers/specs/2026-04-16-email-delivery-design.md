# Email Delivery — Design Spec

## Goal

After `build.sh` renders the briefing PDF, optionally send it to a fixed recipient list via Gmail SMTP. Sending is opt-in: the default run does not send.

## Trigger

```bash
./build.sh --send-email        # build + send
./build.sh                     # build only (default, no change to existing behaviour)
```

`send-briefing.py` can also be called standalone:

```bash
"$PY" send-briefing.py --date 2026-04-16 --pdf briefings/2026-04/2026-04-16/briefing.pdf
```

---

## New Files

### `recipients.txt`
One email address per line. Blank lines and lines starting with `#` are ignored. Gitignored.

```
grsingson@oakdriveventures.com
vcsiao@oakdriveventures.com
cgmago@oakdriveventures.com
rmmorales@oakdriveventures.com
```

### `send-briefing.py`
Standalone script. No new pip dependencies — stdlib `smtplib` + `email.mime` only.

**Arguments:**
- `--date YYYY-MM-DD` — used in subject line and attachment filename (required)
- `--pdf PATH` — path to the briefing PDF to attach (required)
- `--recipients FILE` — path to recipients file (default: `recipients.txt`)

**Behaviour:**
1. Read and validate `GMAIL_ADDRESS` and `GMAIL_APP_PASSWORD` from `.env` (via `python-dotenv`, already a dependency).
2. Read recipients from `recipients.txt`; skip blanks and comments.
3. Build MIME multipart message:
   - **From:** `ODVI-bot <GMAIL_ADDRESS>`
   - **To:** all recipients (single send, all in To header)
   - **Subject:** `Morning Intelligence Briefing — April 16, 2026` (long date format, dynamic)
   - **Body (plain text):**
     ```
     Good morning,

     Attached is your Morning Intelligence Briefing for April 16, 2026.

     — ODVI-bot
     ```
   - **Attachment:** `briefing.pdf` read from disk, sent as `application/pdf`, filename set to `2026-04-16.pdf`
4. Connect to `smtp.gmail.com:587`, STARTTLS, login, send, quit.
5. Print `[send-briefing] sent to N recipients` on success.
6. On any error (missing credentials, SMTP failure, PDF not found): print a clear message to stderr and exit non-zero. `build.sh` halts due to `set -euo pipefail`.

---

## Changes to Existing Files

### `build.sh`
- Add `--send-email` flag (default off).
- After the Typst render block, add:
  ```bash
  if [[ "$SEND_EMAIL" -eq 1 ]]; then
    "$PY" send-briefing.py --date "$TODAY" --pdf "${DAY_DIR}/briefing.pdf"
  fi
  ```
- Update `--help` text.

### `.env.example`
Add two new entries:
```
# Gmail SMTP — generate an App Password at myaccount.google.com/apppasswords
GMAIL_ADDRESS=you@gmail.com
GMAIL_APP_PASSWORD=xxxx-xxxx-xxxx-xxxx
```

### `.gitignore`
Add `recipients.txt`.

---

## Error Handling

| Condition | Behaviour |
|---|---|
| `GMAIL_ADDRESS` or `GMAIL_APP_PASSWORD` not set | Exit 1, clear message |
| `recipients.txt` missing or empty | Exit 1, clear message |
| PDF file not found at `--pdf` path | Exit 1, clear message |
| SMTP auth failure | Exit 1, SMTP error printed |
| Network error | Exit 1, exception printed |

---

## Category Display Normalisation (p2)

The p2 prompt uses `"Philippine Economy"`, `"Philippine Policy & Politics"`, `"Philippine E-commerce & Retail"`, `"Philippine Consumer Finance"` as category strings so Perplexity targets the right content. However, rendering `"Philippine Economy"` as a subcard label inside a section already titled *"Philippine Core Operations & Finance"* is redundant.

**Fix:** In `parse-briefing.py`, `run_pipeline()` strips the prefix `"Philippine "` from all category names in p2's `news_items` before writing to `staged/p2.json`. Raw and filtered JSONs are untouched. The strip is applied after loading and before writing — a single helper `_strip_category_prefix(items, prefix)`.

Result: subcard labels render as `MACROECONOMICS`, `POLICY & POLITICS`, `E-COMMERCE & RETAIL`, `CONSUMER FINANCE`, `ADVERTISING` (Typst uppercases them).

---

## Events Table Cap

`parse-briefing.py` caps events at **8** (`events[:8]`). The events table has no LPT budget in Typst — it renders all rows it receives. 8 rows fit safely in the remaining half of page 2 even when section 3 is full. Changing this cap changes how many rows are displayed.

---

## Out of Scope

- Spillover PDF is not attached (main briefing only, as specified).
- No HTML email body — plain text only.
- No per-recipient personalisation.
- No retry logic.
